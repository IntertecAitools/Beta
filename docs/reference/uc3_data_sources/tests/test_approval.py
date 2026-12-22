from decimal import Decimal

import pytest

from approval import evaluate, metrics_from_quote
from pricing import price_quote
from rules import load_items, load_quantities, load_rules

D = Decimal
UAE = {"country": "UAE", "credit_limit_aed": 2000000, "payment_terms_days": 90}


def m(value, margin="0.15", **kw):
    base = {"total_value_aed": D(value), "margin_pct": D(margin), "has_special_price": 0,
            "max_customer_discount_pct": D(0), "is_export": 0,
            "payment_terms_over_standard_days": 0, "over_credit_limit_aed": D(value) - 2000000}
    base.update(kw)
    return base


def test_sample_quote_goes_to_gm_sales():
    quote = price_quote(load_quantities(), load_items(), load_rules())
    r = evaluate(metrics_from_quote(quote, UAE))
    assert quote["totals"]["total_selling_value"] == D("348423.53")
    assert r["approver"] == "GM Sales"
    assert r["fired"] == ["AP-02"]
    assert r["status"] == "Pending approval"


def test_80k_healthy_margin_goes_to_sales_manager():
    r = evaluate(m("80000"))
    assert r["approver"] == "Sales manager" and r["fired"] == ["AP-01"]


@pytest.mark.parametrize("value, approver", [
    ("99999.99", "Sales manager"), ("100000", "GM Sales"),
    ("499999.99", "GM Sales"), ("500000", "Managing Director"), ("1200000", "Managing Director"),
])
def test_value_bands(value, approver):
    assert evaluate(m(value))["approver"] == approver


@pytest.mark.parametrize("margin, approver, rule", [
    ("0.12", "Sales manager", "AP-01"),       # at the floor: fine
    ("0.1199", "GM Sales", "AP-04"),
    ("0.0799", "Managing Director", "AP-05"),
])
def test_margin_floors(margin, approver, rule):
    r = evaluate(m("80000", margin))
    assert r["approver"] == approver and r["decided_by"] == rule


def test_low_margin_beats_band():
    assert evaluate(m("300000", "0.07"))["approver"] == "Managing Director"


def test_special_price_or_discount():
    assert evaluate(m("50000", has_special_price=1))["approver"] == "GM Sales"
    assert evaluate(m("50000", max_customer_discount_pct=D("0.10")))["approver"] == "Sales manager"
    assert evaluate(m("50000", max_customer_discount_pct=D("0.11")))["approver"] == "GM Sales"


def test_export_goes_to_export_manager_then_band():
    r = evaluate(m("348423.53", is_export=1))
    assert [s["approver"] for s in r["route"]] == ["Export sales manager", "GM Sales"]
    r = evaluate(m("80000", is_export=1))
    assert [s["approver"] for s in r["route"]] == ["Export sales manager", "Sales manager"]


def test_finance_check_on_credit_limit():
    r = evaluate(m("80000", over_credit_limit_aed=D("1")))
    assert [s["approver"] for s in r["route"]] == ["Finance manager", "Sales manager"]


def test_metrics_from_quote_with_line_options():
    quote = price_quote(load_quantities(), load_items(), load_rules(),
                        line_options={"LC-PB4G": {"customer_discount_pct": "0.12"}})
    export_customer = {"country": "Nigeria", "credit_limit_aed": 2000000, "payment_terms_days": 90}
    metrics = metrics_from_quote(quote, export_customer, payment_terms_days=120)
    assert metrics["max_customer_discount_pct"] == D("0.12")
    assert metrics["is_export"] == 1
    r = evaluate(metrics)
    assert set(r["fired"]) == {"AP-02", "AP-06", "AP-07", "AP-08"}
    assert [s["approver"] for s in r["route"]] == ["Export sales manager", "Finance manager", "GM Sales"]
