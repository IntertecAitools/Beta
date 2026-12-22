"""Load costing rules, the item master and quantity configs from CSV, as Decimals (never floats)."""
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
CONFIG = ROOT / "config"

# Most specific scope wins when several rules match an item.
SCOPE_PRIORITY = ["item_code", "brand", "origin", "global"]
MONEY_FIELDS = ["supplier_list_price_aed", "supplier_discount_pct", "customs_pct", "std_cost_aed", "list_price_aed"]


def _dec(text):
    """CSV text -> Decimal, or None when blank."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        raise ValueError(f"Not a number: {text!r}")


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_rules(path=DATA / "rules.csv"):
    """Rules as a list of dicts; `value` stays text and is converted on lookup."""
    return _read(path)


def rule_value(rules, parameter, item=None):
    """Value of `parameter` for `item` (or the global value when item is None), as Decimal or text."""
    candidates = [r for r in rules if r["parameter"] == parameter]
    for scope in SCOPE_PRIORITY:
        for r in candidates:
            if r["scope"] != scope:
                continue
            if scope == "global" or (item is not None and item.get(scope) == r["match"]):
                value = r["value"].strip()
                try:
                    return Decimal(value)
                except InvalidOperation:
                    return value
    raise KeyError(f"No rule for {parameter!r}" + (f" and item {item.get('item_code')}" if item else ""))


def with_rule(rules, parameter, value, scope="global", match=""):
    """Copy of `rules` with one rule's value replaced (used by what-if and UI overrides)."""
    out, found = [], False
    for r in rules:
        r = dict(r)
        if r["parameter"] == parameter and r["scope"] == scope and r["match"] == match:
            r["value"], found = str(value), True
        out.append(r)
    if not found:
        out.append({"rule_id": "OVERRIDE", "parameter": parameter, "scope": scope, "match": match,
                    "value": str(value), "source": "What-if", "note": ""})
    return out


def load_items(path=DATA / "erp_item_master.csv"):
    """Item master keyed by item_code, money fields as Decimal."""
    items = {}
    for row in _read(path):
        for field in MONEY_FIELDS:
            row[field] = _dec(row[field])
        items[row["item_code"]] = row
    return items


def load_quantities(path=CONFIG / "sample_quantities.csv"):
    """{item_code: qty} from a quantity config file (qty as Decimal)."""
    return {r["item_code"]: _dec(r["qty"]) for r in _read(path)}


def load_quantity_status(path=CONFIG / "sample_quantities.csv"):
    """{item_code: status}, e.g. 'To confirm with Beta'."""
    return {r["item_code"]: r["status"] for r in _read(path)}


# ---------- costing settings awaiting Beta (config/costing_settings.csv; data/ is never edited) ----------
COSTING_SETTINGS = CONFIG / "costing_settings.csv"


def load_costing_settings(path=COSTING_SETTINGS):
    """{setting: {"value", "status", "basis"}}. tc_is_revenue must be 'yes' or 'no'."""
    rows = {r["setting"].strip(): {k: (v or "").strip() for k, v in r.items()} for r in _read(path)}
    tc = rows.get("tc_is_revenue")
    if tc is None or tc["value"].lower() not in ("yes", "no"):
        raise ValueError("costing_settings.csv: tc_is_revenue must be 'yes' or 'no'")
    return rows


def margin_for_routing(totals, settings=None):
    """(margin, basis) used by approval routing. Today's basis (margin excluding T&C) is kept unless Beta has
    confirmed that T&C counts as revenue (tc_is_revenue = yes AND status = confirmed)."""
    settings = settings or load_costing_settings()
    tc = settings["tc_is_revenue"]
    if tc["value"].lower() == "yes" and tc["status"].lower() == "confirmed":
        return totals["margin_pct_incl_tc"], "including T&C (T&C as revenue; confirmed by Beta)"
    return totals["margin_pct"], "excluding T&C (margin on price; " + (
        "confirmed by Beta)" if tc["status"].lower() == "confirmed" else f"{tc['status']})")


# ---------- quantities inferred from a total (not given by Beta) ----------
INFERRED_LABEL = "INFERRED, TO CONFIRM"


def inferred_quantities(path=CONFIG / "sample_quantities.csv"):
    """{item_code: qty} for quantities that Beta did not give but were inferred (status mentions 'inferred')."""
    return {r["item_code"]: _dec(r["qty"]) for r in _read(path) if "inferred" in r["status"].lower()}


def is_inferred(item_code, qty, inferred=None):
    """True when this line carries exactly an inferred quantity (same item and quantity)."""
    inferred = inferred_quantities() if inferred is None else inferred
    return item_code in inferred and qty is not None and Decimal(str(qty)) == inferred[item_code]


def unit_rate(item):
    return item["supplier_list_price_aed"] if item["supplier_list_price_aed"] is not None else item["std_cost_aed"]


def alternative_splits(items=None, inferred=None):
    """Other whole-number quantity pairs giving the same total cost for the inferred items (local purchase: unit
    rate x qty). Shows that the total alone does not identify the split. [(qty_a, qty_b), ...], nearest first."""
    items = items or load_items()
    inferred = inferred_quantities() if inferred is None else inferred
    if len(inferred) != 2:
        return []
    (a, qa), (b, qb) = list(inferred.items())      # order of sample_quantities.csv
    ra, rb = unit_rate(items[a]), unit_rate(items[b])
    total = qa * ra + qb * rb
    out = []
    for x in range(0, int(total / ra) + 1):
        rest = total - x * ra
        if rest >= 0 and rest % rb == 0 and (x, rest / rb) != (qa, qb):
            out.append((x, int(rest / rb)))
    return sorted(out, key=lambda p: (abs(p[0] - qa) + abs(p[1] - qb), p[0]))


def sensitivity_note(items=None, inferred=None):
    """Plain statement that the inferred split is not unique; '' when nothing is inferred."""
    items = items or load_items()
    inferred = inferred_quantities() if inferred is None else inferred
    if len(inferred) != 2:
        return ""
    (a, qa), (b, qb) = list(inferred.items())      # order of sample_quantities.csv
    ra, rb = unit_rate(items[a]), unit_rate(items[b])
    total = qa * ra + qb * rb
    alts = alternative_splits(items, inferred)
    text = (f"{a} ({qa}) and {b} ({qb}) are inferred from Beta's local-purchase total {total:,.2f}: "
            f"{qa} x {ra:,.0f} + {qb} x {rb:,.0f} = {total:,.0f}.")
    if alts:
        x, y = alts[0]
        text += (f" {x} x {ra:,.0f} + {y} x {rb:,.0f} also equals {total:,.0f}, so the total does not identify the "
                 f"split ({len(alts) + 1} whole-number splits give the same total). Totals are unchanged; the "
                 "quantities must be confirmed by Beta.")
    return text
