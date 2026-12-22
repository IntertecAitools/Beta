"""PDF drawings: AI vision (Bedrock, replaced here) reads the legend and counts; a person confirms before use."""
import io
import json
import time

from reportlab.pdfgen import canvas

from beta_demo.bedrock import Bedrock
from beta_demo.pdf_vision import PdfVision, parse
from conftest import as_user

FAKE = {"drawing_no": "TEST-PDF-L02", "level": "LEVEL 02",
        "legend": [{"code": "PD", "description": "Presence detector"}, {"code": "DL", "description": "Downlight"}],
        "counts": [{"code": "PD", "count": 7, "note": ""}, {"code": "DL", "count": 40, "note": "dense area"},
                   {"code": "XX", "count": 3, "note": "not in legend"}]}


def _pdf() -> bytes:
    b = io.BytesIO(); c = canvas.Canvas(b); c.drawString(72, 720, "TEST DRAWING"); c.save()
    return b.getvalue()


def test_parse_keeps_only_legend_codes():
    r = parse("Here: " + json.dumps(FAKE))
    assert [c["code"] for c in r["counts"]] == ["PD", "DL"] and r["level"] == "LEVEL 02"


def test_pdf_is_read_then_checked_then_used(client):
    sent = []
    fake = Bedrock(s={"AWS_REGION": "us-east-1", "AWS_ACCESS_KEY_ID": "k", "AWS_SECRET_ACCESS_KEY": "s",
                      "BEDROCK_MODEL_ID": "m"},
                   transport=lambda req: sent.append(req) or {"content": [{"type": "text", "text": json.dumps(FAKE)}]})
    client.app.state.uc1a.vision = PdfVision(fake)
    try:
        h = as_user(client, "Estimator")
        bid = client.post("/api/uc1a/batches", headers=h,
                          files=[("files", ("level02.pdf", _pdf(), "application/pdf"))]).json()["id"]
        for _ in range(100):
            b = client.get(f"/api/uc1a/batches/{bid}", headers=h).json()
            if b["files"][0]["status"] not in ("queued", "processing"):
                break
            time.sleep(0.1)
        f = b["files"][0]
        assert f["status"] == "needs_review" and f["drawing_no"] == "TEST-PDF-L02"
        assert b["per_level"] == []                                   # not used before a person checks
        assert "/invoke" in sent[0].full_url
        assert client.get(f"/api/takeoff/batches/{bid}/schedule", headers=h).status_code == 409
        b = client.post(f"/api/uc1a/batches/{bid}/files/{f['id']}/confirm", headers=h,
                        json={"counts": {"PD": 8, "DL": 40}}).json()
        assert b["files"][0]["status"] == "done"
        s = client.get(f"/api/takeoff/batches/{bid}/schedule", headers=h).json()
        assert s["totals"] == {"DL": 40, "PD": 8}
        assert next(l for l in s["lines"] if l["item_code"] == "LC-PD360-8M")["qty"] == s["with_spare"]["PD"]
        again = client.post(f"/api/uc1a/batches/{bid}/files/{f['id']}/confirm", headers=h, json={"counts": {}})
        assert again.status_code == 409
    finally:
        client.app.state.uc1a.vision = None


# ---- CAD-made PDFs: counted exactly from the drawing's lines (pdf_vector); AI reads only the legend's words
import csv
from pathlib import Path

from beta_demo import pdf_vector

DRAW = Path(__file__).resolve().parents[3] / "docs/beta/Beta_Stand_In_Pack/stand_in/drawings"
ORDER = {"SH-EL-LT-L07": "DL DL-EM LP WL EX MS PD LC KP SW1 SW2 LCP BL".split(),
         "SH-EL-LT-B01": "BT BT-EM HB MS EX LCP LC DL DL-EM SW1 PD".split()}
KEY = list(csv.DictReader(open(DRAW / "answer_key_counts.csv", encoding="utf-8")))


def test_vector_pdf_counts_match_the_answer_key():
    for dno, codes in ORDER.items():
        leg = pdf_vector.find_legend(DRAW / f"{dno}.pdf")
        assert leg and leg["rows"] == len(codes) + 1           # header + one row per code
        r = pdf_vector.count(DRAW / f"{dno}.pdf", codes)
        for k in KEY:
            if k["drawing_no"] == dno and k["in_legend"] == "True":
                assert r["counts"][k["symbol"]] == int(k["true_count"]), (dno, k["symbol"])
                assert r["duplicates"][k["symbol"]] == int(k["duplicate_inserts"]), (dno, k["symbol"])


def test_vector_pdf_upload_is_counted_and_shown(client):
    class Words:            # stands in for Bedrock: only the legend's words
        def available(self):
            return True

        def read_legend(self, path, png, rows):
            assert png[:4] == b"\x89PNG" and rows == 14
            return dict(drawing_no="SH-EL-LT-L07", level="LEVEL 07",
                        legend=[dict(code=c, description=c) for c in ORDER["SH-EL-LT-L07"]], counts=[])
    client.app.state.uc1a.vision = Words()
    try:
        h = as_user(client, "Estimator")
        bid = client.post("/api/uc1a/batches", headers=h, files=[
            ("files", ("L07.pdf", (DRAW / "SH-EL-LT-L07.pdf").read_bytes(), "application/pdf"))]).json()["id"]
        for _ in range(300):
            b = client.get(f"/api/uc1a/batches/{bid}", headers=h).json()
            if b["files"][0]["status"] not in ("queued", "processing"):
                break
            time.sleep(0.1)
        f = b["files"][0]
        assert f["status"] == "done" and "places" not in f
        tot = {r["symbol"]: r["total"] for r in b["building_totals"]}
        assert tot["DL"] == 87 and tot["MS"] == 10 and tot["EX"] == 4 and tot["KP"] == 3
        svg = client.get(f"/api/uc1a/batches/{bid}/files/{f['id']}/view.svg?symbols=MS", headers=h).text
        assert svg.startswith("<svg") and svg.count('class="hit counted"') == 10 and svg.count('class="hit duplicate"') == 3
    finally:
        client.app.state.uc1a.vision = None


def test_uploads_from_another_machine_are_found(client):
    """App data copied from another machine: its upload paths are re-pointed at this data folder."""
    svc = client.app.state.uc1a
    h = as_user(client, "Estimator")
    bid = client.post("/api/uc1a/batches", headers=h, files=[
        ("files", ("L07.dxf", (DRAW / "SH-EL-LT-L07.dxf").read_bytes(), "application/dxf"))]).json()["id"]
    svc.wait_idle(60)
    f = svc.db.query("SELECT * FROM uploaded_file WHERE batch_id = ?", (bid,))[0]
    rel = Path(f["stored_path"]).relative_to(svc.upload_dir).as_posix().replace("/", "\\")
    old = "C:\\Other\\machine\\app\\state\\uploads\\" + rel
    with svc.db._lock:
        svc.db.conn.execute("UPDATE uploaded_file SET stored_path = ?, dxf_path = ? WHERE id = ?", (old, old, f["id"]))
        svc.db.conn.commit()
    svc._relocate_uploads()
    g = svc.db.query("SELECT * FROM uploaded_file WHERE id = ?", (f["id"],))[0]
    assert Path(g["dxf_path"]).exists() and Path(g["stored_path"]) == Path(f["stored_path"])
    assert client.get(f"/api/uc1a/batches/{bid}/files/{f['id']}/view.svg", headers=h).status_code == 200
