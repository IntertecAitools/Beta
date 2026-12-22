"""From uploaded drawings to the quotation: the take-off (Drawing take-off) becomes a floor schedule, the schedule
is priced as a quotation (Costing and quotes), optionally for a partner request (Partner requests), and the ERP
assistant can read all of it.

Symbols become items through demo_inputs/symbol_item_map.csv (status "proposed": Beta confirms its own symbols and
items). Symbols without an item (light fittings: not in the price list) are listed, never priced with a guess.
The spare percentage is the costing settings' spare_pct, the same as the SCH floor schedule.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .quotes import QuoteIn
from .uc2 import apply_spare

MAP_FILE = Path(__file__).parent / "demo_inputs" / "symbol_item_map.csv"
SCHEMA = """
CREATE TABLE IF NOT EXISTS takeoff_quote (
    quote_id TEXT PRIMARY KEY, batch_id TEXT NOT NULL, partner_request_id TEXT, created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TakeoffFlow:
    def __init__(self, db, uc1a, uc2, quotes, uc4):
        self.db, self.uc1a, self.uc2, self.quotes, self.uc4 = db, uc1a, uc2, quotes, uc4
        with db._lock:
            db.conn.executescript(SCHEMA)
            db.conn.commit()

    def mapping(self) -> list[dict]:
        with MAP_FILE.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def _known_request(self, rid: str) -> bool:
        return any(r["request_id"] == rid for r in self.uc4.list()["rows"])

    # ---------------- Drawing take-off -> floor schedule
    def schedule(self, bid: str) -> dict:
        try:
            v = self.uc1a.batch_view(bid)
        except (IndexError, KeyError):
            raise HTTPException(404, f"Unknown take-off {bid}")
        done = [f for f in v["files"] if f.get("status") == "done"]
        if not done:
            raise HTTPException(409, "No drawing in this take-off has been counted yet (DXF drawings are counted).")
        rows: dict[tuple, dict] = {}
        for r in v["per_level"]:
            key = (r["level"], r["drawing_no"])
            rows.setdefault(key, {"level": r["level"], "drawing_no": r["drawing_no"], "counts": {}})
            rows[key]["counts"][r["symbol"]] = rows[key]["counts"].get(r["symbol"], 0) + int(r["count"] or 0)
        symbols = sorted({s for row in rows.values() for s, n in row["counts"].items() if n})
        totals = {s: sum(row["counts"].get(s, 0) for row in rows.values()) for s in symbols}
        spare = self.uc2.default_spare_pct()
        with_spare = {s: apply_spare(n, spare) for s, n in totals.items()}
        per_symbol = {}
        for m in self.mapping():
            per_symbol.setdefault(m["symbol"], []).append(m)
        lines: dict[str, dict] = {}
        for s in symbols:
            for m in per_symbol.get(s, []):
                q = with_spare[s] * int(m["qty_per_symbol"])
                l = lines.setdefault(m["item_code"], {"item_code": m["item_code"], "qty": 0, "symbols": []})
                l["qty"] += q
                l["symbols"].append(f"{s} {totals[s]} + spare = {with_spare[s]}")
        return dict(batch_id=bid, drawings=sorted({r["drawing_no"] for r in rows.values()}),
                    rows=sorted(rows.values(), key=lambda r: (r["level"], r["drawing_no"])), symbols=symbols,
                    totals=totals, spare_pct=str(spare), with_spare=with_spare, lines=list(lines.values()),
                    unpriced=[s for s in symbols if s not in per_symbol],
                    mapping_note="Symbol-to-item list: proposed; Beta confirms its own symbols and items.")

    # ---------------- floor schedule -> quotation (optionally for a partner request)
    def create_quote(self, user: dict, bid: str, partner_request_id: str | None = None) -> dict:
        s = self.schedule(bid)
        if not s["lines"]:
            raise HTTPException(422, "None of the counted symbols has an item in the symbol-to-item list, "
                                     "so there is nothing to price.")
        rid = (partner_request_id or "").strip() or None
        if rid and not self._known_request(rid):
            raise HTTPException(404, f"Unknown partner request {rid}")
        sources = [dict(item_code=l["item_code"], qty=l["qty"],
                        source=f"Take-off {', '.join(s['drawings'])}: " + "; ".join(l["symbols"]))
                   for l in s["lines"]]
        body = QuoteIn(lines=[dict(item_code=l["item_code"], qty=l["qty"]) for l in s["lines"]], quantity_sources=sources)
        label = f"Take-off {', '.join(s['drawings'])}" + (f" for partner request {rid}" if rid else "")
        q = self.quotes.create(user, body, label=label)
        self.db.execute("INSERT INTO takeoff_quote (quote_id, batch_id, partner_request_id, created_at) VALUES (?,?,?,?)",
                        (q["id"], bid, rid, _now()))
        self.db.audit(user, "takeoff_quote", "quotation", q["id"], dict(batch=bid, partner_request=rid))
        return q

    def quotes_for(self, rid: str | None = None, bid: str | None = None) -> list[dict]:
        sql = ("SELECT t.batch_id, t.partner_request_id, q.id, q.quote_no, q.version, q.status, q.label, "
               "q.submitted_total, q.created_at FROM takeoff_quote t JOIN quotation q ON q.id = t.quote_id")
        where, args = [], []
        if rid:
            where.append("t.partner_request_id = ?"); args.append(rid)
        if bid:
            where.append("t.batch_id = ?"); args.append(bid)
        rows = self.db.query(sql + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY q.created_at DESC",
                             tuple(args))
        for r in rows:
            r["total_selling_value"] = str(self.quotes.get(r["id"])["view"]["totals"]["total_selling_value"])
        return rows

    # ---------------- what the ERP assistant reads
    def summary(self) -> dict:
        takeoffs = []
        for b in self.uc1a.list_batches():
            try:
                s = self.schedule(b["id"])
            except HTTPException:
                continue
            takeoffs.append(dict(batch_id=b["id"], drawings=s["drawings"],
                                 floors=[dict(level=r["level"], drawing_no=r["drawing_no"], counts=r["counts"]) for r in s["rows"]],
                                 building_totals=s["totals"], priced_items=s["lines"], not_priced=s["unpriced"]))
        return dict(takeoffs=takeoffs, takeoff_quotes=self.quotes_for())


class QuoteFromTakeoffIn(BaseModel):
    partner_request_id: str | None = None


def router(flow: TakeoffFlow, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/takeoff", dependencies=[Depends(current_user)])

    @r.get("/status")
    def status():
        """Has any drawing been uploaded and counted? Screens built from drawings stay empty until then."""
        counted = [b for b in flow.uc1a.list_batches() if b["done"] > 0]
        return dict(has_drawings=bool(counted), counted_batches=len(counted),
                    latest_batch=counted[0]["id"] if counted else None)

    @r.get("/mapping")
    def mapping():
        return flow.mapping()

    @r.get("/batches/{bid}/schedule")
    def schedule(bid: str):
        return flow.schedule(bid)

    @r.post("/batches/{bid}/quote")
    def quote(bid: str, body: QuoteFromTakeoffIn, user: dict = Depends(current_user)):
        return flow.create_quote(user, bid, body.partner_request_id)

    @r.get("/quotes")
    def quotes(partner_request_id: str | None = None, batch_id: str | None = None):
        return flow.quotes_for(partner_request_id, batch_id)

    @r.get("/summary")
    def summary():
        return flow.summary()

    return r
