"""M5: UC3 costing (FR-3-01, 02, 04, 05). Tests marked PORTED come from the earlier POC
(uc3_data@f3415b4 tests/test_total.py, tests/test_validation.py, tests/test_rules.py), adapted:
discount and customs come from erp_item_master.csv (F2), settings from demo_inputs/costing_settings.csv,
and LCP/cable are 52/58 (F1). The acceptance totals are a REGRESSION OF THE DEMO'S ARITHMETIC; the
quantities are partly demo defaults (source unverified) and the commercial inputs are draft."""
from decimal import Decimal

import pytest

D = Decimal
REGRESSION = ("regression of the demo's arithmetic; quantities partly demo defaults, source unverified; "
              "commercial inputs draft")


@pytest.fixture(scope="module")
def pr():
    from beta_demo import pricing
    return pricing


@pytest.fixture(scope="module")
def items(repo, pr):
    return pr.load_items(repo)


@pytest.fixture(scope="module")
def settings(repo, pr):
    return pr.load_settings(repo)


@pytest.fixture(scope="module")
def qty(repo):
    from beta_demo.quantities import sp01_quantities
    return {l["item_code"]: l["qty"] for l in sp01_quantities(repo)}


@pytest.fixture(scope="module")
def quote(pr, qty, items, settings):
    return pr.price_quote(qty, items, settings)


def errors_of(pr, *args, **kwargs):
    with pytest.raises(pr.PricingInputError) as exc:
        pr.price_quote(*args, **kwargs)
    return exc.value.errors


# ---------------------------------------------------------------- quantities

def test_sp01_quantities_and_their_sources(repo):
    from beta_demo.quantities import sp01_quantities
    lines = {l["item_code"]: l for l in sp01_quantities(repo)}
    assert {c: l["qty"] for c, l in lines.items()} == {
        "LC-PD360-8M": 513, "LC-HB360-10M": 159, "LC-BRT-TMP": 2, "LC-PB4G": 55,
        "LC-FR1G": 55, "LC-LCP-IP65": 52, "LC-CBL-C1219": 58}
    assert "462" in lines["LC-PD360-8M"]["source"] and "51" in lines["LC-PD360-8M"]["source"]
    for code in ("LC-PB4G", "LC-FR1G", "LC-LCP-IP65", "LC-CBL-C1219"):
        assert lines[code]["class"] == "demo_default"
        assert "source unverified" in lines[code]["label"].lower()
    assert lines["LC-PD360-8M"]["class"] == "beta_data"     # equals the BRD's costing-sheet 513


def test_split_sensitivity_note(repo):
    """PORTED from rules.py sensitivity_note / alternative_splits: the 44,600 total cannot identify the split."""
    from beta_demo.quantities import alternative_splits, sensitivity_note
    note = sensitivity_note(repo)
    assert "52 x 300 + 58 x 500 = 44,600" in note
    assert "57 x 300 + 55 x 500" in note and "does not identify" in note
    assert (57, 55) in alternative_splits(repo)


# ---------------------------------------------------------------- PORTED acceptance (test_total.py)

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
def test_ported_acceptance_totals_at_15pct(quote, field, expected):
    """PORTED from test_total.py::test_acceptance_totals. Label: """ + REGRESSION
    assert quote["totals"][field] == D(expected)


def test_acceptance_331_288_89_at_10pct(pr, qty, items, settings):
    t = pr.price_quote(qty, items, settings, margin=D("0.10"))["totals"]
    assert t["total_selling_value"] == D("331288.89")         # 262,160 / 0.90 + 40,000
    assert t["margin_pct"] == D("0.1000")


def test_262160_is_total_cost(quote):
    t = quote["totals"]
    assert t["total_cost"] == D("262160.00")
    assert (D("262160") / D("0.85") + 40000).quantize(D("0.01")) == t["total_selling_value"]


def test_ported_overall_margin_excludes_tc(quote):
    """F3: overall margin = 1 - total cost / (total selling value - T&C) = 15%."""
    assert quote["totals"]["margin_pct"] == D("0.1500")


def test_ported_all_money_is_decimal(quote):
    for line in quote["lines"]:
        for key in ("unit_rate", "landed_unit_cost", "line_cost", "unit_price", "line_value"):
            assert isinstance(line[key], Decimal)


def test_ported_frames_not_discounted_but_pay_customs(quote):
    frame = next(l for l in quote["lines"] if l["item_code"] == "LC-FR1G")
    assert frame["supplier_discount_pct"] == 0 and frame["customs_pct"] == D("0.05")
    assert frame["landed_unit_cost"] == D("52.5")


def test_ported_local_purchase_no_discount_no_customs(quote):
    for code in ("LC-LCP-IP65", "LC-CBL-C1219"):
        line = next(l for l in quote["lines"] if l["item_code"] == code)
        assert line["supplier_discount_pct"] == 0 and line["customs_pct"] == 0


def test_ported_margin_is_on_price_not_markup(quote):
    assert quote["totals"]["price"] != D("301484.00")        # cost x 1.15 would be wrong


def test_ported_vat_optional_and_not_in_margin(pr, qty, items, settings):
    q = pr.price_quote(qty, items, settings, vat_enabled=True)
    assert q["totals"]["vat"] == D("17421.18") and q["totals"]["grand_total"] == D("365844.71")
    assert q["totals"]["margin_pct"] == D("0.1500")
    assert q["totals"]["total_selling_value"] == D("348423.53")    # approval value excludes VAT


def test_ported_rounded_lines_add_up(pr, quote):
    assert sum(pr.rounded_lines(quote["lines"], "line_value")) == quote["totals"]["price"]


def test_discount_and_customs_come_from_item_master(repo, items):
    rows = {r["item_code"]: r for r in repo.rows("item_master")}
    for code in ("LC-PD360-8M", "LC-FR1G", "LC-LCP-IP65", "LC-ESY-PD360"):
        assert items[code]["supplier_discount_pct"] == D(rows[code]["supplier_discount_pct"])
        assert items[code]["customs_pct"] == D(rows[code]["customs_pct"])


def test_settings_cite_costing_fields(repo):
    for r in repo.rows("costing_settings"):
        assert r["source"], r["setting"]
    s = {r["setting"]: r for r in repo.rows("costing_settings")}
    assert s["margin_pct"]["value"] == "0.15" and s["tc_allowance_aed"]["value"] == "40000"
    assert s["vat_enabled"]["value"] == "no"


# ---------------------------------------------------------------- PORTED validation (test_validation.py)

def test_ported_negative_quantity(pr, items, settings):
    assert errors_of(pr, [{"item_code": "LC-PB4G", "qty": -5}], items, settings) == [
        "Line 1 (LC-PB4G): quantity -5 is negative"]


@pytest.mark.parametrize("q", ["abc", float("nan"), float("inf"), None, True])
def test_ported_quantity_must_be_a_number(pr, items, settings, q):
    assert "Line 1 (LC-PB4G): quantity" in errors_of(pr, [{"item_code": "LC-PB4G", "qty": q}], items, settings)[0]


def test_ported_negative_unit_price(pr, items, settings):
    bad = dict(items, **{"LC-PB4G": dict(items["LC-PB4G"], supplier_list_price_aed=D("-400"))})
    assert errors_of(pr, {"LC-PB4G": 1}, bad, settings) == ["Line 1 (LC-PB4G): unit rate -400 in the item master is negative"]


def test_ported_missing_unit_price(pr, items, settings):
    bad = dict(items, **{"LC-PB4G": dict(items["LC-PB4G"], supplier_list_price_aed=None, std_cost_aed=None)})
    assert "no unit rate" in errors_of(pr, {"LC-PB4G": 1}, bad, settings)[0]


def test_ported_unknown_and_missing_item_code(pr, items, settings):
    assert errors_of(pr, {"NOT-AN-ITEM": 1}, items, settings) == [
        "Line 1 (NOT-AN-ITEM): unknown item code (not in the item master)"]
    assert errors_of(pr, [{"item_code": "", "qty": 3}], items, settings) == ["Line 1: item code is missing"]


def test_ported_zero_margin_price_equals_cost(pr, qty, items, settings):
    t = pr.price_quote(qty, items, settings, margin="0")["totals"]
    assert t["price"] == t["total_cost"] == D("262160.00") and t["grand_total"] == D("302160.00")


@pytest.mark.parametrize("margin", ["1", "1.0", "1.2", "-0.05"])
def test_ported_invalid_margin(pr, items, settings, margin):
    errs = errors_of(pr, {"LC-PB4G": 1}, items, settings, margin=margin)
    assert len(errs) == 1 and "margin" in errs[0]


@pytest.mark.parametrize("discount, message", [
    ("-0.1", "Line 1 (LC-PB4G): supplier discount -0.1 is negative"),
    ("1.5", "Line 1 (LC-PB4G): supplier discount 1.5 must be at most 100% (as a fraction)"),
])
def test_ported_invalid_supplier_discount(pr, items, settings, discount, message):
    bad = dict(items, **{"LC-PB4G": dict(items["LC-PB4G"], supplier_discount_pct=D(discount))})
    assert errors_of(pr, {"LC-PB4G": 1}, bad, settings) == [message]


@pytest.mark.parametrize("discount", ["-0.1", "1.5"])
def test_ported_invalid_customer_discount(pr, items, settings, discount):
    errs = errors_of(pr, [{"item_code": "LC-PB4G", "qty": 1, "customer_discount_pct": discount}], items, settings)
    assert "customer discount" in errs[0]


@pytest.mark.parametrize("special", ["0", "-10", "abc"])
def test_ported_invalid_special_price(pr, items, settings, special):
    errs = errors_of(pr, [{"item_code": "LC-PB4G", "qty": 1, "special_price": special,
                           "special_price_reason": "x"}], items, settings)
    assert "special price" in errs[0]


def test_special_price_reason_required(pr, items, settings):
    """F5: costing_fields.csv 'Special price reason: Required when a special price is set'."""
    errs = errors_of(pr, [{"item_code": "LC-PB4G", "qty": 1, "special_price": "240"}], items, settings)
    assert errs == ["Line 1 (LC-PB4G): special price reason is required when a special price is set"]
    ok = pr.price_quote([{"item_code": "LC-PB4G", "qty": 1, "special_price": "240",
                          "special_price_reason": "Matching competitor"}], items, settings)
    assert ok["lines"][0]["special_price_reason"] == "Matching competitor"


def test_ported_negative_tc_allowance(pr, items, settings):
    assert errors_of(pr, {"LC-PB4G": 1}, items, settings, tc_allowance=-1) == ["T&C allowance -1 is negative"]


def test_ported_all_errors_reported_together(pr, items, settings):
    errs = errors_of(pr, [{"item_code": "LC-PB4G", "qty": -1}, {"item_code": "NOPE", "qty": 1},
                          {"item_code": "LC-FR1G", "qty": 2, "special_price": "-1", "special_price_reason": "x"}],
                     items, settings)
    assert [e.split(":")[0] for e in errs] == ["Line 1 (LC-PB4G)", "Line 2 (NOPE)", "Line 3 (LC-FR1G)"]


def test_ported_zero_quantity_lines_are_reported_not_hidden(pr, items, settings):
    q = pr.price_quote([{"item_code": "LC-PB4G", "qty": 0}, {"item_code": "LC-FR1G", "qty": 2}], items, settings)
    assert q["zero_qty_lines"] == [1] and [l["line_no"] for l in q["lines"]] == [2]


def test_ported_special_price_below_cost_is_flagged(pr, items, settings):
    q = pr.price_quote([{"item_code": "LC-PB4G", "qty": 10, "special_price": 100, "special_price_reason": "test"}],
                       items, settings, tc_allowance=0)
    line = q["lines"][0]
    assert line["below_cost"] is True and line["line_margin_pct"] == D("-1.1")
    assert q["below_cost_lines"] == [1] and "priced below cost" in q["warnings"][0]
    assert "Overall margin is negative" in q["warnings"][1]


def test_ported_customer_discount_can_push_line_below_cost(pr, items, settings):
    q = pr.price_quote([{"item_code": "LC-PB4G", "qty": 1, "customer_discount_pct": "0.2"}], items, settings)
    assert q["lines"][0]["below_cost"] is True               # 247.06 x 0.8 = 197.65 < 210


def test_ported_normal_quote_has_no_warnings(quote):
    assert quote["below_cost_lines"] == [] and quote["warnings"] == [] and quote["zero_qty_lines"] == []


def test_ported_duplicate_items_keep_their_own_options(pr, items, settings):
    q = pr.price_quote([{"item_code": "LC-PB4G", "qty": 10},
                        {"item_code": "LC-PB4G", "qty": 10, "customer_discount_pct": "0.10"},
                        {"item_code": "LC-PB4G", "qty": 5, "special_price": "300", "special_price_reason": "r"}],
                       items, settings, tc_allowance=0)
    assert [pr.money(l["line_value"]) for l in q["lines"]] == [D("2470.59"), D("2223.53"), D("1500.00")]
    assert q["totals"]["price"] == D("6194.12") and q["totals"]["total_cost"] == D("5250.00")


# ---------------------------------------------------------------- PORTED what-if (test_rules.py)

def test_ported_what_if_margin(qty, items, settings):
    from beta_demo.whatif import what_if
    r = what_if(qty, items, settings, margin=D("0.20"))
    assert r["base"]["totals"]["grand_total"] == D("348423.53")
    assert r["scenario"]["totals"]["grand_total"] == D("367700.00")
    assert r["delta"]["grand_total"] == D("19276.47")


def test_ported_what_if_supplier_discount(qty, items, settings):
    """40% instead of 50% on discounted imported items; frames keep 0%."""
    from beta_demo.whatif import what_if
    t = what_if(qty, items, settings, supplier_discount=D("0.40"))["scenario"]["totals"]
    assert t["imported_after_discount"] == D("248090.00") and t["imported_with_customs"] == D("260494.50")
    assert t["total_cost"] == D("305094.50") and t["grand_total"] == D("398934.71")


def test_ported_what_if_brand_swap(qty, items, settings):
    from beta_demo.whatif import what_if
    r = what_if(qty, items, settings, swaps={"LC-PD360-8M": "LC-ESY-PD360"})
    assert "LC-PD360-8M" not in {l["item_code"] for l in r["scenario"]["lines"]}
    assert r["scenario"]["totals"]["total_cost"] == D("320064.88")
    assert r["scenario"]["totals"]["grand_total"] == D("416546.91")


def test_what_if_markup_is_a_scenario_only(qty, items, settings):
    """BRD demo agenda: 'markup, margin and special-pricing what-if'. Markup 15% on cost: 262,160 x 1.15."""
    from beta_demo.whatif import what_if
    r = what_if(qty, items, settings, markup=D("0.15"))
    assert r["scenario"]["totals"]["price"] == D("301484.00")
    assert r["scenario"]["totals"]["margin_pct"] == D("0.1304")
    assert r["base"]["totals"]["price"] == D("308423.53")


def test_ported_what_if_does_not_mutate_inputs(pr, qty, items, settings):
    from beta_demo.whatif import what_if
    what_if(qty, items, settings, margin=D("0.3"), supplier_discount=D("0.1"), swaps={"LC-PD360-8M": "LC-ESY-PD360"})
    assert pr.price_quote(qty, items, settings)["totals"]["grand_total"] == D("348423.53")


def test_margin_change_recalculates_under_a_second(pr, qty, items, settings):
    """BRD UC3 acceptance: 'a change of margin recalculates in under a second'."""
    import time
    t0 = time.perf_counter()
    for m in ("0.10", "0.12", "0.15", "0.20"):
        pr.price_quote(qty, items, settings, margin=m)
    assert time.perf_counter() - t0 < 1.0


def test_api_price_and_errors(client):
    from conftest import as_user
    h = as_user(client, "Estimator")
    base = client.get("/api/uc3/sp01", headers=h).json()
    assert base["totals"]["total_selling_value"] == "348423.53"
    assert "does not identify" in base["sensitivity_note"]
    r = client.post("/api/uc3/price", headers=h, json={"lines": base["input_lines"], "margin_pct": "0.10"})
    assert r.status_code == 200 and r.json()["totals"]["total_selling_value"] == "331288.89"
    bad = client.post("/api/uc3/price", headers=h, json={"lines": [{"item_code": "X", "qty": -1},
                                                                   {"item_code": "LC-PB4G", "qty": "a"}]})
    assert bad.status_code == 422 and len(bad.json()["detail"]["errors"]) == 2


def test_sp01_mismatch_with_the_brd_is_a_readable_409(client, monkeypatch):
    """Close-out 8: when UC2's P+C (with spare, plus the illustrative rows) no longer equals the BRD's 513,
    /api/uc3/sp01 refuses with 409 and a message naming the item and both figures, not a bare 500."""
    from beta_demo import uc2
    from beta_demo.uc2 import apply_spare

    def per_line(rows, columns, spare_pct, spare_applies):          # the mutation (a) fault: spare per row
        return {c: {"base": sum(int(r[c]) for r in rows),
                    "with_spare": sum(apply_spare(int(r[c]), spare_pct) for r in rows)} for c in columns}
    monkeypatch.setattr(uc2, "column_totals_with_spare", per_line)
    r = client.get("/api/uc3/sp01")
    assert r.status_code == 409, r.text
    d = r.json()["detail"]
    assert isinstance(d, str)
    assert "LC-PD360-8M" in d and "544" in d and "513" in d and "493" in d and "51" in d
    assert "LC-HB360-10M" not in d                                    # only the item that differs is named


def test_sp01_is_200_when_the_counts_match(client):
    assert client.get("/api/uc3/sp01").status_code == 200
