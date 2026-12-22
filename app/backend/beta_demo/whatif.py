"""What-if scenarios on top of price_quote: margin, supplier discount, brand swap and markup (FR-3-05).

Ported from uc3_data@f3415b4/whatif.py (DECISIONS.md P-06). Changes: overrides act on a copy of the item
master and on price_quote arguments instead of rules.csv; markup added (BRD demo agenda), what-if only.
"""
from __future__ import annotations

from decimal import Decimal

from .pricing import price_quote

MONEY_KEYS = ["total_cost", "price", "total_selling_value", "grand_total"]


def apply_scenario(quantities, items, supplier_discount=None, swaps=None):
    """Return (quantities, items) with the scenario applied, never mutating the inputs.

    supplier_discount: new discount for imported items that carry a supplier discount in the item master
                       (frames, at 0%, and local purchase keep theirs).
    swaps:             {from_item_code: to_item_code}, e.g. Schneider -> ESYLUX detector."""
    if supplier_discount is not None:
        d = Decimal(str(supplier_discount))
        items = {c: (dict(it, supplier_discount_pct=d)
                     if it["origin"] == "Imported" and (it["supplier_discount_pct"] or 0) > 0 else it)
                 for c, it in items.items()}
    if swaps and isinstance(quantities, dict):
        swapped = {}
        for code, qty in quantities.items():
            new = swaps.get(code, code)
            swapped[new] = swapped.get(new, 0) + qty
        quantities = swapped
    elif swaps:
        quantities = [dict(l, item_code=swaps.get(l["item_code"], l["item_code"])) for l in quantities]
    return quantities, items


def what_if(quantities, items, settings, margin=None, supplier_discount=None, swaps=None, markup=None,
            **price_kwargs):
    """Price the base case and the scenario; return both plus the difference."""
    base = price_quote(quantities, items, settings, **price_kwargs)
    q2, i2 = apply_scenario(quantities, items, supplier_discount, swaps)
    kw = dict(price_kwargs)
    if margin is not None:
        kw["margin"] = margin
    scenario = price_quote(q2, i2, settings, markup=markup, **kw)
    delta = {k: scenario["totals"][k] - base["totals"][k] for k in MONEY_KEYS}
    delta["margin_pct"] = scenario["totals"]["margin_pct"] - base["totals"]["margin_pct"]
    return {"base": base, "scenario": scenario, "delta": delta}
