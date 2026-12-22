"""Phase 1 hardening: engine-level validation, below-cost pricing, duplicate lines, rounding."""
from decimal import Decimal

import pytest

import approval
from pricing import PricingInputError, money, price_quote, rounded_lines, rounding_differences
from rules import load_items, load_quantities, load_rules, with_rule
from whatif import what_if

D = Decimal
UAE = {"country": "UAE", "credit_limit_aed": 2000000, "payment_terms_days": 90}


@pytest.fixture(scope="module")
def items():
    return load_items()


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def errors_of(*args, **kwargs):
    with pytest.raises(PricingInputError) as exc:
        price_quote(*args, **kwargs)
    return exc.value.errors


# ---------- Task 2: validation ----------

def test_negative_quantity(items, rules):
    errs = errors_of([{"item_code": "LC-PB4G", "qty": -5}], items, rules)
    assert errs == ["Line 1 (LC-PB4G): quantity -5 is negative"]


def test_negative_quantity_dict_input(items, rules):
    assert "quantity -5 is negative" in errors_of({"LC-PB4G": -5}, items, rules)[0]


@pytest.mark.parametrize("qty", ["abc", float("nan"), float("inf"), None, True])
def test_quantity_must_be_a_number(items, rules, qty):
    assert "Line 1 (LC-PB4G): quantity" in errors_of([{"item_code": "LC-PB4G", "qty": qty}], items, rules)[0]


def test_negative_unit_price(items, rules):
    bad = dict(items, **{"LC-PB4G": dict(items["LC-PB4G"], supplier_list_price_aed=D("-400"))})
    assert errors_of({"LC-PB4G": 1}, bad, rules) == [
        "Line 1 (LC-PB4G): unit rate -400 in the item master is negative"]


def test_missing_unit_price(items, rules):
    bad = dict(items, **{"LC-PB4G": dict(items["LC-PB4G"], supplier_list_price_aed=None, std_cost_aed=None)})
    assert "no unit rate" in errors_of({"LC-PB4G": 1}, bad, rules)[0]


def test_unknown_item_code(items, rules):
    assert errors_of({"NOT-AN-ITEM": 1}, items, rules) == [
        "Line 1 (NOT-AN-ITEM): unknown item code (not in the item master)"]


def test_missing_item_code(items, rules):
    assert errors_of([{"item_code": "", "qty": 3}], items, rules) == ["Line 1: item code is missing"]


def test_zero_margin_is_valid_and_price_equals_cost(items, rules):
    t = price_quote(load_quantities(), items, with_rule(rules, "margin_pct", "0"))["totals"]
    assert t["price"] == t["total_cost"] == D("262160.00")
    assert t["grand_total"] == D("302160.00")
    assert t["margin_pct"] == 0


@pytest.mark.parametrize("margin", ["1", "1.0", "1.2", "-0.05"])
def test_invalid_margin(items, rules, margin):
    errs = errors_of({"LC-PB4G": 1}, items, with_rule(rules, "margin_pct", margin))
    assert len(errs) == 1 and "margin" in errs[0]


def test_invalid_line_margin(items, rules):
    assert "margin" in errors_of([{"item_code": "LC-PB4G", "qty": 1, "margin_pct": "1"}], items, rules)[0]


@pytest.mark.parametrize("discount, message", [
    ("-0.1", "Line 1 (LC-PB4G): supplier discount -0.1 is negative"),
    ("1.5", "Line 1 (LC-PB4G): supplier discount 1.5 must be at most 100% (as a fraction)"),
])
def test_invalid_supplier_discount(items, rules, discount, message):
    r = with_rule(rules, "supplier_discount_pct", discount, scope="origin", match="Imported")
    assert errors_of({"LC-PB4G": 1}, items, r) == [message]


@pytest.mark.parametrize("discount", ["-0.1", "1.5"])
def test_invalid_customer_discount(items, rules, discount):
    errs = errors_of([{"item_code": "LC-PB4G", "qty": 1, "customer_discount_pct": discount}], items, rules)
    assert "customer discount" in errs[0]


@pytest.mark.parametrize("customs", ["-0.05", "1.5", "five"])
def test_invalid_customs(items, rules, customs):
    r = with_rule(rules, "customs_pct", customs, scope="origin", match="Imported")
    assert "customs" in errors_of({"LC-PB4G": 1}, items, r)[0]


@pytest.mark.parametrize("special", ["0", "-10", "abc"])
def test_invalid_special_price(items, rules, special):
    errs = errors_of([{"item_code": "LC-PB4G", "qty": 1, "special_price": special}], items, rules)
    assert "special price" in errs[0]


def test_negative_tc_allowance(items, rules):
    assert errors_of({"LC-PB4G": 1}, items, rules, tc_allowance=-1) == ["T&C allowance -1 is negative"]


def test_all_errors_reported_together(items, rules):
    errs = errors_of([{"item_code": "LC-PB4G", "qty": -1}, {"item_code": "NOPE", "qty": 1},
                      {"item_code": "LC-FR1G", "qty": 2, "special_price": "-1"}], items, rules)
    assert len(errs) == 3
    assert [e.split(":")[0] for e in errs] == ["Line 1 (LC-PB4G)", "Line 2 (NOPE)", "Line 3 (LC-FR1G)"]


def test_zero_quantity_lines_are_reported_not_hidden(items, rules):
    q = price_quote([{"item_code": "LC-PB4G", "qty": 0}, {"item_code": "LC-FR1G", "qty": 2}], items, rules)
    assert q["zero_qty_lines"] == [1]
    assert [l["line_no"] for l in q["lines"]] == [2]


def test_line_options_with_list_input_rejected(items, rules):
    with pytest.raises(PricingInputError):
        price_quote([{"item_code": "LC-PB4G", "qty": 1}], items, rules, line_options={"LC-PB4G": {}})


# ---------- Task 3: special price below cost ----------

def test_special_price_below_cost_is_flagged(items, rules):
    q = price_quote([{"item_code": "LC-PB4G", "qty": 10, "special_price": 100}], items, rules, tc_allowance=0)
    line = q["lines"][0]
    assert line["below_cost"] is True
    assert line["line_margin_pct"] == D("-1.1")              # 1 - 2,100 / 1,000
    assert q["below_cost_lines"] == [1]
    assert "Line 1 (LC-PB4G) is priced below cost" in q["warnings"][0]
    assert "Overall margin is negative" in q["warnings"][1]
    # Approval is still decided by the existing matrix: special price (AP-06) and margin < 8% (AP-05)
    r = approval.evaluate(approval.metrics_from_quote(q, UAE))
    assert {"AP-05", "AP-06"} <= set(r["fired"]) and r["approver"] == "Managing Director"


def test_one_line_below_cost_healthy_overall_margin(items, rules):
    lines = [{"item_code": c, "qty": q} for c, q in load_quantities().items()]
    lines[3]["special_price"] = D("200")                    # LC-PB4G landed cost is 210
    q = price_quote(lines, items, rules)
    assert q["below_cost_lines"] == [4]
    assert q["totals"]["margin_pct"] == D("0.1428")          # above the 12% floor
    r = approval.evaluate(approval.metrics_from_quote(q, UAE))
    assert r["fired"] == ["AP-02", "AP-06"] and r["approver"] == "GM Sales"


def test_customer_discount_can_push_line_below_cost(items, rules):
    q = price_quote([{"item_code": "LC-PB4G", "qty": 1, "customer_discount_pct": "0.2"}], items, rules)
    assert q["lines"][0]["below_cost"] is True                # 247.06 x 0.8 = 197.65 < 210


def test_normal_quote_has_no_warnings(items, rules):
    q = price_quote(load_quantities(), items, rules)
    assert q["below_cost_lines"] == [] and q["warnings"] == [] and q["zero_qty_lines"] == []


# ---------- Task 4: duplicate items ----------

def test_duplicate_items_keep_their_own_options(items, rules):
    q = price_quote([{"item_code": "LC-PB4G", "qty": 10},
                     {"item_code": "LC-PB4G", "qty": 10, "customer_discount_pct": "0.10"},
                     {"item_code": "LC-PB4G", "qty": 5, "special_price": "300"}], items, rules, tc_allowance=0)
    assert [l["line_no"] for l in q["lines"]] == [1, 2, 3]
    assert [money(l["line_value"]) for l in q["lines"]] == [D("2470.59"), D("2223.53"), D("1500.00")]
    assert q["totals"]["price"] == D("6194.12")
    assert q["totals"]["total_cost"] == D("5250.00")         # 25 x 210


def test_duplicate_lines_flow_into_approval_metrics(items, rules):
    q = price_quote([{"item_code": "LC-PB4G", "qty": 10},
                     {"item_code": "LC-PB4G", "qty": 10, "customer_discount_pct": "0.11"}], items, rules)
    m = approval.metrics_from_quote(q, UAE)
    assert m["max_customer_discount_pct"] == D("0.11")       # not lost, so AP-06 can fire
    assert "AP-06" in approval.evaluate(m)["fired"]


def test_brand_swap_keeps_separate_lines(items, rules):
    lines = [{"item_code": "LC-PD360-8M", "qty": 10}, {"item_code": "LC-PD360-8M", "qty": 5,
                                                         "customer_discount_pct": "0.05"}]
    w = what_if(lines, items, rules, swaps={"LC-PD360-8M": "LC-ESY-PD360"})
    assert [(l["item_code"], l["customer_discount_pct"]) for l in w["scenario"]["lines"]] == [
        ("LC-ESY-PD360", 0), ("LC-ESY-PD360", D("0.05"))]


def test_list_and_dict_input_give_identical_totals(items, rules):
    as_dict = price_quote(load_quantities(), items, rules)["totals"]
    as_list = price_quote([{"item_code": c, "qty": q} for c, q in load_quantities().items()], items, rules)["totals"]
    assert as_dict == as_list


# ---------- Task 5: rounding ----------

def test_default_rounding_keeps_acceptance_total(items, rules):
    q = price_quote(load_quantities(), items, rules)
    assert q["totals"]["grand_total"] == D("348423.53")
    assert sum(rounded_lines(q["lines"], "line_value")) == q["totals"]["price"]


def test_rounding_difference_is_documented(items, rules):
    # Current policy: printed qty x unit price differs from the line value on 7 lines,
    # by at most 1.81 AED; the printed products add up to 308,422.10, not 308,423.53.
    diffs = rounding_differences(price_quote(load_quantities(), items, rules))
    assert len(diffs) == 7
    assert max(abs(d["difference"]) for d in diffs) == D("1.81")
    assert sum(d["printed_product"] for d in diffs) == D("308422.10")


def test_round_unit_prices_policy_is_consistent_but_changes_total(items, rules):
    q = price_quote(load_quantities(), items, rules, round_unit_prices=True)
    assert rounding_differences(q) == []
    assert q["totals"]["grand_total"] == D("348422.10")      # 1.43 below the acceptance figure
    assert q["totals"]["total_cost"] == D("262160.00")       # cost is not affected
