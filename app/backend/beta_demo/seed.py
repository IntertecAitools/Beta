"""The demo's starting state and "Reset demo data" (demo mode only).

A fresh state holds ONE quotation: SP-01 at 15% margin with the quantities the costing screen shows (UC2-derived
513 / 159 / 2, demo defaults 55 / 55 / 52 / 58), total selling value 348,423.53, created and submitted by the demo
Estimator through the same service calls a person makes, so it is pending approval on the route the rules give it
(AP-02: GM Sales). It is labelled as a regression of the demo's arithmetic, not a Beta offer.

Reset removes the app's own run data (quotations, uploads, selection runs and schedules, uploaded files under the
state folder) and seeds again. Upload session usage is counted from upload_batch, so it restarts too. The audit trail is kept and the reset is recorded in it.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from . import config
from .quotes import QuoteIn
from .users import acts_as

CANONICAL_LABEL = ("Canonical demo quotation: SP-01 at 15% margin; regression of the demo's arithmetic; "
                   "quantities partly demo defaults, source unverified")
ADMIN_ROLE = "Administrator"
# Reset waits this long for drawings still being processed: their files are open (and locked on Windows) while read.
RESET_WAIT_S = 60.0
# Tables holding run data, children first. audit_event and app_user are kept.
RUN_TABLES = ("takeoff_quote", "erp_posting", "quotation_event", "quotation", "uploaded_file", "upload_batch", "selection_run", "selection_schedule",
              "rule_version")


def seed_canonical(app) -> dict | None:
    """Create and submit the canonical quotation if the state has no quotation. Returns it, or None."""
    db, svc = app.state.db, app.state.quotes
    if db.query("SELECT COUNT(*) AS n FROM quotation")[0]["n"]:
        return None
    estimator = next(u for u in db.users() if u["role"] == "Estimator")
    sp = app.state.uc3.sp01()
    lines = [dict(item_code=l["item_code"], qty=l["qty"]) for l in sp["input_lines"]]
    body = QuoteIn(lines=lines, margin_pct="0.15", tc_allowance="40000", vat_enabled=False,
                   customer_id="C0001", quantity_sources=sp["input_lines"])
    q = svc.create(estimator, body, label=CANONICAL_LABEL)
    q = svc.submit(estimator, q["id"])   # tells GM Sales (notification)
    ask_partner_review(app, estimator)
    db.audit(None, "seed_demo_data", "quotation", q["id"],
             dict(quote_no=q["quote_no"], total=q["submitted_total"], route=[s["approver"] for s in q["route"]["route"]],
                  label=CANONICAL_LABEL))
    return q


DEMO_PARTNER_REQUEST = "PRQ00282"


def ask_partner_review(app, estimator: dict) -> None:
    """The partner request of the demo script waits for GM Sales' review, like the quotation."""
    try:
        t = app.state.uc4.triage(DEMO_PARTNER_REQUEST)
    except HTTPException:
        return
    if not t["complete"]:
        app.state.uc4.ask_review(estimator, DEMO_PARTNER_REQUEST, len(t["missing"]))


class ResetBusy(Exception):
    pass


def reset(app, user: dict) -> dict:
    db = app.state.db
    if not app.state.uc1a.wait_idle(RESET_WAIT_S):
        raise ResetBusy(f"{app.state.uc1a.busy_files()} drawing(s) are still being processed; nothing was reset. "
                        "Try again when they have finished.")
    removed = {}
    with db._lock:
        for t in RUN_TABLES:
            removed[t] = db.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            db.conn.execute(f"DELETE FROM {t}")
        db.conn.commit()
    state = Path(app.state.state_dir).resolve()
    for name in ("uploads", "reports"):            # files the app wrote under its own state folder, nothing else
        d = (state / name).resolve()
        if d.is_dir() and d.parent == state:
            shutil.rmtree(d, ignore_errors=True)
    app.state.notifier.reset()     # notifications point at the run data just removed
    app.state.uc4.reset()          # UC4 new requests, replies, routes and the edited required-field list
    app.state.uc5.reset()          # UC5 asks, refusals and feedback (the simulated history is a file and stays)
    q = seed_canonical(app) if getattr(app.state, "seed_demo", True) else None
    db.audit(user, "reset_demo_data", "demo", "", dict(removed=removed, seeded=q and q["quote_no"]))
    return dict(removed=removed, quotations=len(app.state.quotes.list()), seeded=q and q["quote_no"])


def router(app, current_user) -> APIRouter:
    r = APIRouter()

    @r.post("/api/admin/reset-demo")
    def reset_demo(user: dict = Depends(current_user)):
        if not config.DEMO_MODE:
            raise HTTPException(403, "Reset demo data is available in demo mode only (BETA_DEMO_MODE).")
        if not acts_as(user, ADMIN_ROLE):
            raise HTTPException(403, f"Only the {ADMIN_ROLE} demo user can reset demo data; you are {user['role']}.")
        try:
            return reset(app, user)
        except ResetBusy as e:
            raise HTTPException(409, str(e))
    return r
