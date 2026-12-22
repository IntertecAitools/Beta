"""Stage 5b, FR-3-09: price HVAC outlet-schedule lines from the manufactured item list.

Mapping only from data in the repository: an exact (model_code, size) of a manufactured item with unit EA in
data/erp_item_master.csv. Anything else is flagged with its reason, never guessed. Every price is SYNTHETIC (all 108
manufactured items carry price_source = synthetic). The new module is imported inside each test.
"""
from __future__ import annotations

from decimal import Decimal

from pricing import price_quote
from rules import load_items, load_rules


def _hp():
    import hvac_pricing
    return hvac_pricing


def _row(model, size, qty, level="L09", apt="3BR-TYP-A"):
    return {"level": level, "apartment_type": apt, "model": model, "size": size, "qty": qty, "lines": 1,
            "airflow_lps": 0.0, "tags": []}


def test_exact_model_and_size_are_matched_and_priced_with_the_existing_engine():
    hp = _hp()
    r = hp.price_outlet_schedule({"rows": [_row("SAG", "300x150", 3), _row("SAG", "300x150", 2, level="L10")],
                                  "provenance": "SYNTHETIC"})
    assert [(m["item_code"], m["qty"]) for m in r["matched"]] == [("GR-SAG-300X150", Decimal(5))]
    want = price_quote({"GR-SAG-300X150": Decimal(5)}, load_items(), load_rules(), tc_allowance=Decimal(0))
    assert r["quote"]["totals"]["price"] == want["totals"]["price"]
    assert r["unmatched"] == [] and r["price_label"].startswith("SYNTHETIC")


def test_lines_without_an_exact_item_are_flagged_not_guessed():
    hp = _hp()
    r = hp.price_outlet_schedule({"rows": [
        _row("Grilles and registers|0 deg|Supply", "300x150", 1),   # stand-in catalogue name, not an item code
        _row("4WSAD-4WRAD", "300x300", 1),                           # combined catalogue model
        _row("EAL-2", "1000x1000", 1),                               # item master spells EAL2: not matched
        _row("SLG12", "per m", 1),                                   # priced per metre: quantity rule not defined
        _row("SAG", "333x111", 1)], "provenance": "SYNTHETIC"})      # no such size
    reasons = {u["model"]: u["reason"] for u in r["unmatched"]}
    assert set(reasons) == {"Grilles and registers|0 deg|Supply", "4WSAD-4WRAD", "EAL-2", "SLG12", "SAG"}
    assert "per m" in reasons["SLG12"] and "no manufactured item" in reasons["SAG"]
    assert r["matched"] == [] and r["quote"] is None


def test_every_output_says_synthetic_price():
    hp = _hp()
    r = hp.price_outlet_schedule({"rows": [_row("SAR", "150x150", 4)], "provenance": "STAND-IN"})
    assert r["price_label"].startswith("SYNTHETIC")
    assert all(m["price_source"] == "synthetic" for m in r["matched"])
    assert "STAND-IN" in r["data_class"] and "SYNTHETIC" in r["data_class"]


def test_priced_lines_shown_under_the_hvac_outlet_schedule(tmp_path, monkeypatch):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    import db
    from uc1 import gateway as gw
    from uc1.database import crud
    from uc2 import sch_export as sx
    monkeypatch.setattr(sx, "OUTPUT", tmp_path / "uc2_output")
    monkeypatch.setattr(sx, "OFFICIAL_HANDOFF", tmp_path / "uc2_output" / "uc3_handoff_sch.csv")
    assert "isolated" in str(db.DB_PATH)                                 # conftest: never the real quotes.duckdb
    gw.ensure()
    pid = crud.create_project("STAGE5 HVAC PRICING PAGE (SYNTHETIC)", is_synthetic=True)
    crud.add_schedule_items([{"project_id": pid, "schedule_type": "consultant", "tag": "A1", "floor": "L09",
                              "room": "3BR-TYP-A", "selected_model": "SAG", "selected_size": "300x150",
                              "quantity": 2, "airflow": 86.0, "status": "ok", "approval_status": "approved",
                              "engineer_approved": True, "input_issues": [], "is_synthetic": True}])
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "poc_app.py"), default_timeout=120).run()
    at.switch_page("poc_pages/uc2_schedule.py").run()
    [s for s in at.selectbox if s.label == "UC1 project"][-1].select(pid).run()
    assert not at.exception
    assert any("SYNTHETIC price" in m.value for m in at.markdown)
