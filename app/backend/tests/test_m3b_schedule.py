from pathlib import Path
"""M3b: UC1B schedule mode (FR-1B-07, 08, 09, 11; FR-1B-10 partial).

Expected values are computed from the files in each test (sel_model_map, sel_selection_line, the performance
data through the reference engine), never typed in.
"""
import io
import time

import openpyxl
import pytest
from pypdf import PdfReader

from conftest import as_user


def H(client):
    return as_user(client, "Estimator")


def _xlsx(rows, sheet="Schedule", preamble=()):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet
    for p in preamble:
        ws.append(p)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _upload(client, data, name="schedule.xlsx"):
    return client.post("/api/uc1b/schedules", headers=H(client),
                       files={"file": (name, data, "application/octet-stream")})


@pytest.fixture()
def spec3(client):
    r = client.post("/api/uc1b/schedules/specimen/specimen3", headers=H(client))
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ FR-1B-07: column recognition

def test_columns_recognised_with_differing_headings(client):
    data = _xlsx([["Item No.", "Room / Area", "Outlet Type", "Neck Size", "Air Flow (L/s)", "Qty", "NR Limit"],
                  [1, "LOBBY", "SG", "300x150", 120, 2, "NR 35"],
                  [2, "BED", "RLBG", "2000x100", 150, 1, "NR 30-35"]],
                 preamble=[["PROJECT X - AIR OUTLET SCHEDULE"], []])
    r = _upload(client, data)
    assert r.status_code == 200, r.text
    s = r.json()
    cols = {c["field"]: c["heading"] for c in s["columns"]["sheets"][0]["mapping"]}
    assert cols == {"ref": "Item No.", "location": "Room / Area", "consultant_type": "Outlet Type",
                    "specified_size": "Neck Size", "airflow_lps": "Air Flow (L/s)", "qty": "Qty", "acoustic_limit": "NR Limit"}
    assert s["columns"]["sheets"][0]["header_row"] == 3
    assert len(s["lines"]) == 2
    assert s["lines"][0]["level"] == "Schedule"  # no level column: the sheet name is the level
    assert [l["max_nc"] for l in s["lines"]] == [35, 35]


def test_missing_required_column_is_reported(client):
    data = _xlsx([["Room", "Type", "Qty"], ["LOBBY", "SG", 2]])
    r = _upload(client, data)
    assert r.status_code == 422
    d = r.json()["detail"]
    assert set(d["missing"]) == {"specified_size", "airflow_lps"}


def test_pdf_schedule_with_text_layer_reads_like_excel(client):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
    from make_schedule_pdf import pdf_bytes, rows
    r = _upload(client, pdf_bytes("5th"), name="HVAC_schedule_level_5th.pdf")
    assert r.status_code == 200, r.text
    s = r.json()
    assert len(s["lines"]) == len(rows("5th")) == 257
    spec = client.post("/api/uc1b/schedules/specimen/specimen3", headers=H(client), params={"level": "5th"}).json()
    key = lambda l: (l["consultant_type"], l["specified_size"], l["airflow_lps"])  # noqa: E731
    assert sorted(map(key, s["lines"])) == sorted(map(key, spec["lines"]))
    src = client.get("/api/uc1b/schedule-sources").json()
    assert any(f["format"] == "pdf" and f["status"] == "supported" for f in src["formats"])


def test_excel_schedule_handout_reads_like_the_specimen(client, tmp_path):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
    from make_schedule_xlsx import write
    out = tmp_path / "HVAC_schedule_level_5th.xlsx"
    assert write("5th", out) == 257
    r = _upload(client, out.read_bytes(), name=out.name)
    assert r.status_code == 200, r.text
    s = r.json()
    spec = client.post("/api/uc1b/schedules/specimen/specimen3", headers=H(client), params={"level": "5th"}).json()
    key = lambda l: (l["consultant_type"], l["specified_size"], l["airflow_lps"])  # noqa: E731
    assert len(s["lines"]) == 257 and sorted(map(key, s["lines"])) == sorted(map(key, spec["lines"]))


def test_pdf_without_a_text_table_is_refused_with_a_reason(client):
    r = _upload(client, b"%PDF-1.4 fake", name="schedule.pdf")
    assert r.status_code == 422 and "PDF" in r.json()["detail"]["message"]


# ------------------------------------------------------------------ FR-1B-08: mapping with overrides

def test_mapping_from_sel_model_map(client, repo):
    mm = repo.table("model_map")
    types = mm.consultant_type.tolist()
    rows = [["Type", "Size", "Airflow"]] + [[t, "300x150", 100] for t in types]
    s = _upload(client, _xlsx(rows)).json()
    want = dict(zip(mm.consultant_type, mm.beta_model))
    for l in s["lines"]:
        assert l["beta_model"] == want[l["consultant_type"]]
        assert l["mapping"] == "sel_model_map"


def test_unmapped_type_flagged_then_type_override(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["SLB/RLBG", "2000x100", 150, "NR 35"]])).json()
    line = s["lines"][0]
    assert line["beta_model"] is None and line["status"] == "not_checked"
    assert any(f["code"] == "UNMAPPED" for f in line["flags"])
    r = client.put(f"/api/uc1b/schedules/{s['id']}/settings", headers=H(client),
                   json={"type_overrides": {"SLB/RLBG": "SLG16"}})
    assert r.status_code == 200, r.text
    line = r.json()["lines"][0]
    assert line["beta_model"] == "SLG16" and line["mapping"] == "override (type)"
    assert line["status"] in ("passes", "underperforming", "no_size_passes")


def test_override_to_unknown_model_rejected(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow"], ["SG", "300x150", 100]])).json()
    r = client.put(f"/api/uc1b/schedules/{s['id']}/settings", headers=H(client), json={"type_overrides": {"SG": "NOPE"}})
    assert r.status_code == 422


# ------------------------------------------------------------------ FR-1B-09: check and propose

def test_passing_line_keeps_size_and_values_come_from_engine(client):
    svc = client.app.state.uc1b
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["SLBG", "2000x100", 150, "NR 35"]])).json()
    line = s["lines"][0]
    exp = svc.engine.select("Linear grilles", "0 deg, 12 mm spacing", 150 / 2.0, "Supply", 35, None, None, "102 mm wide")
    assert line["status"] == ("passes" if exp["meets_limits"] else "underperforming")
    assert line["check"]["nc"] == exp["nc"] and line["check"]["velocity_ms"] == exp["velocity_ms"]
    assert line["check"]["basis"] == exp["basis"]
    assert line["final_size"] == "2000x100"
    assert line["check"]["data_class"] in ("beta_certified", "from_certified")
    assert any(f["code"] == "INTERPRETATION" for f in line["flags"])  # SLRB16 on the SLR table is INT-08


def test_underperforming_linear_line_gets_shortest_passing_length(client):
    svc = client.app.state.uc1b
    q, L, nc = 700.0, 1000, 38
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["RLBG", f"{L}x100", q, f"NR 35-{nc}"]])).json()
    line = s["lines"][0]
    assert line["status"] == "underperforming"
    c = svc.engine.curve("Linear grilles", "102 mm wide", "0 deg, 12 mm spacing", "Supply")
    want = next(n for n in range(L + 50, 4 * L + 1, 50) if svc.engine.at(c, round(q / (n / 1000), 2))[0]["nc"] <= nc)
    assert line["proposal"]["size"] == f"{want}x100"
    assert line["final_size"] == f"{want}x100"
    assert line["proposal"]["nc"] <= nc


def test_underperforming_grille_gets_engine_smallest_passing_size(client):
    svc = client.app.state.uc1b
    # 300x150 SAG at 250 L/s, NR 25: find the engine's own answer
    exp_spec = svc.engine.select("Grilles and registers", "0 deg", 250.0, "Supply", 25, None, None, "300x150")
    exp = svc.engine.select("Grilles and registers", "0 deg", 250.0, "Supply", 25)
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["RG", "300x150", 250, "NR 25"]])).json()
    line = s["lines"][0]
    assert not exp_spec["meets_limits"]
    assert line["status"] == ("underperforming" if exp["meets_limits"] else "no_size_passes")
    assert line["proposal"]["size"] == exp["size"]


def test_no_data_models_are_not_checked_with_reason(client, repo):
    cov = repo.table("schedule_model_coverage")
    none = cov[cov.size_rule == "none"].beta_model.tolist()
    mm = repo.table("model_map")
    types = [t for t, m in zip(mm.consultant_type, mm.beta_model) if m.split(" / ")[0] in none]
    assert types
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"]] + [[t, "1000x1S-20", 80, "NR 35"] for t in types])).json()
    for l in s["lines"]:
        assert l["status"] == "not_checked", l
        assert any(f["code"] == "NO_DATA" for f in l["flags"])
        assert l["final_size"] == "1000x1S-20" and l["final_size_verified"] is False


def test_size_not_in_data_not_scaled(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["SG", "150x150", 30, "NR 35"]])).json()
    l = s["lines"][0]
    assert l["status"] == "not_checked"
    assert any(f["code"] == "SIZE_NOT_IN_DATA" for f in l["flags"])


def test_no_limit_means_not_checked_until_project_limit_set(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow"], ["SLBG", "2000x100", 150]])).json()
    assert s["lines"][0]["status"] == "not_checked"
    assert any(f["code"] == "NO_LIMIT" for f in s["lines"][0]["flags"])
    r = client.put(f"/api/uc1b/schedules/{s['id']}/settings", headers=H(client), json={"default_max_nc": 35}).json()
    assert r["lines"][0]["max_nc"] == 35 and r["lines"][0]["status"] in ("passes", "underperforming")


def test_suspect_row_warning_carried_per_line(client):
    # 600x200 grille at 300 L/s extrapolates from PF-00348 / PF-00364 (OQ-M3-1)
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["SG", "600x200", 300, "NR 60"]])).json()
    l = s["lines"][0]
    codes = {f["code"] for f in l["flags"]}
    assert "SUSPECT_ROW" in codes
    text = " ".join(f["text"] for f in l["flags"])
    assert "PF-00364" in text and "verify against the catalogue PDF" in text
    assert l["final_size_verified"] is False and "engineer review" in l["status_text"]


# ------------------------------------------------------------------ FR-1B-10 (partial): schedule errors

def test_schedule_errors_caught_before_selecting(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"],
                               ["RLBG", "16x100", 800, "NR 35"],      # Beta's own sheet: "Review"
                               ["SG", "abc", 100, "NR 35"],
                               ["SG", "300x150", None, "NR 35"]])).json()
    a, b, c = s["lines"]
    assert any(f["code"] == "REVIEW" for f in a["flags"])
    assert b["status"] == "error" and any(f["code"] == "SCHEDULE_ERROR" for f in b["flags"])
    assert c["status"] == "error"


# ------------------------------------------------------------------ FR-1B-11: corrections, export

def test_engineer_corrects_a_line_and_it_is_audited(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["RLBG", "1000x100", 700, "NR 38"]])).json()
    lid = s["lines"][0]["id"]
    r = client.put(f"/api/uc1b/schedules/{s['id']}/lines/{lid}", headers=H(client),
                   json={"specified_size": "3000x100", "note": "consultant agreed longer grille"})
    assert r.status_code == 200, r.text
    l = next(x for x in r.json()["lines"] if x["id"] == lid)
    assert l["specified_size"] == "3000x100" and l["corrected"]["by"]
    assert l["corrected"]["note"] == "consultant agreed longer grille"
    assert l["corrected"]["original"]["specified_size"] == "1000x100"
    ev = client.get("/api/audit").json()
    assert any(e["action"] == "correct_schedule_line" and e["entity_id"] == f"{s['id']}/{lid}" for e in ev)


def test_correction_needs_a_user(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow"], ["SG", "300x150", 100]])).json()
    r = client.put(f"/api/uc1b/schedules/{s['id']}/lines/{s['lines'][0]['id']}", json={"qty": 3})
    assert r.status_code == 401


def test_excel_export_has_every_line_and_labels(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["SLBG", "2000x100", 150, "NR 35"],
                               ["SD", "225x225", 60, "NR 35"]])).json()
    r = client.get(f"/api/uc1b/schedules/{s['id']}/export.xlsx", headers=H(client))
    assert r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    ws = wb["Selection"]
    head = [c.value for c in ws[1]]
    for col in ("Consultant type", "Beta model", "Status", "Final size", "Data class", "Flags"):
        assert col in head
    assert ws.max_row == 3
    assert "Notes" in wb.sheetnames
    notes = " ".join(str(c.value) for row in wb["Notes"].iter_rows() for c in row if c.value)
    assert "not Beta-certified" in notes or "NOT Beta-certified" in notes


def test_pdf_export(client):
    s = _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["SLBG", "2000x100", 150, "NR 35"]])).json()
    r = client.get(f"/api/uc1b/schedules/{s['id']}/export.pdf", headers=H(client))
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    text = "".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
    assert "SLRB16" in text and "2000x100" in text
    ev = client.get("/api/audit").json()
    assert any(e["action"] == "export_schedule" for e in ev)


# ------------------------------------------------------------------ specimens and BRD acceptance

def test_specimen3_loaded_with_beta_comparison(spec3, repo):
    sel = repo.table("selection_line")
    assert len(spec3["lines"]) == len(sel)
    l0 = spec3["lines"][0]
    assert l0["beta"]["beta_model"] == sel.beta_model.iloc[0]
    assert l0["max_nc"] == sel.nr_upper.iloc[0]


def test_specimen3_verdicts_agree_with_beta_where_checked(spec3):
    """Where we could check a line, our pass/fail must equal Beta's; disagreements are listed, never hidden."""
    acc = spec3["acceptance"]
    checked = [l for l in spec3["lines"] if l["status"] in ("passes", "underperforming", "no_size_passes")
               and l["beta"]["meets_limit"] is not None]
    agree = sum((l["status"] == "passes") == l["beta"]["meets_limit"] for l in checked)
    assert acc["verdict"]["checked"] == len(checked)
    assert acc["verdict"]["agree"] == agree
    assert len(acc["verdict"]["disagreements"]) == len(checked) - agree


def test_specimen3_every_over_limit_line_is_flagged_or_marked_unchecked(spec3):
    over = [l for l in spec3["lines"] if l["beta"]["meets_limit"] is False]
    acc = spec3["acceptance"]["over_limit"]
    assert acc["beta_total"] == len(over)
    assert acc["flagged"] + acc["not_checked"] + len(acc["missed"]) == len(over)
    # a line Beta found over the limit that we call "passes" must be listed as missed
    assert {m["id"] for m in acc["missed"]} == {l["id"] for l in over if l["status"] == "passes"}


def test_beta_limit_rule_matches_specimen3(spec3):
    # INT-09: Beta's verdict equals NC <= upper NR on every line with a verdict
    r = spec3["acceptance"]["limit_rule"]
    assert r["lines_with_verdict"] > 0 and r["agree"] == r["lines_with_verdict"]


def test_one_level_runs_in_under_a_minute(client, repo):
    sel = repo.table("selection_line")
    level = sel.level.value_counts().index[0]
    t0 = time.perf_counter()
    r = client.post("/api/uc1b/schedules/specimen/specimen3", headers=H(client), params={"level": level})
    dt = time.perf_counter() - t0
    assert r.status_code == 200
    assert len(r.json()["lines"]) == int((sel.level == level).sum())
    assert dt < 60, dt


@pytest.mark.xfail(strict=True, reason="OQ-M3b-3: SLD45, RLD45, SADB and RAD have no performance table yet, "
                                       "so 95% same model and size cannot be reached with the data in hand")
def test_brd_acceptance_95_percent_same_model_and_size(spec3):
    assert spec3["acceptance"]["same_model_and_size_checked_pct"] >= 95.0


@pytest.mark.xfail(strict=True, reason="OQ-M3b-3: most over-limit lines are SLD45/RLD45, which have no performance table")
def test_brd_acceptance_all_53_over_limit_flagged(spec3):
    acc = spec3["acceptance"]["over_limit"]
    assert acc["flagged"] == acc["beta_total"]


def test_specimen2_loads_and_reports_unmapped_types(client, repo):
    r = client.post("/api/uc1b/schedules/specimen/specimen2", headers=H(client))
    assert r.status_code == 200
    s = r.json()
    req = repo.table("request_line")
    assert len(s["lines"]) == len(req)
    known = set(repo.table("model_map").consultant_type)
    unmapped = {l["consultant_type"] for l in s["lines"] if any(f["code"] == "UNMAPPED" for f in l["flags"])}
    assert unmapped == {t for t in req.consultant_type if t.strip().upper() not in {k.upper() for k in known}}


def test_schedule_listed_and_reloaded(client, spec3):
    lst = client.get("/api/uc1b/schedules").json()
    assert any(x["id"] == spec3["id"] for x in lst)
    again = client.get(f"/api/uc1b/schedules/{spec3['id']}").json()
    assert len(again["lines"]) == len(spec3["lines"])
