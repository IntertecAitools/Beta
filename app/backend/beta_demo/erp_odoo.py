"""Step 7 of the integration flow: an approved quotation is posted to Odoo as a sales quotation (sale.order),
through Odoo's external XML-RPC API (standard library only).

What is sent is the customer view of the quotation: item, description, quantity and unit price per line, plus the
T&C allowance and the rounding adjustment as their own lines, so the Odoo total equals the approved total. VAT is
left to Odoo's own tax rules. Cost, margin and approval detail are never sent.

Connection settings come from the environment (the untracked .env, read by run.py): ODOO_URL, ODOO_DB, ODOO_USER,
ODOO_API_KEY. The key is never logged, stored or returned by any endpoint. Without them an approved quotation stays
"Not posted" and can be posted later with "Retry posting".

Posting is idempotent: before creating an order, Odoo is searched for one with the same client reference
("<quote_no> v<version>"); a retry after a lost answer finds it instead of creating a second order.
"""
from __future__ import annotations

import os
import threading
import urllib.parse
import xmlrpc.client
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException

from .users import acts_as

SCHEMA = """
CREATE TABLE IF NOT EXISTS erp_posting (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quote_id TEXT NOT NULL,
    at TEXT NOT NULL,
    by_id TEXT,
    status TEXT NOT NULL,          -- Posted | Failed
    erp_ref TEXT,
    message TEXT
);
"""
RETRY_ROLES = ("Administrator", "GM Sales", "Managing Director", "Finance manager", "Sales manager")
TC_CODE = "BETA-TC-ALLOWANCE"
ROUNDING_CODE = "BETA-ROUNDING"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def settings() -> dict | None:
    s = {k: os.environ.get(f"ODOO_{k.upper()}", "").strip() for k in ("url", "db", "user", "api_key")}
    return s if all(s.values()) else None


def _num(v) -> float:
    return float(Decimal(str(v)))


class OdooClient:
    """The few Odoo calls this step needs. `transport` lets tests replace the network."""

    def __init__(self, s: dict, transport=None):
        self.s = s
        url = s["url"].rstrip("/")
        self.common = transport("common") if transport else xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common", allow_none=True)
        self.models = transport("object") if transport else xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/object", allow_none=True)
        self.uid = None

    def login(self) -> int:
        self.uid = self.common.authenticate(self.s["db"], self.s["user"], self.s["api_key"], {})
        if not self.uid:
            raise PermissionError("Odoo refused the sign-in (check ODOO_USER and ODOO_API_KEY in .env)")
        return self.uid

    def call(self, model: str, method: str, *args, **kw):
        return self.models.execute_kw(self.s["db"], self.uid, self.s["api_key"], model, method, list(args), kw)

    def find_or_create(self, model: str, domain: list, values: dict) -> int:
        ids = self.call(model, "search", domain, limit=1)
        return ids[0] if ids else self.call(model, "create", values)

    def post_order(self, doc: dict) -> tuple[int, str, bool]:
        """(order id, order name, created now?) for the quotation document from erp_document()."""
        self.login()
        found = self.call("sale.order", "search_read", [["client_order_ref", "=", doc["ref"]]], fields=["name"], limit=1)
        if found:
            return found[0]["id"], found[0]["name"], False
        partner = self.find_or_create("res.partner", [["ref", "=", doc["customer_id"]]],
                                      dict(name=doc["customer_name"], ref=doc["customer_id"], is_company=True))
        lines = []
        for l in doc["lines"]:
            product = self.find_or_create("product.product", [["default_code", "=", l["item_code"]]],
                                          dict(name=l["description"] or l["item_code"], default_code=l["item_code"],
                                               list_price=l["unit_price"], sale_ok=True))
            lines.append((0, 0, dict(product_id=product, name=l["description"] or l["item_code"],
                                     product_uom_qty=l["qty"], price_unit=l["unit_price"])))
        oid = self.call("sale.order", "create", dict(partner_id=partner, client_order_ref=doc["ref"], order_line=lines,
                                                     note=f"Beta Industrial Design-to-Quote, {doc['ref']}, {doc['project']}"))
        name = self.call("sale.order", "read", [oid], fields=["name"])[0]["name"]
        return oid, name, True


def erp_document(q: dict, rows: list, tail: list, project: str) -> dict:
    """The record sent to the ERP, from the customer rows of quote_docs (No, Item, Description, Brand, Qty,
    Unit price, Amount) and the totals lines."""
    lines = [dict(item_code=r[1], description=r[2], qty=_num(r[4]), unit_price=_num(r[5]), amount=_num(r[6])) for r in rows]
    for label, v in tail:   # the T&C allowance and the rounding adjustment, as on the customer quotation
        low = label.lower()
        if v is None or low.startswith(("total", "grand total", "vat")) or not _num(v):
            continue
        code = TC_CODE if "allowance" in low else ROUNDING_CODE
        lines.append(dict(item_code=code, description=label, qty=1.0, unit_price=_num(v), amount=_num(v)))
    total = next((_num(v) for label, v in tail if label.lower().startswith("total")), sum(l["amount"] for l in lines))
    return dict(ref=f"{q['quote_no']} v{q['version']}", quote_id=q["id"], customer_id=q["customer_id"],
                customer_name=q["customer"]["customer_name"], project=project, currency="AED", lines=lines, total=total)


class ErpService:
    def __init__(self, db, quotes, client_factory=None):
        self.db, self.quotes = db, quotes
        self.client_factory = client_factory or (lambda s: OdooClient(s))
        self._lock = threading.Lock()
        with db._lock:
            db.conn.executescript(SCHEMA)
            db.conn.commit()

    def document(self, qid: str) -> dict:
        from .quote_docs import _customer_rows
        q = self.quotes.get(qid)
        _, rows, tail = _customer_rows(self.quotes._price(q["inputs"]))
        return erp_document(q, rows, tail, "SP-01 Residential tower B+G+3P+41")

    def last(self, qid: str) -> dict | None:
        r = self.db.query("SELECT * FROM erp_posting WHERE quote_id = ? ORDER BY id DESC LIMIT 1", (qid,))
        return r[0] if r else None

    def status(self, qid: str) -> dict:
        q = self.quotes._row(qid)
        last = self.last(qid)
        if q["status"] != "Approved":
            return dict(status="Not posted", erp_ref=None, at=None, message="Posted to Odoo once the quotation is approved.")
        if last is None:
            msg = ("Approved; ready for Odoo. Add the Odoo connection to .env, then click Retry posting."
                   if settings() is None else "Approved; ready for Odoo. Click Retry posting to send it.")
            return dict(status="Not posted", erp_ref=None, at=None, message=msg)
        return dict(status=last["status"], erp_ref=last["erp_ref"], at=last["at"], message=last["message"] or "")

    def post(self, qid: str, user: dict | None) -> dict:
        q = self.quotes._row(qid)
        if q["status"] != "Approved":
            raise HTTPException(409, f"Only an approved quotation is posted to the ERP; this one is {q['status']}.")
        with self._lock:
            last = self.last(qid)
            if last and last["status"] == "Posted":
                return self.status(qid)
            s = settings()
            if s is None:
                return self.status(qid)
            doc = self.document(qid)
            try:
                oid, name, created = self.client_factory(s).post_order(doc)
                status, ref = "Posted", name
                msg = (f"Odoo sales quotation {name} (id {oid}) created with {len(doc['lines'])} lines, AED {doc['total']:,.2f}"
                       if created else f"Already in Odoo as {name} (id {oid}); not posted twice")
            except (OSError, xmlrpc.client.Error, PermissionError, KeyError, IndexError) as e:
                status, ref, msg = "Failed", None, f"Odoo did not accept the quotation: {type(e).__name__}: {str(e)[:200]}"
            self.db.execute("INSERT INTO erp_posting (quote_id, at, by_id, status, erp_ref, message) VALUES (?,?,?,?,?,?)",
                            (qid, _now(), user["id"] if user else None, status, ref, msg))
            self.db.audit(user or dict(id="system", role="system"), "erp_post", "quotation", qid,
                          dict(ref=doc["ref"], status=status, erp_ref=ref))
        return self.status(qid)

    def connection(self) -> dict:
        s = settings()
        if s is None:
            return dict(connected=False, system="Odoo", host=None, last_check=None,
                        message="Odoo connection is set in .env (ODOO_URL, ODOO_DB, ODOO_USER, ODOO_API_KEY).")
        host = urllib.parse.urlsplit(s["url"]).netloc
        try:
            c = self.client_factory(s)
            c.login()
            return dict(connected=True, system="Odoo", host=host, last_check=_now(), message=f"Signed in to database {s['db']}.")
        except (OSError, xmlrpc.client.Error, PermissionError) as e:
            return dict(connected=False, system="Odoo", host=host, last_check=_now(), message=f"{type(e).__name__}: {str(e)[:200]}")


def router(svc: ErpService, current_user) -> APIRouter:
    r = APIRouter()

    @r.get("/api/uc3/quotes/{qid}/erp-status")
    def erp_status(qid: str):
        return svc.status(qid)

    @r.get("/api/uc3/quotes/{qid}/erp-document")
    def erp_doc(qid: str):
        return svc.document(qid)

    @r.post("/api/uc3/quotes/{qid}/erp-retry")
    def erp_retry(qid: str, user: dict = Depends(current_user)):
        if not acts_as(user, *RETRY_ROLES):
            raise HTTPException(403, f"Posting to the ERP is done by {', '.join(RETRY_ROLES)}.")
        return svc.post(qid, user)

    @r.get("/api/admin/integrations/erp")
    def erp_connection(user: dict = Depends(current_user)):
        return svc.connection()
    return r
