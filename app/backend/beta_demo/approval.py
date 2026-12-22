"""Approval routing from approval_matrix.csv plus its machine-readable translation.

Ported from uc3_data@f3415b4/approval.py (DECISIONS.md P-07). Changes: the matrix is read from docs/beta
through the repository; approval_limits.csv and approver_roles.csv are app inputs (Intertec translation of the
matrix, INT-01/02, tested against the matrix text); the routing margin is the margin excluding T&C (F3);
customer fields are read as text. Interpretation (INT-01): value-band rules pick one approver, the highest rank
decides; AP-07 adds Finance manager; AP-08 puts Export sales manager first; every fired rule is shown.
"""
from __future__ import annotations

import operator
from decimal import Decimal

OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge, "==": operator.eq, "!=": operator.ne}
STEP_ORDER = {"first": 0, "additional": 1, "band": 2}


class ApprovalRules:
    def __init__(self, repo):
        self.repo = repo

    def load(self):
        matrix = {r["rule_id"]: dict(r, groups={}) for r in self.repo.rows("approval_matrix")}
        for lim in self.repo.rows("approval_limits"):
            matrix[lim["rule_id"]]["groups"].setdefault(lim["group"], []).append(lim)
        roles = {r["approver"]: r for r in self.repo.rows("approver_roles")}
        return list(matrix.values()), roles

    @staticmethod
    def metrics(quote, customer=None, payment_terms_days=None) -> dict:
        """Metrics the limits test, from a priced quote and its customer (text fields as in erp_customer.csv)."""
        t, lines = quote["totals"], quote["lines"]
        customer = customer or {}
        value = t["total_selling_value"]                 # before VAT (INT-06)
        credit = customer.get("credit_limit_aed")
        standard = customer.get("payment_terms_days")
        terms = payment_terms_days if payment_terms_days not in (None, "") else standard
        return {
            "total_value_aed": value,
            "margin_pct": t["margin_pct"],               # 1 - cost / (selling - T&C), costing_fields.csv (F3)
            "has_special_price": int(any(l["special_price"] is not None for l in lines)),
            "max_customer_discount_pct": max((l["customer_discount_pct"] for l in lines), default=Decimal(0)),
            "is_export": int(bool(customer.get("country")) and customer["country"] != "UAE"),
            "payment_terms_over_standard_days":
                Decimal(str(terms)) - Decimal(str(standard)) if terms not in (None, "") and standard not in (None, "") else 0,
            "over_credit_limit_aed": value - Decimal(str(credit)) if credit not in (None, "") else 0,
        }

    @staticmethod
    def _fires(rule, metrics):
        return any(all(OPS[c["op"]](Decimal(str(metrics[c["metric"]])), Decimal(c["value"])) for c in conds)
                   for conds in rule["groups"].values())

    def evaluate(self, metrics) -> dict:
        matrix, roles = self.load()
        fired = [r for r in matrix if self._fires(r, metrics)]
        steps = {}
        for r in fired:
            role = r["approver"].split(", then")[0].strip()   # AP-08: "Export sales manager, then the value-band approver"
            if role not in roles:
                raise ValueError(f"{r['rule_id']}: approver {role!r} missing from approver_roles.csv")
            steps.setdefault(role, (r["rule_id"], int(r["target_hours"])))
        band = [role for role in steps if roles[role]["step"] == "band"]
        if not band:
            raise ValueError("No value-band rule fired; the approval matrix does not cover this quotation")
        approver = max(band, key=lambda role: int(roles[role]["rank"]))
        route = sorted((role for role in steps if roles[role]["step"] != "band"),
                       key=lambda role: STEP_ORDER[roles[role]["step"]]) + [approver]
        conditions = {r["rule_id"]: r["condition"] for r in matrix}
        return {
            "approver": approver,
            "decided_by": steps[approver][0],
            "fired": [r["rule_id"] for r in fired],
            "fired_detail": [dict(rule_id=r["rule_id"], condition=r["condition"], approver=r["approver"]) for r in fired],
            "route": [dict(step=i, approver=role, rule_id=steps[role][0], condition=conditions[steps[role][0]],
                           target_hours=steps[role][1]) for i, role in enumerate(route, start=1)],
            "interpretation": "INT-01/INT-02 (Intertec interpretation, to confirm with Beta): the highest-ranked "
                              "value-band approver decides; AP-07 adds Finance manager; AP-08 puts Export sales "
                              "manager first; every step must approve; one rejection rejects.",
        }
