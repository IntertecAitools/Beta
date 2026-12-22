"""UC3 quotation workflow (FR-3-06, simulated): draft, submit, approve or reject step by step, revise,
customer and internal exports. Every event records version, time, user, role, status change and comment.

Roles: quotations are prepared by the Estimator or the Sales manager; a special price or a customer discount
can only be set by the Sales manager (costing_fields.csv, "editable_by"). Approval actions check the role of the
selected demo user (X-Demo-User), never a typed name.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from . import pricing
from .approval import ApprovalRules
from .quote_docs import customer_pdf, customer_xlsx, internal_pdf, internal_xlsx
from .uc3 import Uc3Service, jsonable
from .users import acts_as

PREPARERS = ("Estimator", "Sales manager")
PRICING_ROLE = "Sales manager"
SCHEMA = """
CREATE TABLE IF NOT EXISTS quotation (
    id TEXT PRIMARY KEY, quote_no TEXT NOT NULL, version INTEGER NOT NULL, parent_id TEXT, status TEXT NOT NULL,
    created_at TEXT NOT NULL, created_by TEXT NOT NULL, customer_id TEXT, payment_terms_days TEXT, label TEXT,
    inputs TEXT NOT NULL, submitted_total TEXT, submitted_by TEXT, submitted_at TEXT, route TEXT,
    approved_by TEXT, approved_at TEXT
);
CREATE TABLE IF NOT EXISTS quotation_event (
    id INTEGER PRIMARY KEY AUTOINCREMENT, quote_id TEXT NOT NULL, version INTEGER NOT NULL, ts TEXT NOT NULL,
    user_id TEXT, role TEXT, action TEXT NOT NULL, from_status TEXT, to_status TEXT, comment TEXT
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class QuoteIn(BaseModel):
    lines: list[dict]
    margin_pct: str | float | None = None
    markup_pct: str | float | None = None      # price = cost x (1 + markup), when pricing_basis is "markup"
    pricing_basis: str | None = None           # "margin" or "markup"; both values are kept
    tc_allowance: str | float | None = None
    vat_enabled: bool | None = None
    customer_id: str | None = None
    payment_terms_days: str | int | None = None
    quantity_sources: list[dict] | None = None


class DecisionIn(BaseModel):
    decision: str
    comment: str | None = None


class QuoteService:
    def __init__(self, db, uc3: Uc3Service):
        self.db, self.uc3 = db, uc3
        self.rules = ApprovalRules(uc3.repo)
        self.on_approved = None          # set by the app: posts the approved quotation to the ERP (step 7)
        self.notifier = None             # set by the app: tells the next approver, and the submitter of a decision
        with db._lock:
            db.conn.executescript(SCHEMA)
            db.conn.commit()

    def _tell(self, q: dict, frm: dict, kind: str, title: str, body: str = "", to_role: str | None = None,
              to_user: str | None = None):
        if self.notifier is not None:
            self.notifier.send(frm, kind, q["id"], title, body, "uc3-approval", to_role=to_role, to_user=to_user)

    # ------------------------------------------------------------------ helpers
    def customer(self, cid: str | None) -> dict:
        rows = {r["customer_id"]: r for r in self.uc3.repo.rows("customer")}
        if cid not in rows:
            raise HTTPException(422, f"Unknown customer {cid!r}")
        return rows[cid]

    def _price(self, inputs: dict) -> dict:
        try:
            return self.uc3.price(inputs["lines"], inputs.get("margin_pct"), inputs.get("tc_allowance"),
                                  inputs.get("vat_enabled"), markup=pricing.applied_markup(inputs.get("pricing_basis"), inputs.get("markup_pct")))
        except pricing.PricingInputError as e:
            raise HTTPException(422, dict(message="Invalid pricing input", errors=e.errors))

    def _row(self, qid: str) -> dict:
        rows = self.db.query("SELECT * FROM quotation WHERE id = ?", (qid,))
        if not rows:
            raise HTTPException(404, f"Unknown quotation {qid}")
        return rows[0]

    def _event(self, q: dict, user: dict, action: str, frm, to, comment=None):
        self.db.execute("INSERT INTO quotation_event (quote_id, version, ts, user_id, role, action, from_status, "
                        "to_status, comment) VALUES (?,?,?,?,?,?,?,?,?)",
                        (q["id"], q["version"], _now(), user["id"], user["role"], action, frm, to, comment))
        self.db.audit(user, f"{action}_quotation", "quotation", q["id"],
                      dict(quote_no=q["quote_no"], version=q["version"], from_status=frm, to_status=to, comment=comment))

    def _check_pricing_rights(self, user: dict, lines: list[dict]):
        if not acts_as(user, *PREPARERS):
            raise HTTPException(403, f"Quotations are prepared by {' or '.join(PREPARERS)}; you are {user['role']}.")
        special = any(l.get("special_price") not in (None, "") or
                      Decimal(str(l.get("customer_discount_pct") or 0)) != 0 for l in lines)
        if special and not acts_as(user, PRICING_ROLE):
            raise HTTPException(403, "A special price or customer discount is set by the Sales manager "
                                     "(costing_fields.csv, editable_by).")

    def get(self, qid: str) -> dict:
        q = self._row(qid)
        inputs = json.loads(q["inputs"])
        q["inputs"] = inputs
        q["route"] = json.loads(q["route"]) if q["route"] else None
        q["customer"] = self.customer(q["customer_id"])
        q["view"] = self.uc3.view(self._price(inputs))
        q["events"] = self.db.query("SELECT * FROM quotation_event WHERE quote_id = ? ORDER BY id", (qid,))
        if q["status"] == "Draft":
            priced = self._price(inputs)
            q["route_preview"] = jsonable(self.rules.evaluate(self.rules.metrics(priced, q["customer"],
                                                                                q["payment_terms_days"])))
        return q

    def list(self) -> list[dict]:
        rows = self.db.query("SELECT id, quote_no, version, status, created_at, created_by, customer_id, label, "
                             "submitted_total, approved_by, approved_at FROM quotation ORDER BY created_at DESC, rowid DESC")
        return rows

    # ------------------------------------------------------------------ actions
    def create(self, user: dict, body: QuoteIn, label: str | None = None, quote_no: str | None = None,
               version: int = 1, parent_id: str | None = None) -> dict:
        self._check_pricing_rights(user, body.lines)
        inputs = dict(lines=body.lines, margin_pct=body.margin_pct, markup_pct=body.markup_pct,
                      pricing_basis=body.pricing_basis, tc_allowance=body.tc_allowance, vat_enabled=body.vat_enabled,
                      quantity_sources=body.quantity_sources)
        self._price(inputs)                              # refuse invalid input before saving
        cid = body.customer_id or "C0001"                # D-15: SP-01 has no customer; domestic UAE default
        self.customer(cid)
        if quote_no is None:
            n = self.db.query("SELECT COUNT(DISTINCT quote_no) AS n FROM quotation")[0]["n"] + 1
            quote_no = f"Q-BI-{n:04d}"
        qid = uuid.uuid4().hex[:10]
        self.db.execute("INSERT INTO quotation (id, quote_no, version, parent_id, status, created_at, created_by, "
                        "customer_id, payment_terms_days, label, inputs) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (qid, quote_no, version, parent_id, "Draft", _now(), user["id"], cid,
                         None if body.payment_terms_days in (None, "") else str(body.payment_terms_days),
                         label, json.dumps(jsonable(inputs))))
        q = self._row(qid)
        self._event(q, user, "create", None, "Draft", label)
        return self.get(qid)

    def update(self, user: dict, qid: str, body: QuoteIn) -> dict:
        q = self._row(qid)
        if q["status"] not in ("Draft", "Pending approval"):
            raise HTTPException(409, f"Only a draft or a pending quotation can be edited; this one is {q['status']}.")
        self._check_pricing_rights(user, body.lines)
        old = json.loads(q["inputs"])
        inputs = dict(lines=body.lines, margin_pct=body.margin_pct, markup_pct=body.markup_pct, pricing_basis=body.pricing_basis,
                      tc_allowance=body.tc_allowance,
                      vat_enabled=body.vat_enabled, quantity_sources=body.quantity_sources or old.get("quantity_sources"))
        self._price(inputs)
        self.db.execute("UPDATE quotation SET inputs = ?, customer_id = COALESCE(?, customer_id), "
                        "payment_terms_days = COALESCE(?, payment_terms_days) WHERE id = ?",
                        (json.dumps(jsonable(inputs)), body.customer_id,
                         None if body.payment_terms_days in (None, "") else str(body.payment_terms_days), qid))
        if q["status"] == "Pending approval":   # re-priced: back to Draft, to be submitted again
            self.db.execute("UPDATE quotation SET status = 'Draft', submitted_total = NULL, route = NULL WHERE id = ?",
                            (qid,))
            self._event(q, user, "reprice", "Pending approval", "Draft")
        else:
            self._event(q, user, "edit", "Draft", "Draft")
        return self.get(qid)

    def submit(self, user: dict, qid: str) -> dict:
        q = self._row(qid)
        if not acts_as(user, *PREPARERS):
            raise HTTPException(403, f"Quotations are submitted by {' or '.join(PREPARERS)}.")
        if q["status"] != "Draft":
            raise HTTPException(409, f"Only a draft can be submitted; this quotation is {q['status']}.")
        priced = self._price(json.loads(q["inputs"]))
        route = self.rules.evaluate(self.rules.metrics(priced, self.customer(q["customer_id"]), q["payment_terms_days"]))
        for s in route["route"]:
            s.update(status="Pending", by=None, at=None, comment=None)
        self.db.execute("UPDATE quotation SET status = 'Pending approval', submitted_total = ?, submitted_by = ?, "
                        "submitted_at = ?, route = ? WHERE id = ?",
                        (str(priced["totals"]["total_selling_value"]), user["id"], _now(),
                         json.dumps(jsonable(route)), qid))
        self._event(q, user, "submit", "Draft", "Pending approval",
                    f"Route: {' > '.join(s['approver'] for s in route['route'])}; fired {', '.join(route['fired'])}")
        if route["route"]:
            self._tell(q, user, "approval_request", f"{q['quote_no']} v{q['version']} is waiting for your approval",
                       f"{user['name']} ({user['role']}) submitted it: AED {priced['totals']['total_selling_value']:,.2f}, "
                       f"rule {route['route'][0]['rule_id']}.", to_role=route["route"][0]["approver"])
        return self.get(qid)

    def decide(self, user: dict, qid: str, body: DecisionIn) -> dict:
        q = self._row(qid)
        if body.decision not in ("approve", "reject"):
            raise HTTPException(422, "decision must be 'approve' or 'reject'")
        if q["status"] != "Pending approval":
            raise HTTPException(409, f"This quotation is {q['status']}; there is nothing to decide.")
        route = json.loads(q["route"])
        step = next(s for s in route["route"] if s["status"] == "Pending")
        if not acts_as(user, step["approver"]):
            later = [s["approver"] for s in route["route"] if s["status"] == "Pending"]
            msg = (f"Waiting for {step['approver']} first (step {step['step']})." if user["role"] in later
                   else f"Your role ({user['role']}) is not an approver on this route ({' > '.join(later)}).")
            raise HTTPException(403, msg)
        if user["id"] == q["submitted_by"]:
            raise HTTPException(403, "You submitted this quotation; someone else must approve it.")
        comment = (body.comment or "").strip() or None
        if body.decision == "reject":
            if not comment:
                raise HTTPException(422, "A rejection needs a comment (costing_fields.csv: required on rejection).")
            step.update(status="Rejected", by=user["id"], at=_now(), comment=comment)
            self.db.execute("UPDATE quotation SET status = 'Rejected', route = ? WHERE id = ?", (json.dumps(route), qid))
            self._event(q, user, "reject", "Pending approval", "Rejected", comment)
            self._tell(q, user, "rejected", f"{q['quote_no']} v{q['version']} was rejected by {user['name']}",
                       f"Reviewed by {user['name']} ({user['role']}): {comment}", to_user=q["submitted_by"])
            return self.get(qid)
        # approve: re-price the stored quotation with today's item master and settings
        priced = self._price(json.loads(q["inputs"]))
        now_total = str(priced["totals"]["total_selling_value"])
        if now_total != q["submitted_total"]:
            self._event(q, user, "approval_refused", "Pending approval", "Pending approval",
                        f"Total changed since submission: {q['submitted_total']} -> {now_total}")
            raise HTTPException(409, f"The total changed since submission ({q['submitted_total']} -> {now_total}); "
                                     "revise and resubmit.")
        step.update(status="Approved", by=user["id"], at=_now(), comment=comment)
        done = all(s["status"] == "Approved" for s in route["route"])
        status = "Approved" if done else "Pending approval"
        self.db.execute("UPDATE quotation SET status = ?, route = ?, approved_by = ?, approved_at = ? WHERE id = ?",
                        (status, json.dumps(route), user["id"] if done else None, _now() if done else None, qid))
        self._event(q, user, "approve", "Pending approval", status, comment or f"Step {step['step']} ({step['rule_id']})")
        if done:
            self._tell(q, user, "approved", f"{q['quote_no']} v{q['version']} was approved by {user['name']}",
                       f"Reviewed and approved by {user['name']} ({user['role']})" + (f": {comment}" if comment else "."),
                       to_user=q["submitted_by"])
        else:
            nxt = next(s for s in route["route"] if s["status"] == "Pending")
            self._tell(q, user, "approval_request", f"{q['quote_no']} v{q['version']} is waiting for your approval",
                       f"{user['name']} ({user['role']}) approved step {step['step']}; step {nxt['step']} is yours.",
                       to_role=nxt["approver"])
        if done and self.on_approved is not None:
            try:
                self.on_approved(qid, user)
            except Exception as e:  # noqa: BLE001  the approval stands; the ERP status shows the failure
                self.db.audit(user, "erp_post_error", "quotation", qid, dict(error=f"{type(e).__name__}: {e}"[:300]))
        return self.get(qid)

    def revise(self, user: dict, qid: str) -> dict:
        q = self._row(qid)
        if q["status"] not in ("Rejected",):
            raise HTTPException(409, f"Only a rejected quotation is revised; this one is {q['status']}.")
        inputs = json.loads(q["inputs"])
        body = QuoteIn(lines=inputs["lines"], margin_pct=inputs.get("margin_pct"), markup_pct=inputs.get("markup_pct"),
                       pricing_basis=inputs.get("pricing_basis"),
                       tc_allowance=inputs.get("tc_allowance"), vat_enabled=inputs.get("vat_enabled"), customer_id=q["customer_id"],
                       payment_terms_days=q["payment_terms_days"], quantity_sources=inputs.get("quantity_sources"))
        return self.create(user, body, label=q["label"], quote_no=q["quote_no"], version=q["version"] + 1, parent_id=qid)

    def from_scenario(self, user: dict, sid: str) -> dict:
        sc = {r["scenario_id"]: r for r in self.uc3.repo.rows("demo_scenarios")}
        if sid not in sc:
            raise HTTPException(404, f"Unknown scenario {sid}")
        s = sc[sid]
        lines = []
        for l in self.uc3.repo.rows("demo_scenario_lines"):
            if l["scenario_id"] != sid:
                continue
            line = dict(item_code=l["item_code"], qty=l["qty"])
            if l["customer_discount_pct"]:
                line["customer_discount_pct"] = l["customer_discount_pct"]
            if l["special_price"]:
                line.update(special_price=l["special_price"], special_price_reason=l["special_price_reason"])
            lines.append(line)
        body = QuoteIn(lines=lines, margin_pct=s["margin_pct"] or None, tc_allowance=s["tc_allowance_aed"] or None,
                       customer_id=s["customer_id"], payment_terms_days=s["payment_terms_days"] or None)
        return self.create(user, body, label=f"{s['label']}: {sid} {s['name']} (expected route: {s['expected_route']})")

    # ------------------------------------------------------------------ exports
    def export(self, user: dict, qid: str, kind: str) -> tuple[bytes, str, str]:
        q = self.get(qid)
        priced = self._price(q["inputs"])
        header = dict(quote_no=q["quote_no"], revision=q["version"], project="SP-01 Residential tower B+G+3P+41",
                      customer=q["customer"]["customer_name"], date=q["created_at"][:10], validity_days=30,
                      payment_terms_days=q["payment_terms_days"] or q["customer"]["payment_terms_days"],
                      currency=priced["totals"]["currency"], status=q["status"])
        if kind.startswith("customer") and q["status"] != "Approved":
            raise HTTPException(409, "The customer quotation is produced only after approval.")
        events = q["events"]
        if kind == "customer.xlsx":
            data = customer_xlsx(priced, header)
        elif kind == "customer.pdf":
            data = customer_pdf(priced, header)
        elif kind == "internal.xlsx":
            data = internal_xlsx(priced, header, route=q["route"], quantity_sources=q["inputs"].get("quantity_sources"),
                                 events=events)
        elif kind == "internal.pdf":
            data = internal_pdf(priced, header, route=q["route"], events=events)
        else:
            raise HTTPException(404, kind)
        self.db.audit(user, "export_quotation", "quotation", qid, dict(kind=kind, quote_no=q["quote_no"],
                                                                      version=q["version"]))
        media = ("application/pdf" if kind.endswith(".pdf")
                 else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        return data, media, f"{q['quote_no']}_v{q['version']}_{kind.replace('.', '_', 1)}"


def router(svc: QuoteService, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc3")

    @r.get("/scenarios")
    def scenarios():
        return svc.uc3.repo.rows("demo_scenarios")

    @r.get("/quotes")
    def quotes():
        return svc.list()

    @r.post("/quotes")
    def create(body: QuoteIn, user: dict = Depends(current_user)):
        return svc.create(user, body, label="SP-01 Residential tower")

    @r.post("/quotes/from-scenario/{sid}")
    def from_scenario(sid: str, user: dict = Depends(current_user)):
        return svc.from_scenario(user, sid)

    @r.get("/quotes/{qid}")
    def get(qid: str):
        return svc.get(qid)

    @r.put("/quotes/{qid}")
    def update(qid: str, body: QuoteIn, user: dict = Depends(current_user)):
        return svc.update(user, qid, body)

    @r.post("/quotes/{qid}/submit")
    def submit(qid: str, user: dict = Depends(current_user)):
        return svc.submit(user, qid)

    @r.post("/quotes/{qid}/decision")
    def decide(qid: str, body: DecisionIn, user: dict = Depends(current_user)):
        return svc.decide(user, qid, body)

    @r.post("/quotes/{qid}/revise")
    def revise(qid: str, user: dict = Depends(current_user)):
        return svc.revise(user, qid)

    @r.get("/quotes/{qid}/{kind}")
    def export(qid: str, kind: str, user: dict = Depends(current_user)):
        data, media, name = svc.export(user, qid, kind)
        return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})
    return r
