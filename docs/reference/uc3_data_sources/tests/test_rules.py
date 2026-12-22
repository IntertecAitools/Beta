"""Rules come from data/rules.csv: changing the file changes the price."""
import csv
import shutil
from decimal import Decimal

import pytest

from pricing import price_quote
from rules import DATA, load_items, load_quantities, load_rules, rule_value
from whatif import what_if


@pytest.fixture(scope="module")
def items():
    return load_items()


def _set_margin(src, dst, value):
    rows = list(csv.DictReader(open(src, newline="", encoding="utf-8")))
    for r in rows:
        if r["parameter"] == "margin_pct":
            r["value"] = value
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def test_margin_from_file_changes_total(tmp_path, items):
    path = tmp_path / "rules.csv"
    shutil.copy(DATA / "rules.csv", path)

    _set_margin(path, path, "0.20")
    q20 = price_quote(load_quantities(), items, load_rules(path))["totals"]
    assert q20["price"] == Decimal("327700.00")          # 262,160 / 0.80
    assert q20["grand_total"] == Decimal("367700.00")
    assert q20["margin_pct"] == Decimal("0.2000")

    _set_margin(path, path, "0.15")
    q15 = price_quote(load_quantities(), items, load_rules(path))["totals"]
    assert q15["grand_total"] == Decimal("348423.53")


def test_rule_precedence(items):
    rules = load_rules()
    assert rule_value(rules, "supplier_discount_pct", items["LC-PB4G"]) == Decimal("0.50")   # origin
    assert rule_value(rules, "supplier_discount_pct", items["LC-FR1G"]) == Decimal("0.00")   # item exception
    assert rule_value(rules, "supplier_discount_pct", items["LC-ESY-PD360"]) == Decimal("0.45")  # brand
    assert rule_value(rules, "currency") == "AED"


def test_what_if_margin(items):
    r = what_if(load_quantities(), items, load_rules(), margin=Decimal("0.20"))
    assert r["base"]["totals"]["grand_total"] == Decimal("348423.53")
    assert r["scenario"]["totals"]["grand_total"] == Decimal("367700.00")
    assert r["delta"]["grand_total"] == Decimal("19276.47")


def test_what_if_supplier_discount(items):
    # 40% instead of 50% on imported items; frames stay at 0%
    r = what_if(load_quantities(), items, load_rules(), supplier_discount=Decimal("0.40"))
    t = r["scenario"]["totals"]
    assert t["imported_after_discount"] == Decimal("248090.00")   # 408,900 x 0.6 + 2,750
    assert t["imported_with_customs"] == Decimal("260494.50")
    assert t["total_cost"] == Decimal("305094.50")
    assert t["grand_total"] == Decimal("398934.71")               # 305,094.50 / 0.85 + 40,000


def test_what_if_brand_swap(items):
    # Schneider presence detector -> ESYLUX (650 list, 45% discount, 5% customs)
    r = what_if(load_quantities(), items, load_rules(), swaps={"LC-PD360-8M": "LC-ESY-PD360"})
    t = r["scenario"]["totals"]
    assert "LC-PD360-8M" not in {l["item_code"] for l in r["scenario"]["lines"]}
    assert t["total_cost"] == Decimal("320064.88")                # 262,160 - 134,662.50 + 192,567.375
    assert t["grand_total"] == Decimal("416546.91")


def test_what_if_does_not_mutate_inputs(items):
    rules, qty = load_rules(), load_quantities()
    what_if(qty, items, rules, margin=Decimal("0.3"), supplier_discount=Decimal("0.1"),
            swaps={"LC-PD360-8M": "LC-ESY-PD360"})
    assert price_quote(qty, items, rules)["totals"]["grand_total"] == Decimal("348423.53")
