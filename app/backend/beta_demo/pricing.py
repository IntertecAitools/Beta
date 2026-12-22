"""UC3 costing arithmetic. Decimal throughout; totals are rounded once, at the end, to 2 dp.

Ported from uc3_data@f3415b4/pricing.py (the product owner's earlier POC), DECISIONS.md P-04. Changes:
- supplier discount and customs come from each item in erp_item_master.csv (decision F2), not from rules.csv;
- margin, T&C allowance, VAT and currency come from demo_inputs/costing_settings.csv, which cites costing_fields.csv;
- a special price needs a reason (costing_fields.csv, decision F5);
- markup is a what-if alternative only (BRD demo agenda: "markup, margin and special-pricing what-if");
- customer_lines(): printed unit prices to 2 dp with a visible rounding adjustment (decision V5, INT-14).
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")
ONE = Decimal("1")
ZERO = Decimal("0")
MONEY_FIELDS = ["supplier_list_price_aed", "supplier_discount_pct", "customs_pct", "std_cost_aed", "list_price_aed"]


class PricingInputError(ValueError):
    """Invalid pricing input. `errors` lists every problem found, one message per problem."""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("Invalid pricing input:\n- " + "\n- ".join(self.errors))


def money(x):
    return Decimal(x).quantize(CENT, rounding=ROUND_HALF_UP)


def _dec(text):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        raise ValueError(f"Not a number: {text!r}")


def load_items(repo) -> dict:
    """Item master keyed by item_code, read as text so 500.0 and 0.05 stay exact Decimals."""
    items = {}
    for row in repo.rows("item_master"):
        for f in MONEY_FIELDS:
            row[f] = _dec(row[f])
        items[row["item_code"]] = row
    return items


def load_settings(repo) -> dict:
    """{setting: value} from costing_settings.csv: Decimals for numbers, bool for vat_enabled, text otherwise."""
    out = {}
    for r in repo.rows("costing_settings"):
        v = r["value"].strip()
        if r["setting"] == "vat_enabled":
            out["vat_enabled"] = v.lower() in ("yes", "true", "1")
        else:
            try:
                out[r["setting"]] = Decimal(v)
            except InvalidOperation:
                out[r["setting"]] = v
    return out


def _d(x):
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _number(value, what, errors, required=True):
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
    if value is None:
        return
    if value < 0:
        errors.append(f"{what} {value} is negative")
    elif value > ONE or (value == ONE and not upper_inclusive):
        bound = "100%" if upper_inclusive else "below 100%"
        errors.append(f"{what} {value} must be {'at most ' if upper_inclusive else ''}{bound} (as a fraction)")


def _normalise(quantities):
    if isinstance(quantities, dict):
        return [{"item_code": code, "qty": qty} for code, qty in quantities.items()]
    return [dict(line) for line in quantities]


def _validate_line(n, raw, items, margin, errors):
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
    from_std_cost = unit_rate is None
    if from_std_cost:  # Beta-manufactured items have no supplier price: cost is the standard cost
        unit_rate = item["std_cost_aed"]
    if unit_rate is None:
        errors.append(f"{label}: no unit rate in the item master (supplier list price and std cost are blank)")
    elif unit_rate < 0:
        errors.append(f"{label}: unit rate {unit_rate} in the item master is negative")

    discount, customs = item["supplier_discount_pct"], item["customs_pct"]
    if from_std_cost:   # standard cost is already a landed cost
        discount = ZERO if discount is None else discount
        customs = ZERO if customs is None else customs
    if discount is None:
        errors.append(f"{label}: no supplier discount in the item master")
    if customs is None:
        errors.append(f"{label}: no customs % in the item master")
    _check_fraction(discount, f"{label}: supplier discount", errors)
    _check_fraction(customs, f"{label}: customs", errors)

    line_margin = _number(raw.get("margin_pct", margin), f"{label}: margin", errors)
    _check_fraction(line_margin, f"{label}: margin", errors, upper_inclusive=False)

    customer_discount = _number(raw.get("customer_discount_pct") or 0, f"{label}: customer discount", errors)
    _check_fraction(customer_discount, f"{label}: customer discount", errors)

    special_price = _number(raw.get("special_price"), f"{label}: special price", errors, required=False)
    reason = (raw.get("special_price_reason") or "").strip()
    if special_price is not None and special_price <= 0:
        errors.append(f"{label}: special price {special_price} must be greater than zero")
    if raw.get("special_price") not in (None, "") and not reason:
        errors.append(f"{label}: special price reason is required when a special price is set")

    if len(errors) > before:
        return None
    return {"code": code, "item": item, "qty": qty, "unit_rate": unit_rate, "discount": discount,
            "customs": customs, "margin": line_margin, "customer_discount": customer_discount,
            "special_price": special_price, "special_price_reason": reason or None}


def _price_line(n, v, round_unit_prices, markup):
    qty, item = v["qty"], v["item"]
    net_rate = v["unit_rate"] * (ONE - v["discount"])
    landed = net_rate * (ONE + v["customs"])
    line_cost = qty * landed
    if v["special_price"] is not None:
        unit_price = v["special_price"]
    elif markup is not None:                     # what-if only: price = cost x (1 + markup)
        unit_price = landed * (ONE + markup)
    else:                                        # Beta's method: price = cost / (1 - margin)
        unit_price = landed / (ONE - v["margin"])
    if round_unit_prices:
        unit_price = money(unit_price)
    line_value = qty * unit_price * (ONE - v["customer_discount"])
    return {
        "line_no": n, "item_code": v["code"], "description": item["description"], "brand": item["brand"],
        "origin": item["origin"], "price_source": item.get("price_source"), "qty": qty, "unit_rate": v["unit_rate"],
        "supplier_discount_pct": v["discount"], "net_rate": net_rate, "customs_pct": v["customs"],
        "landed_unit_cost": landed, "line_net_cost": qty * net_rate, "line_cost": line_cost,
        "margin_pct": v["margin"], "special_price": v["special_price"],
        "special_price_reason": v["special_price_reason"], "customer_discount_pct": v["customer_discount"],
        "unit_price": unit_price, "line_value": line_value,
        "line_margin_pct": ONE - line_cost / line_value if line_value else None,
        "below_cost": line_value < line_cost,
    }


def applied_markup(basis, markup):
    """Margin and markup are kept as separate values; the basis says which one prices the quote.
    No basis (older quotes): markup applies when it is set."""
    if basis == "margin":
        return None
    if basis == "markup":
        return markup
    return markup or None


def price_quote(quantities, items, settings, margin=None, tc_allowance=None, vat_enabled=None,
                round_unit_prices=False, markup=None):
    """Price a quote.

    quantities: {item_code: qty} or a list of lines [{"item_code", "qty", "customer_discount_pct"?,
                "special_price"?, "special_price_reason"?, "margin_pct"?}, ...] (duplicates stay separate).
    margin, tc_allowance, vat_enabled: override the settings (what-if, margin slider).
    round_unit_prices: False (Beta's costing-sheet method) prices at full precision and rounds the totals once.
    markup: what-if only; price = cost x (1 + markup) on lines without a special price.
    Raises PricingInputError listing every invalid input. Lines with quantity 0 are listed in zero_qty_lines.
    """
    raw_lines = _normalise(quantities)
    errors = []
    m = _number(margin if margin is not None else settings["margin_pct"], "Quote margin", errors)
    if m is not None:
        _check_fraction(m, "Quote margin", errors, upper_inclusive=False)
    mk = None
    if markup is not None:
        mk = _number(markup, "Markup", errors)
        if mk is not None and mk < 0:
            errors.append(f"Markup {mk} is negative")
    if errors:   # a bad global margin would repeat on every line: report it once
        raise PricingInputError(errors)
    validated = [(n, _validate_line(n, raw, items, m, errors)) for n, raw in enumerate(raw_lines, start=1)]

    tc = _number(tc_allowance if tc_allowance is not None else settings["tc_allowance_aed"], "T&C allowance", errors)
    if tc is not None and tc < 0:
        errors.append(f"T&C allowance {tc} is negative")
    vat_on = settings["vat_enabled"] if vat_enabled is None else bool(vat_enabled)
    vat_pct = settings["vat_pct"]
    if errors:
        raise PricingInputError(errors)

    zero_qty = [n for n, v in validated if v["qty"] == 0]
    lines = [_price_line(n, v, round_unit_prices, mk) for n, v in validated if v["qty"] != 0]

    imported = [l for l in lines if l["origin"] == "Imported"]
    total_cost = sum((l["line_cost"] for l in lines), ZERO)
    price = sum((l["line_value"] for l in lines), ZERO)
    selling = price + tc               # T&C is added after the margin step and is not marked up
    vat = selling * vat_pct if vat_on else ZERO
    margin_ex_tc = ONE - total_cost / (selling - tc) if selling - tc else ZERO   # costing_fields.csv (F3)

    totals = {
        "imported_after_discount": money(sum((l["line_net_cost"] for l in imported), ZERO)),
        "imported_with_customs": money(sum((l["line_cost"] for l in imported), ZERO)),
        "local_cost": money(sum((l["line_cost"] for l in lines if l["origin"] != "Imported"), ZERO)),
        "total_cost": money(total_cost),
        "price": money(price),
        "tc_allowance": money(tc),
        "total_selling_value": money(selling),
        "vat": money(vat),
        "vat_enabled": vat_on,
        "grand_total": money(selling + vat),
        "margin_pct": margin_ex_tc.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        "currency": settings["currency"],
    }
    below = [l for l in lines if l["below_cost"]]
    warnings = [f"Line {l['line_no']} ({l['item_code']}) is priced below cost: line value "
                f"{money(l['line_value'])} vs line cost {money(l['line_cost'])}" for l in below]
    if lines and margin_ex_tc < 0:
        warnings.append(f"Overall margin is negative ({totals['margin_pct']})")
    return {"lines": lines, "totals": totals, "below_cost_lines": [l["line_no"] for l in below],
            "warnings": warnings, "zero_qty_lines": zero_qty,
            "basis": dict(margin=m, markup=mk, round_unit_prices=round_unit_prices)}


def rounded_lines(lines, field):
    """Round one money field per line so the rounded lines add up to the rounded total (largest remainder).
    Ported unchanged. Used for stored and internal lines."""
    exact = [l[field] for l in lines]
    target = money(sum(exact, ZERO))
    rounded = [x.quantize(CENT, rounding="ROUND_DOWN") for x in exact]
    leftover = int((target - sum(rounded, ZERO)) / CENT)
    order = sorted(range(len(exact)), key=lambda i: exact[i] - rounded[i], reverse=True)
    for i in order[:leftover]:
        rounded[i] += CENT
    return rounded


def customer_lines(quote) -> dict:
    """Customer document lines (decision V5, INT-14): unit price after customer discount, printed to 2 dp;
    amount = quantity x printed unit price, exactly; a visible rounding adjustment brings the printed total to
    the full-precision total selling value. The adjustment is presentation only: not cost, not margin."""
    lines = []
    for l in quote["lines"]:
        unit = money(l["unit_price"] * (ONE - l["customer_discount_pct"]))
        lines.append(dict(line_no=l["line_no"], item_code=l["item_code"], description=l["description"],
                          brand=l["brand"], qty=l["qty"], unit_price=unit, amount=l["qty"] * unit))
    t = quote["totals"]
    printed = sum((x["amount"] for x in lines), ZERO) + t["tc_allowance"]
    return dict(lines=lines, tc_allowance=t["tc_allowance"], rounding_adjustment=t["total_selling_value"] - printed,
                rounding_label="Rounding adjustment", total=t["total_selling_value"], vat=t["vat"],
                vat_enabled=t["vat_enabled"], grand_total=t["grand_total"], currency=t["currency"])
