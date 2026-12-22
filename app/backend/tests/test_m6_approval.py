"""M6: approval routing (FR-3-06, simulated), workflow, audit, exports.

Tests marked PORTED come from uc3_data@f3415b4/tests/test_approval.py and tests/test_validation.py.
Scenario tests S1-S9: EXPECTED BY THE EARLIER POC, ASSUMPTION, NOT BETA DATA.
"""
import io
import re
from decimal import Decimal

import pytest

from conftest import as_user

D = Decimal
UAE = {"country": "UAE", "credit_limit_aed": "2000000", "payment_terms_days": "90"}


@pytest.fixture(scope="module")
def ap(repo):
    from beta_demo import approval
    return approval.ApprovalRules(repo)


def m(value, margin="0.15", **kw):
    base = {"total_value_aed": D(value), "margin_pct": D(margin), "has_special_price": 0,
            "max_customer_discount_pct": D(0), "is_export": 0, "payment_terms_over_standard_days": 0,
            "over_credit_limit_aed": D(value) - 2000000}
    base.update(kw)
    return base


# ---------------------------------------------------------------- the limits file follows the matrix text

def test_every_limit_number_appears_in_the_matrix_condition_text(repo):
    """Every threshold in approval_limits.csv must be written in approval_matrix.csv (INT-01/02). Amounts appear
    as 'AED 100,000', fractions as '12%'. Comparisons against 0 or 1 encode a yes/no condition; for those
    the condition's words must appear instead (listed here)."""
    matrix = {r["rule_id"]: r["condition"] for r in repo.rows("approval_matrix")}
    all_text = " ".join(matrix.values())
    flags = {("has_special_price", "1"): "special price", ("is_export", "1"): "outside UAE",
             ("payment_terms_over_standard_days", "0"): "Payment terms longer than the customer's standard",
             ("over_credit_limit_aed", "0"): "above the customer's credit limit"}
    for lim in repo.rows("approval_limits"):
        key = (lim["metric"], lim["value"])
        if key in flags:
            assert flags[key] in matrix[lim["rule_id"]], key
            continue
        v = D(lim["value"])
        text = f"{v:,.0f}" if v >= 1 else f"{(v * 100).normalize():f}%"
        # AP-01's floor is written in AP-04 ("margin at or above the floor"; INT-02), so search all conditions
        where = matrix[lim["rule_id"]] if lim["rule_id"] != "AP-01" or lim["metric"] != "margin_pct" else all_text
        if lim["op"] == "<" and v >= 1 and text not in where:
            # AP-02 "100,000 to 499,999" is held as "< 500,000": the F6 reading (INT-13) that 499,999.50
            # belongs to GM Sales. Accept only when the text names the whole number just below the limit.
            assert f"{v - 1:,.0f}" in where, (lim["rule_id"], lim["metric"], text)
            continue
        assert text in where, (lim["rule_id"], lim["metric"], text)


def test_approver_roles_follow_the_matrix(repo):
    """approver_roles.csv holds no thresholds; its ranks are the order of the value bands in the matrix
    (AP-01 below 100,000 < AP-02 100,000 to 499,999 < AP-03 500,000 or more), and every role is named there."""
    matrix = {r["rule_id"]: r for r in repo.rows("approval_matrix")}
    roles = {r["approver"]: r for r in repo.rows("approver_roles")}
    band = [matrix[k]["approver"] for k in ("AP-01", "AP-02", "AP-03")]
    assert [roles[b]["rank"] for b in band] == ["1", "2", "3"]
    for role in roles:
        assert any(role in r["approver"] for r in matrix.values()), role


# ---------------------------------------------------------------- each rule fires on its own case

@pytest.mark.parametrize("rule, metrics, approver", [
    ("AP-01", m("80000"), "Sales manager"),
    ("AP-02", m("348423.53"), "GM Sales"),
    ("AP-03", m("650000"), "Managing Director"),
    ("AP-04", m("80000", "0.11"), "GM Sales"),
    ("AP-05", m("80000", "0.07"), "Managing Director"),
    ("AP-06", m("50000", has_special_price=1), "GM Sales"),
    ("AP-07", m("80000", over_credit_limit_aed=D("1")), "Sales manager"),
    ("AP-08", m("80000", is_export=1), "Sales manager"),
])
def test_each_rule_fires_on_its_own_case(ap, rule, metrics, approver):
    r = ap.evaluate(metrics)
    assert rule in r["fired"] and r["approver"] == approver


def test_ported_value_bands_and_f6_boundary(ap):
    """PORTED from test_approval.py::test_value_bands, plus F6: 499,999.50 -> GM Sales, 500,000.00 -> MD."""
    for value, approver in [("99999.99", "Sales manager"), ("100000", "GM Sales"), ("499999.50", "GM Sales"),
                            ("499999.99", "GM Sales"), ("500000.00", "Managing Director"), ("1200000", "Managing Director")]:
        assert ap.evaluate(m(value))["approver"] == approver, value


def test_ported_margin_floors(ap):
    assert ap.evaluate(m("80000", "0.12"))["decided_by"] == "AP-01"
    assert ap.evaluate(m("80000", "0.1199"))["decided_by"] == "AP-04"
    assert ap.evaluate(m("80000", "0.0799"))["decided_by"] == "AP-05"


def test_ported_highest_rank_wins_and_all_fired_shown(ap):
    r = ap.evaluate(m("300000", "0.07", has_special_price=1, is_export=1))
    assert r["approver"] == "Managing Director" and set(r["fired"]) == {"AP-02", "AP-04", "AP-05", "AP-06", "AP-08"}


def test_ported_special_price_or_discount(ap):
    assert ap.evaluate(m("50000", max_customer_discount_pct=D("0.10")))["approver"] == "Sales manager"
    assert ap.evaluate(m("50000", max_customer_discount_pct=D("0.11")))["approver"] == "GM Sales"


def test_ported_export_first_then_band(ap):
    assert [s["approver"] for s in ap.evaluate(m("348423.53", is_export=1))["route"]] == ["Export sales manager", "GM Sales"]


def test_ported_finance_check_on_credit_limit(ap):
    assert [s["approver"] for s in ap.evaluate(m("80000", over_credit_limit_aed=D("1")))["route"]] == [
        "Finance manager", "Sales manager"]


def test_ported_metrics_from_quote_export_terms_discount(ap, repo):
    from beta_demo import pricing
    from beta_demo.quantities import sp01_quantities
    lines = [dict(item_code=l["item_code"], qty=l["qty"]) for l in sp01_quantities(repo)]
    lines[3]["customer_discount_pct"] = "0.12"
    q = pricing.price_quote(lines, pricing.load_items(repo), pricing.load_settings(repo))
    metrics = ap.metrics(q, {"country": "Nigeria", "credit_limit_aed": "2000000", "payment_terms_days": "90"}, 120)
    r = ap.evaluate(metrics)
    assert set(r["fired"]) == {"AP-02", "AP-06", "AP-07", "AP-08"}
    assert [s["approver"] for s in r["route"]] == ["Export sales manager", "Finance manager", "GM Sales"]


def test_sample_quote_routes_on_margin_excluding_tc(ap, repo):
    from beta_demo import pricing
    from beta_demo.quantities import sp01_quantities
    q = pricing.price_quote({l["item_code"]: l["qty"] for l in sp01_quantities(repo)},
                            pricing.load_items(repo), pricing.load_settings(repo))
    met = ap.metrics(q, UAE)
    assert met["total_value_aed"] == D("348423.53") and met["margin_pct"] == D("0.1500")
    assert ap.evaluate(met)["fired"] == ["AP-02"]


# ---------------------------------------------------------------- S1-S9 through the API

EXPECTED = {"S1": ["GM Sales"], "S2": ["Sales manager"], "S3": ["Managing Director"], "S4": ["GM Sales"],
            "S5": ["Export sales manager", "GM Sales"], "S6": ["GM Sales"], "S7": ["Sales manager"],
            "S8": ["Finance manager", "GM Sales"], "S9": ["Managing Director"]}
RULE = {"S1": "AP-02", "S2": "AP-01", "S3": "AP-03", "S4": "AP-04", "S5": "AP-08", "S6": "AP-06", "S7": "AP-01",
        "S8": "AP-07", "S9": "AP-05"}


@pytest.mark.parametrize("sid", sorted(EXPECTED))
def test_scenarios_s1_s9_expected_by_the_earlier_poc(client, sid):
    """EXPECTED BY THE EARLIER POC, ASSUMPTION, NOT BETA DATA."""
    h = as_user(client, "Sales manager")
    r = client.post(f"/api/uc3/quotes/from-scenario/{sid}", headers=h)
    assert r.status_code == 200, r.text
    q = r.json()
    assert q["label"].startswith("Expected by the earlier POC, assumption, not Beta data")
    s = client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=h)
    assert s.status_code == 200, s.text
    route = s.json()["route"]
    assert [x["approver"] for x in route["route"]] == EXPECTED[sid]
    assert RULE[sid] in route["fired"]


def test_s1_total_and_s7_synthetic_prices(client):
    h = as_user(client, "Sales manager")
    s1 = client.post("/api/uc3/quotes/from-scenario/S1", headers=h).json()
    assert s1["view"]["totals"]["total_selling_value"] == "348423.53"
    s7 = client.post("/api/uc3/quotes/from-scenario/S7", headers=h).json()
    assert {l["price_source"] for l in s7["view"]["lines"]} == {"synthetic"}


# ---------------------------------------------------------------- workflow

def _new_sp01(client, role="Estimator"):
    h = as_user(client, role)
    base = client.get("/api/uc3/sp01").json()
    lines = [dict(item_code=l["item_code"], qty=l["qty"]) for l in base["input_lines"]]
    r = client.post("/api/uc3/quotes", headers=h, json={"lines": lines, "quantity_sources": base["input_lines"]})
    assert r.status_code == 200, r.text
    return r.json()


def test_full_workflow_and_audit(client):
    q = _new_sp01(client)
    est, gm = as_user(client, "Estimator"), as_user(client, "GM Sales")
    assert q["status"] == "Draft" and q["version"] == 1
    s = client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=est).json()
    assert s["status"] == "Pending approval" and s["route"]["approver"] == "GM Sales"
    a = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=gm, json={"decision": "approve", "comment": "ok"})
    assert a.status_code == 200 and a.json()["status"] == "Approved"
    assert a.json()["approved_by"] == "demo-gm-sales" and a.json()["approved_at"]
    ev = a.json()["events"]
    assert [e["action"] for e in ev] == ["create", "submit", "approve"]
    for e in ev:
        assert {"version", "ts", "user_id", "role", "from_status", "to_status", "comment"} <= set(e)
    assert ev[-1]["from_status"] == "Pending approval" and ev[-1]["to_status"] == "Approved"
    audit = [x["action"] for x in client.get("/api/audit").json()]
    assert "approve_quotation" in audit and "submit_quotation" in audit


def test_wrong_role_gets_403(client):
    q = _new_sp01(client)
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=as_user(client, "Estimator"))
    for role in ("Sales manager", "Managing Director", "Finance manager", "Export sales manager", "Estimator"):
        r = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, role),
                        json={"decision": "approve", "comment": ""})
        assert r.status_code == 403, role
    assert client.post(f"/api/uc3/quotes/{q['id']}/decision", json={"decision": "approve"}).status_code == 401


def test_arbitrary_approver_name_rejected(client):
    q = _new_sp01(client)
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=as_user(client, "Estimator"))
    r = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers={"X-Demo-User": "GM Sales"},
                    json={"decision": "approve"})
    assert r.status_code == 401


def test_only_preparers_create_and_submit(client):
    r = client.post("/api/uc3/quotes", headers=as_user(client, "GM Sales"),
                    json={"lines": [{"item_code": "LC-PB4G", "qty": 1}]})
    assert r.status_code == 403


def test_special_price_needs_sales_manager(client):
    line = {"item_code": "LC-PB4G", "qty": 10, "special_price": "240", "special_price_reason": "match"}
    assert client.post("/api/uc3/quotes", headers=as_user(client, "Estimator"), json={"lines": [line]}).status_code == 403
    assert client.post("/api/uc3/quotes", headers=as_user(client, "Sales manager"), json={"lines": [line]}).status_code == 200


def test_submitter_cannot_approve(client):
    h = as_user(client, "Sales manager")
    q = client.post("/api/uc3/quotes", headers=h, json={"lines": [{"item_code": "LC-PB4G", "qty": 10}]}).json()
    s = client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=h).json()
    assert s["route"]["approver"] == "Sales manager"
    r = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=h, json={"decision": "approve"})
    assert r.status_code == 403 and "submitted" in r.json()["detail"]


def test_rejection_needs_a_comment_and_rejects(client):
    q = _new_sp01(client)
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=as_user(client, "Estimator"))
    gm = as_user(client, "GM Sales")
    assert client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=gm, json={"decision": "reject", "comment": " "}).status_code == 422
    r = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=gm, json={"decision": "reject", "comment": "Margin too thin"})
    assert r.json()["status"] == "Rejected" and r.json()["events"][-1]["comment"] == "Margin too thin"


def test_one_rejection_rejects_a_multi_step_route(client):
    h = as_user(client, "Sales manager")
    q = client.post("/api/uc3/quotes/from-scenario/S5", headers=h).json()
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=h)
    assert client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, "GM Sales"),
                       json={"decision": "approve"}).status_code == 403          # Export sales manager signs first
    r = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, "Export sales manager"),
                    json={"decision": "reject", "comment": "Export terms missing"})
    assert r.json()["status"] == "Rejected"


def test_all_steps_must_approve(client):
    h = as_user(client, "Sales manager")
    q = client.post("/api/uc3/quotes/from-scenario/S8", headers=h).json()
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=h)
    r1 = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, "Finance manager"),
                     json={"decision": "approve", "comment": "credit checked"})
    assert r1.json()["status"] == "Pending approval"
    r2 = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, "GM Sales"), json={"decision": "approve"})
    assert r2.json()["status"] == "Approved"
    assert [s["status"] for s in r2.json()["route"]["route"]] == ["Approved", "Approved"]


def test_approve_only_once(client):
    q = _new_sp01(client)
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=as_user(client, "Estimator"))
    gm = as_user(client, "GM Sales")
    client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=gm, json={"decision": "approve"})
    again = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=gm, json={"decision": "approve"})
    assert again.status_code == 409


def test_approval_reprices_and_refuses_if_total_changed(client):
    from beta_demo import pricing
    q = _new_sp01(client)
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=as_user(client, "Estimator"))
    svc = client.app.state.uc3
    items = pricing.load_items(svc.repo)
    items["LC-PB4G"] = dict(items["LC-PB4G"], supplier_list_price_aed=D("410"))     # price list changed
    svc.items_override = items
    try:
        r = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, "GM Sales"),
                        json={"decision": "approve"})
        assert r.status_code == 409 and "changed since submission" in r.json()["detail"]
    finally:
        svc.items_override = None
    assert client.get(f"/api/uc3/quotes/{q['id']}").json()["status"] == "Pending approval"


def test_resubmit_creates_version_plus_one(client):
    q = _new_sp01(client)
    est = as_user(client, "Estimator")
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=est)
    client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, "GM Sales"),
                json={"decision": "reject", "comment": "Recheck quantities"})
    v2 = client.post(f"/api/uc3/quotes/{q['id']}/revise", headers=est).json()
    assert v2["version"] == 2 and v2["quote_no"] == q["quote_no"] and v2["status"] == "Draft"
    assert v2["parent_id"] == q["id"] and v2["id"] != q["id"]
    assert client.get(f"/api/uc3/quotes/{q['id']}").json()["status"] == "Rejected"


def test_draft_edit_reprices(client):
    q = _new_sp01(client)
    r = client.put(f"/api/uc3/quotes/{q['id']}", headers=as_user(client, "Estimator"),
                   json={"lines": q["inputs"]["lines"], "margin_pct": "0.10"})
    assert r.json()["view"]["totals"]["total_selling_value"] == "331288.89"


# ---------------------------------------------------------------- exports

def _approved(client):
    q = _new_sp01(client)
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=as_user(client, "Estimator"))
    client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, "GM Sales"), json={"decision": "approve"})
    return q


def test_customer_exports_only_after_approval_and_without_leaks(client):
    from test_m5_customer_docs import leaks, pdf_text, xlsx_text
    from beta_demo import pricing
    q = _new_sp01(client)
    est = as_user(client, "Estimator")
    assert client.get(f"/api/uc3/quotes/{q['id']}/customer.pdf", headers=est).status_code == 409
    q = _approved(client)
    x = client.get(f"/api/uc3/quotes/{q['id']}/customer.xlsx", headers=est)
    p = client.get(f"/api/uc3/quotes/{q['id']}/customer.pdf", headers=est)
    assert x.status_code == p.status_code == 200
    svc = client.app.state.uc3
    priced = pricing.price_quote(q["inputs"]["lines"], svc.items(), svc.settings())
    assert leaks(xlsx_text(x.content), priced) == [] and leaks(pdf_text(p.content), priced) == []
    assert "GM Sales" not in xlsx_text(x.content) and "GM Sales" not in pdf_text(p.content)


def test_internal_exports_have_route_and_audit(client):
    from test_m4_platform import assert_plain_numbers
    from test_m5_customer_docs import pdf_text
    q = _approved(client)
    h = as_user(client, "GM Sales")
    x = client.get(f"/api/uc3/quotes/{q['id']}/internal.xlsx", headers=h)
    wb = assert_plain_numbers(x.content)
    assert {"Costing", "Totals", "Approval", "Audit", "Quantity sources"} <= set(wb.sheetnames)
    p = pdf_text(client.get(f"/api/uc3/quotes/{q['id']}/internal.pdf", headers=h).content)
    assert "GM Sales" in p and "AP-02" in p
    assert [e["action"] for e in client.get("/api/audit").json()][:2] == ["export_quotation", "export_quotation"]
