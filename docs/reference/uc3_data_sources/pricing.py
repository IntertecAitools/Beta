"""Pure costing arithmetic. Decimal throughout; values are rounded once, at the end, to 2 dp."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from rules import rule_value

CENT = Decimal("0.01")
ONE = Decimal("1")
ZERO = Decimal("0")


class PricingInputError(ValueError):
    """Invalid pricing input. `errors` lists every problem found, one message per problem."""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("Invalid pricing input:\n- " + "\n- ".join(self.errors))


def money(x):
    return Decimal(x).quantize(CENT, rounding=ROUND_HALF_UP)


def _d(x):
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _number(value, what, errors, required=True):
    """Value -> finite Decimal, or None (and an error message) when it is not a usable number."""
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            errors.append(f"{what} is missing")
        return None
    if isinstance(value, bool):
        errors.append(f"{what} must be a number, got {value!r}")
        return None
    try:
        number = _d(value)
    except (InvalidOperation, ValueError, TypeError):
        errors.append(f"{what} must be a number, got {value!r}")
        return None
    if not number.is_finite():
        errors.append(f"{what} must be a finite number, got {value!r}")
        return None
    return number


def _check_fraction(value, what, errors, upper_inclusive=True):
    """Percentages are fractions: 0 <= value <= 1 (or < 1 when upper_inclusive is False)."""
    if value is None:
        return
    if not isinstance(value, Decimal):  # e.g. text in rules.csv
        errors.append(f"{what} must be a number, got {value!r}")
    elif value < 0:
        errors.append(f"{what} {value} is negative")
    elif value > ONE or (value == ONE and not upper_inclusive):
        bound = "100%" if upper_inclusive else "below 100%"
        errors.append(f"{what} {value} must be {'at most ' if upper_inclusive else ''}{bound} (as a fraction)")


def _normalise(quantities, line_options):
    """Accept {item_code: qty} (+ line_options by code) or a list of line dicts; return a list of lines.

    A list keeps every line separate, so two lines for the same item with different discounts
    or special prices are priced separately instead of being merged."""
    if isinstance(quantities, dict):
        line_options = line_options or {}
        return [{"item_code": code, "qty": qty, **line_options.get(code, {})} for code, qty in quantities.items()]
    if line_options:
        raise PricingInputError(["line_options can only be used with {item_code: qty} input; "
                                 "put the options on each line instead"])
    return [dict(line) for line in quantities]


def _validate_line(n, raw, items, rules, errors):
    """Check one input line. Returns the validated values, or None when the line cannot be priced."""
    code = raw.get("item_code")
    code = code.strip() if isinstance(code, str) else code
    label = f"Line {n} ({code})" if code else f"Line {n}"
    before = len(errors)
    if not code:
        errors.append(f"{label}: item code is missing")
        return None
    if code not in items:
        errors.append(f"{label}: unknown item code (not in the item master)")
        return None
    item = items[code]

    qty = _number(raw.get("qty"), f"{label}: quantity", errors)
    if qty is not None and qty < 0:
        errors.append(f"{label}: quantity {qty} is negative")

    unit_rate = item["supplier_list_price_aed"]
    if unit_rate is None:  # Beta-manufactured items have no supplier price: cost from std cost
        unit_rate = item["std_cost_aed"]
    if unit_rate is None:
        errors.append(f"{label}: no unit rate in the item master (supplier list price and std cost are blank)")
    elif unit_rate < 0:
        errors.append(f"{label}: unit rate {unit_rate} in the item master is negative")

    discount = rule_value(rules, "supplier_discount_pct", item)
    customs = rule_value(rules, "customs_pct", item)
    _check_fraction(discount, f"{label}: supplier discount", errors)
    _check_fraction(customs, f"{label}: customs", errors)

    margin = _number(raw.get("margin_pct", rule_value(rules, "margin_pct")), f"{label}: margin", errors)
    _check_fraction(margin, f"{label}: margin", errors, upper_inclusive=False)

    customer_discount = _number(raw.get("customer_discount_pct") or 0, f"{label}: customer discount", errors)
    _check_fraction(customer_discount, f"{label}: customer discount", errors)

    special_price = _number(raw.get("special_price"), f"{label}: special price", errors, required=False)
    if special_price is not None and special_price <= 0:
        errors.append(f"{label}: special price {special_price} must be greater than zero")

    if len(errors) > before:
        return None
    return {"code": code, "item": item, "qty": qty, "unit_rate": unit_rate, "discount": discount,
            "customs": customs, "margin": margin, "customer_discount": customer_discount,
            "special_price": special_price}


def _price_line(n, v, round_unit_prices):
    qty, item = v["qty"], v["item"]
    net_rate = v["unit_rate"] * (ONE - v["discount"])
    landed = net_rate * (ONE + v["customs"])
    line_cost = qty * landed
    unit_price = v["special_price"] if v["special_price"] is not None else landed / (ONE - v["margin"])
    if round_unit_prices:  # opt-in alternative policy, see README "Rounding"
        unit_price = money(unit_price)
    line_value = qty * unit_price * (ONE - v["customer_discount"])
    below_cost = line_value < line_cost
    return {
        "line_no": n, "item_code": v["code"], "description": item["description"], "brand": item["brand"],
        "origin": item["origin"], "qty": qty, "unit_rate": v["unit_rate"], "supplier_discount_pct": v["discount"],
        "net_rate": net_rate, "customs_pct": v["customs"], "landed_unit_cost": landed,
        "line_net_cost": qty * net_rate, "line_cost": line_cost, "margin_pct": v["margin"],
        "special_price": v["special_price"], "customer_discount_pct": v["customer_discount"],
        "unit_price": unit_price, "line_value": line_value,
        "line_margin_pct": ONE - line_cost / line_value if line_value else None,
        "below_cost": below_cost,
    }


def price_quote(quantities, items, rules, line_options=None, tc_allowance=None, vat_enabled=None,
                round_unit_prices=False):
    """Price a quote.

    quantities:   {item_code: qty}, or a list of lines
                  [{"item_code", "qty", "customer_discount_pct"?, "special_price"?, "margin_pct"?}, ...]
    items:        item master from rules.load_items()
    rules:        rules from rules.load_rules()
    line_options: with dict input only: {item_code: {"customer_discount_pct", "special_price", "margin_pct"}}
    round_unit_prices: False (default, Beta costing-sheet method) prices at full precision and rounds
                  the totals once; True rounds each unit price to 2 dp before multiplying by quantity.
    Raises PricingInputError listing every invalid input. Lines with quantity 0 are not priced and are
    listed in "zero_qty_lines".
    Returns {"lines": [...full precision...], "totals": {...rounded to 2 dp...},
             "below_cost_lines": [line_no, ...], "warnings": [...], "zero_qty_lines": [line_no, ...]}.
    """
    raw_lines = _normalise(quantities, line_options)
    errors = []
    validated = [(n, _validate_line(n, raw, items, rules, errors)) for n, raw in enumerate(raw_lines, start=1)]

    tc = _number(tc_allowance if tc_allowance is not None else rule_value(rules, "tc_allowance_aed"),
                 "T&C allowance", errors)
    if tc is not None and tc < 0:
        errors.append(f"T&C allowance {tc} is negative")
    vat_on = bool(rule_value(rules, "vat_enabled")) if vat_enabled is None else vat_enabled
    vat_pct = rule_value(rules, "vat_pct")
    if vat_on:
        _check_fraction(vat_pct, "VAT", errors)
    if errors:
        raise PricingInputError(errors)

    zero_qty = [n for n, v in validated if v["qty"] == 0]
    lines = [_price_line(n, v, round_unit_prices) for n, v in validated if v["qty"] != 0]

    imported = [l for l in lines if l["origin"] == "Imported"]
    total_cost = sum((l["line_cost"] for l in lines), ZERO)
    price = sum((l["line_value"] for l in lines), ZERO)
    selling = price + tc  # T&C is added after the margin step and is not marked up
    vat = selling * vat_pct if vat_on else ZERO
    margin = ONE - total_cost / (selling - tc) if selling - tc else ZERO          # on price (excluding T&C)
    margin_incl_tc = ONE - total_cost / selling if selling else ZERO             # T&C counted as revenue

    totals = {
        "imported_after_discount": money(sum((l["line_net_cost"] for l in imported), ZERO)),
        "imported_with_customs": money(sum((l["line_cost"] for l in imported), ZERO)),
        "local_cost": money(sum((l["line_cost"] for l in lines if l["origin"] != "Imported"), ZERO)),
        "total_cost": money(total_cost),
        "price": money(price),
        "tc_allowance": money(tc),
        "total_selling_value": money(selling),
        "vat": money(vat),
        "grand_total": money(selling + vat),
        "margin_pct": margin.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        "margin_pct_incl_tc": margin_incl_tc.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        "currency": rule_value(rules, "currency"),
    }

    # Flag (never hide) lines sold below cost. Approval is still decided by the approval matrix:
    # special prices fire AP-06 and a low overall margin fires AP-04/AP-05; no new threshold here.
    below = [l for l in lines if l["below_cost"]]
    warnings = [f"Line {l['line_no']} ({l['item_code']}) is priced below cost: line value "
                f"{money(l['line_value'])} vs line cost {money(l['line_cost'])}" for l in below]
    if lines and margin < 0:
        warnings.append(f"Overall margin is negative ({totals['margin_pct']})")
    return {"lines": lines, "totals": totals, "below_cost_lines": [l["line_no"] for l in below],
            "warnings": warnings, "zero_qty_lines": zero_qty}


def rounded_lines(lines, field):
    """Round one money field per line so the rounded lines add up to the rounded total
    (largest-remainder). Used when lines are stored or exported."""
    exact = [l[field] for l in lines]
    target = money(sum(exact, ZERO))
    rounded = [x.quantize(CENT, rounding="ROUND_DOWN") for x in exact]
    leftover = int((target - sum(rounded, ZERO)) / CENT)
    order = sorted(range(len(exact)), key=lambda i: exact[i] - rounded[i], reverse=True)
    for i in order[:leftover]:
        rounded[i] += CENT
    return rounded


def rounding_differences(quote):
    """Per line: displayed unit price x qty x (1 - customer discount), rounded, minus the stored line value.
    Non-zero entries are where a reader multiplying the printed figures gets a different line total."""
    stored = rounded_lines(quote["lines"], "line_value")
    diffs = []
    for l, value in zip(quote["lines"], stored):
        recomputed = money(l["qty"] * money(l["unit_price"]) * (ONE - l["customer_discount_pct"]))
        if recomputed != value:
            diffs.append({"line_no": l["line_no"], "item_code": l["item_code"], "printed_product": recomputed,
                          "line_value": value, "difference": recomputed - value})
    return diffs
