"""What-if scenarios on top of price_quote: margin, supplier discount and brand swap."""
from pricing import price_quote
from rules import with_rule

MONEY_KEYS = ["total_cost", "price", "total_selling_value", "grand_total"]


def apply_scenario(quantities, rules, margin=None, supplier_discount=None, swaps=None):
    """Return (quantities, rules) with the scenario applied.

    margin:            new default margin on price, e.g. Decimal("0.20")
    supplier_discount: new discount for imported items (origin rule only; item exceptions such as
                       frames and brand-specific discounts keep their own rule)
    swaps:             {from_item_code: to_item_code}, e.g. Schneider -> ESYLUX detector
    """
    if margin is not None:
        rules = with_rule(rules, "margin_pct", margin)
    if supplier_discount is not None:
        rules = with_rule(rules, "supplier_discount_pct", supplier_discount, scope="origin", match="Imported")
    if swaps and isinstance(quantities, dict):
        swapped = {}
        for code, qty in quantities.items():
            new_code = swaps.get(code, code)
            swapped[new_code] = swapped.get(new_code, 0) + qty
        quantities = swapped
    elif swaps:  # list of lines: swap the code on each line, keep every line and its options
        quantities = [dict(l, item_code=swaps.get(l["item_code"], l["item_code"])) for l in quantities]
    return quantities, rules


def what_if(quantities, items, rules, margin=None, supplier_discount=None, swaps=None, **price_kwargs):
    """Price the base case and the scenario; return both totals plus the difference."""
    base = price_quote(quantities, items, rules, **price_kwargs)
    q2, r2 = apply_scenario(quantities, rules, margin, supplier_discount, swaps)
    scenario = price_quote(q2, items, r2, **price_kwargs)
    delta = {k: scenario["totals"][k] - base["totals"][k] for k in MONEY_KEYS}
    delta["margin_pct"] = scenario["totals"]["margin_pct"] - base["totals"]["margin_pct"]
    return {"base": base, "scenario": scenario, "delta": delta}
