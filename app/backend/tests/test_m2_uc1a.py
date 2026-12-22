"""M2: UC1A quantity take-off through the API, on top of the existing counter."""
import csv
import io
import re
import shutil
import time

import ezdxf
import openpyxl
import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app
from beta_demo.uc1a import Limits, load_counter, parse_limits
from conftest import as_user

MB = 1024 * 1024


@pytest.fixture(scope="module")
def drawings(repo):
    return repo.file_path("drawings_dir")


@pytest.fixture(scope="module")
def key(drawings):
    return list(csv.DictReader(open(drawings / "answer_key_counts.csv", encoding="utf-8")))


@pytest.fixture(scope="module")
def totals(drawings):
    return {r["symbol"]: int(r["building_total_both_sheets"])
            for r in csv.DictReader(open(drawings / "answer_key_building_totals.csv", encoding="utf-8"))}


def upload(client, paths, role="Estimator", names=None):
    files = [("files", ((names or {}).get(p, p.name), open(p, "rb").read(), "application/octet-stream")) for p in paths]
    return client.post("/api/uc1a/batches", files=files, headers=as_user(client, role))


def wait_done(client, bid, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        b = client.get(f"/api/uc1a/batches/{bid}").json()
        if all(f["status"] not in ("queued", "processing") for f in b["files"]):
            return b
        time.sleep(0.1)
    raise AssertionError("processing did not finish")


def flag_kind(text):
    t = (text or "").lower()
    kinds = set()
    if "not in legend" in t:
        kinds.add("not_in_legend")
    if "not used" in t:
        kinds.add("unused")
    m = re.search(r"(\d+) stacked duplicate", t) or re.search(r"(\d+) duplicate", t)
    if m:
        kinds.add(f"dup{m.group(1)}")
    return kinds


# ------------------------------------------------------------------ limits

def test_limits_parsed_from_file(repo):
    lim = parse_limits(repo.table("upload_limits"))
    assert lim.per_file_bytes == {".dwg": 50 * MB, ".dxf": 50 * MB, ".pdf": 90 * MB}
    assert lim.max_files_per_set == 80
    assert lim.max_set_bytes == 500 * MB
    assert lim.max_session_bytes == 800 * MB


def test_limits_endpoint(client):
    r = client.get("/api/uc1a/limits").json()
    assert r["max_files_per_set"] == 80 and r["per_file_mb"][".pdf"] == 90


# ------------------------------------------------------------------ acceptance: answer key through the API

@pytest.fixture()
def counted(client, drawings):
    r = upload(client, [drawings / "SH-EL-LT-L07.dxf", drawings / "SH-EL-LT-B01.dxf"])
    assert r.status_code == 200, r.text
    return wait_done(client, r.json()["id"])


def test_all_25_answer_key_rows_match(counted, key):
    assert {f["status"] for f in counted["files"]} == {"done"}
    rows = {(r["drawing_no"], r["symbol"]): r for r in counted["per_level"]}
    assert len(rows) == 25
    for k in key:
        g = rows.pop((k["drawing_no"], k["symbol"]))
        assert (g["level"], g["plan_inserts"], g["duplicates"], g["count"], g["in_legend"]) == (
            k["level"], int(k["block_inserts_on_plan"]), int(k["duplicate_inserts"]), int(k["true_count"]),
            k["in_legend"] == "True"), k["symbol"]
        assert flag_kind(g["flag"]) == flag_kind(k["expected_flag"]), (k["symbol"], g["flag"], k["expected_flag"])
    assert rows == {}


def test_building_totals_match(counted, totals):
    got = {r["symbol"]: r["total"] for r in counted["building_totals"]}
    assert got == totals


def test_stand_in_files_recognised_and_compared_with_answer_key(counted):
    assert {f["source_class"] for f in counted["files"]} == {"stand_in"}
    assert all(r["answer_key_match"] is True for r in counted["per_level"])


def test_legend_read_per_drawing(counted):
    leg = {f["drawing_no"]: f for f in counted["files"]}
    l07 = leg["SH-EL-LT-L07"]
    assert l07["legend_found"] is True and l07["legend_layer"] == "E-LGND"
    codes = {r["code"] for r in l07["legend"]}
    assert "DL-IP" not in codes and "BL" in codes and len(codes) == 13
    b01 = {r["code"] for r in leg["SH-EL-LT-B01"]["legend"]}
    assert "PD" in b01 and "HB" in b01


def test_symbol_selection_filters_results_and_is_audited(client, counted, totals):
    bid = counted["id"]
    h = as_user(client, "Estimator")
    r = client.put(f"/api/uc1a/batches/{bid}/selection", json={"symbols": ["MS", "PD", "HB"]}, headers=h)
    assert r.status_code == 200, r.text
    b = r.json()
    assert {x["symbol"] for x in b["per_level"]} == {"MS", "PD", "HB"}
    assert {x["symbol"]: x["total"] for x in b["building_totals"]} == {s: totals[s] for s in ("MS", "PD", "HB")}
    assert [s["symbol"] for s in b["symbols"] if s["selected"]] == ["HB", "MS", "PD"]
    assert client.get("/api/audit").json()[0]["action"] == "select_symbols"
    bad = client.put(f"/api/uc1a/batches/{bid}/selection", json={"symbols": ["XX"]}, headers=h)
    assert bad.status_code == 422


def test_excel_report(client, counted):
    bid = counted["id"]
    h = as_user(client, "Estimator")
    client.put(f"/api/uc1a/batches/{bid}/selection", json={"symbols": ["MS", "DL-IP"]}, headers=h)
    r = client.get(f"/api/uc1a/batches/{bid}/report.xlsx", headers=h)
    assert r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Building totals", "Per level detail", "Locations", "Read log"]
    detail = [row for row in wb["Per level detail"].iter_rows(min_row=2, values_only=True)]
    assert {(d[0], d[2], d[7]) for d in detail} == {("SH-EL-LT-L07", "MS", 10), ("SH-EL-LT-B01", "MS", 3), ("SH-EL-LT-L07", "DL-IP", 13)}
    files = [row[0] for row in wb["Read log"].iter_rows(min_row=2, values_only=True)]
    assert files == ["SH-EL-LT-L07.dxf", "SH-EL-LT-B01.dxf"]  # basename, also on Windows paths
    assert client.get("/api/audit").json()[0]["action"] == "export_count_report"


def test_drawing_view_highlights_counted_and_duplicates(client, counted):
    bid = counted["id"]
    f = next(f for f in counted["files"] if f["drawing_no"] == "SH-EL-LT-L07")
    svg = client.get(f"/api/uc1a/batches/{bid}/files/{f['id']}/view.svg?symbols=MS").text
    assert svg.startswith("<svg")
    assert svg.count('class="hit counted"') == 10
    assert svg.count('class="hit duplicate"') == 3


# ------------------------------------------------------------------ unsupported inputs

def test_pdf_without_text_layer_is_reported(client, drawings):
    r = upload(client, [drawings / "SH-EL-LT-L07.pdf"])
    b = wait_done(client, r.json()["id"])
    f = b["files"][0]
    assert f["status"] == "unsupported"
    assert "no text layer" in f["message"].lower() and "dxf" in f["message"].lower()


def test_dwg_needs_conversion_step(client, tmp_path):
    p = tmp_path / "LEVEL-01.dwg"
    p.write_bytes(b"AC1032" + b"\0" * 100)
    b = wait_done(client, upload(client, [p]).json()["id"])
    f = b["files"][0]
    assert f["status"] == "needs_conversion"
    assert "conversion step not configured" in f["message"].lower()


def test_dwg_converter_is_pluggable(tmp_path, repo, drawings, key):
    class FakeConverter:  # test double standing in for a licensed DWG->DXF converter
        name = "test double"

        def convert(self, src, out_dir):
            out = out_dir / (src.stem + ".dxf")
            shutil.copy(drawings / "SH-EL-LT-L07.dxf", out)
            return out

    app = create_app(repo=repo, state_dir=tmp_path, dwg_converter=FakeConverter())
    with TestClient(app) as c:
        p = tmp_path / "SH-EL-LT-L07.dwg"
        p.write_bytes(b"AC1032 dummy")
        b = wait_done(c, upload(c, [p]).json()["id"])
        assert b["files"][0]["status"] == "done"
        assert "converted by test double" in b["files"][0]["message"].lower()
        got = {r["symbol"]: r["count"] for r in b["per_level"]}
        assert got == {k["symbol"]: int(k["true_count"]) for k in key if k["drawing_no"] == "SH-EL-LT-L07"}


def test_unsupported_extension_rejected(client, tmp_path):
    p = tmp_path / "notes.txt"
    p.write_text("hello")
    b = upload(client, [p]).json()
    assert b["files"][0]["status"] == "rejected" and ".txt" in b["files"][0]["message"]


# ------------------------------------------------------------------ size and count limits (small limits injected)

@pytest.fixture()
def small(tmp_path, repo):
    lim = Limits(per_file_bytes={".dwg": 1000, ".dxf": 1000, ".pdf": 2000}, max_files_per_set=2,
                 max_set_bytes=1500, max_session_bytes=2500, source="test")
    with TestClient(create_app(repo=repo, state_dir=tmp_path, uc1a_limits=lim)) as c:
        yield c


def _blob(tmp_path, name, n):
    p = tmp_path / name
    p.write_bytes(b"x" * n)
    return p


def test_file_over_limit_rejected_with_message(small, tmp_path):
    b = upload(small, [_blob(tmp_path, "big.dxf", 1200), _blob(tmp_path, "ok.dxf", 100)]).json()
    st = {f["name"]: f for f in b["files"]}
    assert st["big.dxf"]["status"] == "rejected" and "too large" in st["big.dxf"]["message"].lower()
    assert st["ok.dxf"]["status"] in ("queued", "processing", "failed", "done")


def test_too_many_files_rejected(small, tmp_path):
    r = upload(small, [_blob(tmp_path, f"f{i}.dxf", 10) for i in range(3)])
    assert r.status_code == 413 and "80" not in r.json()["detail"] and "2 files" in r.json()["detail"]


def test_set_size_limit(small, tmp_path):
    r = upload(small, [_blob(tmp_path, "a.dxf", 900), _blob(tmp_path, "b.dxf", 900)])
    assert r.status_code == 413 and "set" in r.json()["detail"].lower()


def test_session_limit(small, tmp_path):
    assert upload(small, [_blob(tmp_path, "a.dxf", 900)]).status_code == 200
    assert upload(small, [_blob(tmp_path, "b.pdf", 1400)]).status_code == 200
    r = upload(small, [_blob(tmp_path, "c.dxf", 300)])
    assert r.status_code == 413 and "session" in r.json()["detail"].lower()


def test_upload_needs_a_demo_user(client, drawings):
    r = client.post("/api/uc1a/batches", files=[("files", ("a.dxf", b"0", "application/octet-stream"))])
    assert r.status_code == 401


# ------------------------------------------------------------------ counter extension: Windows paths

def test_counter_fallback_name_uses_basename_on_windows_paths(repo, tmp_path):
    sc = load_counter(repo)
    doc = ezdxf.new()
    doc.modelspace().add_line((0, 0), (1, 1))
    p = tmp_path / "NO-TITLE.dxf"
    doc.saveas(p)
    _, _, meta = sc.count_drawing(str(p))  # str(tmp_path) uses backslashes on Windows
    assert meta["drawing_no"] == "NO-TITLE.dxf"
    assert meta["legend_found"] is False


def test_over_limit_message_states_the_exact_excess(small, tmp_path):
    """Close-out 9: a file one byte over the limit must not read "50.0 MB ... limit 50 MB"."""
    st = {}
    for name, n in (("edge.dxf", 1001), ("big.dxf", 1200)):     # one per upload: together they pass the set limit
        f = upload(small, [_blob(tmp_path, name, n)]).json()["files"][0]
        assert f["status"] == "rejected"
        st[name] = f["message"]
    assert "1,001 bytes" in st["edge.dxf"] and "1,000 bytes" in st["edge.dxf"] and "1 byte over" in st["edge.dxf"]
    assert "200 bytes over" in st["big.dxf"]


def test_real_limit_one_byte_over_reads_clearly():
    from beta_demo.uc1a import MB, over_limit_message
    m = over_limit_message(50 * MB + 1, 50 * MB, ".dxf", "upload_limits_proposal.csv")
    assert "52,428,801 bytes" in m and "52,428,800 bytes" in m and "1 byte over" in m and "50 MB" in m
    assert "50.0 MB" not in m
