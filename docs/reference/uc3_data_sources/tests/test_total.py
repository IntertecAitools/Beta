"""Acceptance test: Beta's lighting-control costing sheet sample."""
from decimal import Decimal

import pytest

from pricing import price_quote, rounded_lines
from rules import load_items, load_quantities, load_rules


@pytest.fixture(scope="module")
def quote():
    return price_quote(load_quantities(), load_items(), load_rules())


def test_sample_quantities():
    assert load_quantities() == {
        "LC-PD360-8M": 513, "LC-HB360-10M": 159, "LC-BRT-TMP": 2, "LC-PB4G": 55,
        "LC-FR1G": 55, "LC-LCP-IP65": 57, "LC-CBL-C1219": 55,
    }


@pytest.mark.parametrize("field, expected", [
    ("imported_after_discount", "207200.00"),
    ("imported_with_customs", "217560.00"),
    ("local_cost", "44600.00"),
    ("total_cost", "262160.00"),
    ("price", "308423.53"),
    ("tc_allowance", "40000.00"),
    ("total_selling_value", "348423.53"),
    ("vat", "0.00"),
    ("grand_total", "348423.53"),
])
def test_acceptance_totals(quote, field, expected):
    assert quote["totals"][field] == Decimal(expected)


def test_overall_margin_is_15pct(quote):
    assert quote["totals"]["margin_pct"] == Decimal("0.1500")


def test_all_money_is_decimal(quote):
    for line in quote["lines"]:
        for key in ("unit_rate", "landed_unit_cost", "line_cost", "unit_price", "line_value"):
            assert isinstance(line[key], Decimal)
    assert all(isinstance(v, Decimal) for k, v in quote["totals"].items() if k != "currency")


def test_frames_not_discounted_but_pay_customs(quote):
    frame = next(l for l in quote["lines"] if l["item_code"] == "LC-FR1G")
    assert frame["supplier_discount_pct"] == 0
    assert frame["customs_pct"] == Decimal("0.05")
    assert frame["landed_unit_cost"] == Decimal("52.5")


def test_local_purchase_no_discount_no_customs(quote):
    for code in ("LC-LCP-IP65", "LC-CBL-C1219"):
        line = next(l for l in quote["lines"] if l["item_code"] == code)
        assert line["supplier_discount_pct"] == 0 and line["customs_pct"] == 0


def test_margin_is_on_price_not_markup(quote):
    # cost x 1.15 would give 301,484.00, which is wrong
    assert quote["totals"]["price"] != Decimal("301484.00")


def test_vat_optional_line():
    q = price_quote(load_quantities(), load_items(), load_rules(), vat_enabled=True)
    assert q["totals"]["vat"] == Decimal("17421.18")
    assert q["totals"]["grand_total"] == Decimal("365844.71")
    assert q["totals"]["margin_pct"] == Decimal("0.1500")  # VAT does not change margin


def test_rounded_lines_add_up(quote):
    assert sum(rounded_lines(quote["lines"], "line_value")) == quote["totals"]["price"]
