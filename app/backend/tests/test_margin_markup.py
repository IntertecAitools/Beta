"""Pricing basis: a quote is priced either by margin on price (cost / (1 - margin)) or by markup on cost
(cost x (1 + markup)). The choice is saved with the quote; a pending quote can be re-priced (it returns to Draft)."""
from decimal import Decimal

from conftest import as_user

LINE = {"item_code": "LC-PB4G", "qty": 10}


def _price(client, **kw):
    r = client.post("/api/uc3/price", headers=as_user(client, "Estimator"), json={"lines": [LINE], **kw})
    assert r.status_code == 200, r.text
    return r.json()["totals"]


def test_markup_prices_on_cost(client):
    t = _price(client, markup_pct="0.25", tc_allowance="0")
    assert abs(Decimal(t["price"]) - Decimal(t["total_cost"]) * Decimal("1.25")) <= Decimal("0.02")


def test_margin_and_markup_give_the_same_price_when_equivalent(client):
    # 20% margin on price = 25% markup on cost
    a = _price(client, margin_pct="0.20", tc_allowance="0")
    b = _price(client, markup_pct="0.25", tc_allowance="0")
    assert a["price"] == b["price"]


def test_markup_choice_is_saved_with_the_quote(client):
    h = as_user(client, "Estimator")
    q = client.post("/api/uc3/quotes", headers=h, json={"lines": [LINE], "markup_pct": "0.30"}).json()
    got = client.get(f"/api/uc3/quotes/{q['id']}").json()
    assert got["inputs"]["markup_pct"] == "0.30"
    t = got["view"]["totals"]
    assert abs(Decimal(t["price"]) - Decimal(t["total_cost"]) * Decimal("1.30")) <= Decimal("0.02")


def test_pending_quote_can_be_repriced_and_returns_to_draft(client):
    h = as_user(client, "Sales manager")
    q = client.post("/api/uc3/quotes", headers=h, json={"lines": [LINE]}).json()
    assert client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=h).json()["status"] == "Pending approval"
    r = client.put(f"/api/uc3/quotes/{q['id']}", headers=h, json={"lines": [LINE], "margin_pct": "0.22"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "Draft" and r.json()["inputs"]["margin_pct"] == "0.22"


def test_both_values_are_kept_and_the_basis_picks_one(client):
    h = as_user(client, "Estimator")
    body = {"lines": [LINE], "margin_pct": "0.20", "markup_pct": "0.40", "tc_allowance": "0"}
    by_margin = client.post("/api/uc3/quotes", headers=h, json={**body, "pricing_basis": "margin"}).json()
    by_markup = client.post("/api/uc3/quotes", headers=h, json={**body, "pricing_basis": "markup"}).json()
    a = client.get(f"/api/uc3/quotes/{by_margin['id']}").json()
    b = client.get(f"/api/uc3/quotes/{by_markup['id']}").json()
    for q in (a, b):
        assert q["inputs"]["margin_pct"] == "0.20" and q["inputs"]["markup_pct"] == "0.40"
    assert a["inputs"]["pricing_basis"] == "margin" and b["inputs"]["pricing_basis"] == "markup"
    ta, tb = a["view"]["totals"], b["view"]["totals"]
    assert abs(Decimal(ta["price"]) - Decimal(ta["total_cost"]) / Decimal("0.80")) <= Decimal("0.02")
    assert abs(Decimal(tb["price"]) - Decimal(tb["total_cost"]) * Decimal("1.40")) <= Decimal("0.02")


def test_price_endpoint_follows_the_basis(client):
    t = _price(client, margin_pct="0.20", markup_pct="0.40", pricing_basis="margin", tc_allowance="0")
    assert abs(Decimal(t["price"]) - Decimal(t["total_cost"]) / Decimal("0.80")) <= Decimal("0.02")
