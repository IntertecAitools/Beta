"""Approval routing from data/approval_matrix.csv (+ machine-readable limits). Plain Python."""
import csv
import operator
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).parent / "data"
OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
       "==": operator.eq, "!=": operator.ne}
STEP_ORDER = {"first": 0, "additional": 1, "band": 2}


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(data_dir=DATA):
    """Matrix rows (with their limit groups attached) and approver roles."""
    data_dir = Path(data_dir)
    matrix = {r["rule_id"]: dict(r, groups={}) for r in _read(data_dir / "approval_matrix.csv")}
    for lim in _read(data_dir / "approval_limits.csv"):
        matrix[lim["rule_id"]]["groups"].setdefault(lim["group"], []).append(lim)
    roles = {r["approver"]: r for r in _read(data_dir / "approver_roles.csv")}
    return list(matrix.values()), roles


def metrics_from_quote(quote, customer=None, payment_terms_days=None):
    """Turn a priced quote (pricing.price_quote) and its customer into the metrics the limits test."""
    t, lines = quote["totals"], quote["lines"]
    customer = customer or {}
    value = t["total_selling_value"]
    credit = customer.get("credit_limit_aed")
    standard_terms = customer.get("payment_terms_days")
    terms = payment_terms_days if payment_terms_days is not None else standard_terms
    from rules import margin_for_routing
    routing_margin, _ = margin_for_routing(t) if "margin_pct_incl_tc" in t else (t["margin_pct"], "")
    return {
        "total_value_aed": value,
        "margin_pct": routing_margin,          # today's basis (excluding T&C) until Beta confirms tc_is_revenue
        "has_special_price": int(any(l["special_price"] is not None for l in lines)),
        "max_customer_discount_pct": max((l["customer_discount_pct"] for l in lines), default=Decimal(0)),
        "is_export": int(bool(customer.get("country")) and customer["country"] != "UAE"),
        "payment_terms_over_standard_days":
            Decimal(terms) - Decimal(standard_terms) if terms is not None and standard_terms is not None else 0,
        "over_credit_limit_aed": value - Decimal(str(credit)) if credit not in (None, "") else 0,
    }


def _fires(rule, metrics):
    """A rule fires when every condition in at least one of its groups holds."""
    return any(all(OPS[c["op"]](Decimal(str(metrics[c["metric"]])), Decimal(c["value"])) for c in conds)
               for conds in rule["groups"].values())


def evaluate(metrics, data_dir=DATA):
    """Return the fired rules, the deciding (band) approver and the full route in order."""
    matrix, roles = load(data_dir)
    fired = [r for r in matrix if _fires(r, metrics)]

    steps = {}  # role -> (rule_id, target_hours)
    for r in fired:
        role = r["approver"].split(", then")[0].strip()  # AP-08: "Export sales manager, then the band approver"
        if role not in roles:
            raise ValueError(f"{r['rule_id']}: approver {role!r} missing from approver_roles.csv")
        steps.setdefault(role, (r["rule_id"], int(r["target_hours"])))

    band = [role for role in steps if roles[role]["step"] == "band"]
    approver = max(band, key=lambda role: int(roles[role]["rank"]))
    route = sorted((role for role in steps if roles[role]["step"] != "band"),
                   key=lambda role: STEP_ORDER[roles[role]["step"]]) + [approver]
    return {
        "approver": approver,
        "decided_by": steps[approver][0],
        "fired": [r["rule_id"] for r in fired],
        "route": [{"approver": role, "rule_id": steps[role][0], "target_hours": steps[role][1]} for role in route],
        "status": "Pending approval",
    }
