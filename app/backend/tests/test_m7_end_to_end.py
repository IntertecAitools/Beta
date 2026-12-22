"""M7: one flow through the API, drawing upload to approved quotation and exports; FR-3-09 HVAC pricing.

The chain is: UC1A take-off (Saffron Heights stand-in drawings) -> UC2 SCH for SP-01 (Beta's sample tower) ->
UC3 quotation for SP-01 -> approval -> exports. The UC1A drawings and the SCH are different buildings; no file
links them (D-04, C-03), so the UC1A counts are shown and exported but do not feed the SCH.
HVAC tests marked PORTED come from uc3_data@f3415b4/tests/test_stage5_hvac_pricing.py (3 of its 4 tests; the
fourth tests the earlier Streamlit page).
"""
import io
import time
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from conftest import as_user

D = Decimal


def _wait(client, bid, timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        b = client.get(f"/api/uc1a/batches/{bid}").json()
        if all(f["status"] not in ("queued", "processing") for f in b["files"]):
            return b
        time.sleep(0.2)
    raise AssertionError("UC1A processing did not finish")


def test_drawing_upload_to_approved_quotation(client, repo):
    est, gm = as_user(client, "Estimator"), as_user(client, "GM Sales")

    # 1. UC1A: upload the two stand-in DXF drawings, count, export
    d = repo.file_path("drawings_dir")
    dxf = sorted(d.glob("*.dxf"))
    assert len(dxf) == 2
    up = client.post("/api/uc1a/batches", headers=est,
                     files=[("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in dxf])
    assert up.status_code == 200, up.text
    batch = _wait(client, up.json()["id"])
    assert all(f["status"] == "done" for f in batch["files"])
    import csv
    key = {r["symbol"]: int(r["building_total_both_sheets"])
           for r in csv.DictReader(open(d / "answer_key_building_totals.csv", encoding="utf-8"))}
    got = {r["symbol"]: r["total"] for r in batch["building_totals"]}
    assert got == key
    rep = client.get(f"/api/uc1a/batches/{batch['id']}/report.xlsx", headers=est)
    assert rep.status_code == 200

    # 2. UC2: SCH for SP-01
    sch = client.get("/api/uc2/sch?project=SP-01").json()
    assert sch["presence"]["with_spare"] == 462
    assert client.get("/api/uc2/sch.xlsx?project=SP-01", headers=est).status_code == 200

    # 3. UC3: quotation from the UC2 quantities
    sp01 = client.get("/api/uc3/sp01").json()
    lines = [dict(item_code=l["item_code"], qty=l["qty"]) for l in sp01["input_lines"]]
    q = client.post("/api/uc3/quotes", headers=est, json={"lines": lines, "quantity_sources": sp01["input_lines"]}).json()
    assert q["view"]["totals"]["total_selling_value"] == "348423.53"

    # 4. UC2 reconciliation against that quotation (FR-2-04)
    rec = client.get(f"/api/uc2/sch?project=SP-01&quote_id={q['id']}").json()["reconciliation"]
    pd = {r["item_code"]: r for r in rec["rows"]}["LC-PD360-8M"]
    assert (pd["scheduled_with_spare"], pd["priced"], pd["difference"], pd["flagged"]) == (462, 513, 51, True)
    assert q["quote_no"] in rec["priced_label"]

    # 5. approval
    assert client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=est).json()["route"]["approver"] == "GM Sales"
    a = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=gm, json={"decision": "approve", "comment": "ok"}).json()
    assert a["status"] == "Approved"

    # 6. exports
    for kind in ("customer.xlsx", "customer.pdf", "internal.xlsx", "internal.pdf"):
        r = client.get(f"/api/uc3/quotes/{q['id']}/{kind}", headers=est)
        assert r.status_code == 200 and len(r.content) > 1000, kind
    cx = client.get(f"/api/uc3/quotes/{q['id']}/customer.xlsx", headers=est).content
    wb = load_workbook(io.BytesIO(cx))
    assert 348423.53 in [c.value for row in wb.active.iter_rows() for c in row]

    # 6b. the customer files carry no cost, discount, customs, margin or approval content
    #     (every xlsx part, every decoded PDF stream: the M5 leak scan)
    from test_m5_customer_docs import leaks, pdf_text, xlsx_text
    from beta_demo import pricing
    svc = client.app.state.uc3
    priced = pricing.price_quote(q["inputs"]["lines"], svc.items(), svc.settings())
    cp = client.get(f"/api/uc3/quotes/{q['id']}/customer.pdf", headers=est).content
    for name, text in (("customer.xlsx", xlsx_text(cx)), ("customer.pdf", pdf_text(cp))):
        assert leaks(text, priced) == [], (name, leaks(text, priced))
        assert "GM Sales" not in text, name

    # 6c. the value band above 500,000 routes to the Managing Director (AP-03): scenario S3
    q3 = client.post("/api/uc3/quotes/from-scenario/S3", headers=est).json()
    r3 = client.post(f"/api/uc3/quotes/{q3['id']}/submit", headers=est).json()["route"]
    assert (r3["approver"], r3["decided_by"]) == ("Managing Director", "AP-03")
    assert [s["approver"] for s in r3["route"]] == ["Managing Director"]

    # 7. the audit trail holds the chain
    actions = [e["action"] for e in client.get("/api/audit?limit=500").json()]
    for a_ in ("export_count_report", "export_sch", "create_quotation", "submit_quotation", "approve_quotation",
               "export_quotation"):
        assert a_ in actions, a_


# ---------------------------------------------------------------- FR-3-09 HVAC pricing (PORTED)

def _row(model, size, qty, level="L09"):
    return {"level": level, "ref": "x", "model": model, "size": size, "qty": qty, "verified": True}


@pytest.fixture(scope="module")
def hp():
    from beta_demo import hvac_pricing
    return hvac_pricing


@pytest.fixture(scope="module")
def items_settings(repo):
    from beta_demo import pricing
    return pricing.load_items(repo), pricing.load_settings(repo)


def test_ported_exact_model_and_size_are_matched_and_priced(hp, items_settings):
    from beta_demo.pricing import price_quote
    items, settings = items_settings
    r = hp.price_outlet_rows([_row("SAG", "300x150", 3), _row("SAG", "300x150", 2, level="L10")], items, settings, "SYNTHETIC")
    assert [(m["item_code"], m["qty"]) for m in r["matched"]] == [("GR-SAG-300X150", D(5))]
    want = price_quote({"GR-SAG-300X150": D(5)}, items, settings, tc_allowance=D(0))
    assert r["quote"]["totals"]["price"] == want["totals"]["price"]
    assert r["unmatched"] == [] and r["price_label"].startswith("SYNTHETIC")


def test_ported_lines_without_an_exact_item_are_flagged_not_guessed(hp, items_settings):
    items, settings = items_settings
    r = hp.price_outlet_rows([_row("Grilles and registers|0 deg|Supply", "300x150", 1), _row("4WSAD-4WRAD", "300x300", 1),
                              _row("EAL-2", "1000x1000", 1), _row("SLG12", "per m", 1), _row("SAG", "333x111", 1)],
                             items, settings, "SYNTHETIC")
    reasons = {u["model"]: u["reason"] for u in r["unmatched"]}
    assert set(reasons) == {"Grilles and registers|0 deg|Supply", "4WSAD-4WRAD", "EAL-2", "SLG12", "SAG"}
    assert "per m" in reasons["SLG12"] and "no manufactured item" in reasons["SAG"]
    assert r["matched"] == [] and r["quote"] is None


def test_ported_every_output_says_synthetic_price(hp, items_settings):
    items, settings = items_settings
    r = hp.price_outlet_rows([_row("SAR", "150x150", 4)], items, settings, "STAND-IN")
    assert r["price_label"].startswith("SYNTHETIC") and all(m["price_source"] == "synthetic" for m in r["matched"])
    assert "STAND-IN" in r["data_class"] and "SYNTHETIC" in r["data_class"]


def test_hvac_pricing_of_specimen3_through_the_api(client):
    h = as_user(client, "Estimator")
    s = client.post("/api/uc1b/schedules/specimen/specimen3", headers=h)
    assert s.status_code == 200, s.text
    r = client.get(f"/api/uc3/hvac-pricing/{s.json()['id']}", headers=h).json()
    assert r["lines"] == r["matched_lines"] + len(r["unmatched"])
    assert r["price_label"].startswith("SYNTHETIC")
    assert r["unverified_sizes"] > 0                      # not-checked lines are counted, never hidden
