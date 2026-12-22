"""FastAPI application. One process serves the API and the built frontend."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import os

from . import config
from .db import Database
from .repository import DataRepository, MissingSourceError, default_repository
from .rules import rule_catalogue
from .sources import CERT, source_registry
from .users import demo_users
from .rulestore import RuleStore
from . import auth, notify, erp_odoo, features, uc5_chat, floor_rules, prism, hvac_pricing, quotes, seed, uc1a, uc1b, uc1b_schedule, uc2, uc3, uc4, uc5, takeoff_flow, pdf_vision

# The step navigator follows the flow agreed in the plan. `milestone` says when each screen is built.
STEPS = [
    dict(id="uc1a", uc="UC1A", title="Quantity take-off", milestone="M2",
         summary="Counts the legend symbols on two synthetic stand-in drawings (Saffron Heights, a fictional project, PR0001 in the demo dataset), per level "
                 "and per building, checks them against the stand-in answer key, and exports Excel."),
    dict(id="uc1b-single", uc="UC1B", title="Air outlet selection: single", milestone="M3",
         summary="Finds the smallest air outlet size within the airflow, NC and velocity limits with Intertec's selection engine "
                 "(the method Beta described); every value is labelled Tested, Interpolated, Extrapolated or Estimated."),
    dict(id="uc1b-schedule", uc="UC1B", title="Air outlet selection: schedule", milestone="M3b",
         summary="Checks a consultant schedule from Excel line by line (demo: specimen 3, Beta's completed selections), maps it to "
                 "Beta models and proposes the smallest passing size; Excel and PDF export."),
    dict(id="uc2", uc="UC2", title="SCH floor schedule", milestone="M4",
         summary="Builds the SCH for SP-01, the reference tower, from the dataset's floor schedule, not from the UC1A drawings "
                 "(a different building); adds 5% spare per column and flags 462 vs 513 and 0 vs 159 against the costing quantities."),
    dict(id="uc3-costing", uc="UC3", title="Costing and quotation", milestone="M5",
         summary="Prices SP-01 from the item master and the stand-in costing fields: margin on price, T&C allowance, what-if. "
                 "348,423.53 at 15% is a regression of the demo's arithmetic."),
    dict(id="uc3-approval", uc="UC3", title="Approval and export", milestone="M6",
         summary="Routes a quotation by Intertec's reading of the draft approval matrix; demo users approve or reject; audit trail; "
                 "customer and internal Excel and PDF."),
]
BUILT_MILESTONES: set[str] = {"M2", "M3", "M3b", "M4", "M5", "M6"}

KNOWN_LIMITS = [
    "All take-off testing uses two synthetic stand-in drawings (SH-EL-LT-L07, SH-EL-LT-B01); Beta's real DWGs are not available.",
    "The stand-in PDFs have no text layer; PDF take-off is not supported.",
    "DWG needs a conversion step to DXF (licensed library); it is a pluggable step and is not configured in this demo.",
    "What detector 'type C' means, and where the '2 C' in the SCH come from, is open BRD question Q2.",
    "The 10 m high-bay scenario from earlier demos was never validated with Beta engineers and is not an engineering recommendation.",
    "Related-item quantities for SP-01 (sensor, push buttons, frames, LCP, cable) are demo defaults, source unverified.",
    "UC1B: the 80 reference runs were computed by Intertec's selection_engine.py; 80/80 shows fidelity to that engine, not correctness against Beta's software.",
    "UC1B: six Tested grille rows (PF-00360 to PF-00365) look like data-entry errors; results using them are flagged Implausible (OQ-M3-1).",
    "UC1B schedule mode: SLD45, RLD45, SADB and RAD have no performance table, so those lines are not checked; the BRD 95% acceptance cannot be met yet (OQ-M3b-3).",
    "UC1B schedule mode: PDF schedule import is deferred; Excel only.",
]


class SessionIn(BaseModel):
    user_id: str


def create_app(repo: DataRepository | None = None, state_dir: Path | None = None,
               uc1a_limits: "uc1a.Limits | None" = None, dwg_converter=None, seed_demo: bool | None = None) -> FastAPI:
    """seed_demo: create the canonical quotation in a state without quotations (default config.SEED_DEMO)."""
    repo = repo or default_repository()
    state_dir = Path(state_dir or config.STATE_DIR)
    db = Database(state_dir / "beta_demo.sqlite")
    db.sync_users(demo_users(repo.table("approval_matrix"), demo_admin=config.DEMO_MODE))

    # docs_url/redoc_url/openapi_url off: Swagger UI and ReDoc load scripts from a CDN (no internet at runtime).
    app = FastAPI(title="Beta Industrial demo: take-off, selection, schedules and costing",
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.repo, app.state.db, app.state.state_dir = repo, db, state_dir

    def current_user(x_demo_user: str | None = Header(default=None)) -> dict:
        u = db.user(x_demo_user)
        if u is None:
            raise HTTPException(401, "Pick a demo user (X-Demo-User header missing or unknown).")
        return u

    app.state.current_user = current_user

    @app.get("/api/health")
    def health():
        try:
            source_registry(repo)
            ok = True
        except (MissingSourceError, ValueError):
            ok = False
        return dict(status="ok", sources_ok=ok)

    @app.get("/api/meta")
    def meta():
        return dict(cert_classes=CERT, known_limits=KNOWN_LIMITS, demo_mode=config.DEMO_MODE,
                    preparer_roles=list(quotes.PREPARERS), pricing_role=quotes.PRICING_ROLE,
                    demo_admin_role=seed.ADMIN_ROLE)

    @app.get("/api/users")
    def users():
        return db.users()

    @app.get("/api/me")
    def me(user: dict = Depends(current_user)):
        return user

    @app.post("/api/session")
    def switch_user(body: SessionIn):
        u = db.user(body.user_id)
        if u is None:
            raise HTTPException(404, f"Unknown demo user {body.user_id!r}. Pick one of the listed users.")
        db.audit(u, "switch_user", "user", u["id"])
        return u

    @app.get("/api/audit")
    def audit(limit: int = 200):
        return db.audit_events(limit)

    @app.get("/api/sources")
    def sources():
        return source_registry(repo)

    @app.get("/api/rules")
    def rules():
        return rule_catalogue(repo)

    @app.get("/api/open-questions")
    def open_questions():
        return repo.table("open_questions").fillna("").to_dict("records")

    @app.get("/api/steps")
    def steps():
        return [dict(s, built=s["milestone"] in BUILT_MILESTONES) for s in STEPS]

    @app.get("/api/projects")
    def projects():
        p = repo.table("project")
        sp = p[p.project_id == "SP-01"].iloc[0]
        return [dict(project_id=sp.project_id, project_name=sp.project_name, floors=int(sp.floors),
                     basements=int(sp.basements), podiums=int(sp.podiums),
                     role="Reference project (SCH and costing sheet)",
                     **{"class": "beta_data"})]

    # Feature flags and the 501 "not built" stubs. Registered before the domain routers so that a stub such as
    # /api/uc3/quotes/{qid}/erp-status is matched before /api/uc3/quotes/{qid}/{kind}.
    app.include_router(features.router(current_user))

    app.state.uc1a = uc1a.Uc1aService(db, repo, state_dir, uc1a_limits, dwg_converter)
    if os.environ.get("BETA_PDF_VISION", "1").strip().lower() not in ("0", "false", "no", "off"):
        app.state.uc1a.vision = pdf_vision.PdfVision()
    app.include_router(uc1a.router(app.state.uc1a, current_user))
    app.state.uc1b = uc1b.Uc1bService(repo, db)
    app.include_router(uc1b.router(app.state.uc1b, current_user))
    app.state.uc1b_schedule = uc1b_schedule.ScheduleService(repo, db, app.state.uc1b)
    app.include_router(uc1b_schedule.router(app.state.uc1b_schedule, current_user))
    app.state.uc2 = uc2.Uc2Service(repo, db)
    app.include_router(uc2.router(app.state.uc2, current_user))
    app.state.rules = RuleStore(db)
    app.state.floor_rules = floor_rules.FloorRulesService(app.state.uc2, app.state.rules, db)
    app.include_router(floor_rules.router(app.state.floor_rules, current_user))
    app.include_router(prism.router(current_user, state_dir=state_dir))
    app.state.uc3 = uc3.Uc3Service(repo)
    app.include_router(uc3.router(app.state.uc3, current_user))
    app.state.quotes = quotes.QuoteService(db, app.state.uc3)
    app.state.erp = erp_odoo.ErpService(db, app.state.quotes)
    app.state.quotes.on_approved = app.state.erp.post
    app.include_router(erp_odoo.router(app.state.erp, current_user))   # before quotes: /quotes/{qid}/{kind}
    app.state.uc4 = uc4.Uc4Service(repo, db, state_dir)
    app.include_router(uc4.router(app.state.uc4, current_user))
    app.state.takeoff = takeoff_flow.TakeoffFlow(db, app.state.uc1a, app.state.uc2, app.state.quotes, app.state.uc4)
    app.include_router(takeoff_flow.router(app.state.takeoff, current_user))
    app.state.notifier = notify.Notifier(db)
    app.state.quotes.notifier = app.state.uc4.notifier = app.state.notifier
    app.include_router(notify.router(app.state.notifier, current_user))
    app.include_router(auth.router(db))
    app.state.uc5 = uc5.Uc5Service(repo, db)
    app.state.uc5_chat = uc5_chat.Uc5Chat(app.state.uc5, db)
    app.state.uc5_chat.takeoff = app.state.takeoff
    app.include_router(uc5_chat.router(app.state.uc5_chat, current_user))
    app.include_router(uc5.router(app.state.uc5, current_user))
    app.include_router(quotes.router(app.state.quotes, current_user))

    def quote_quantities(qid: str):
        q = app.state.quotes.get(qid)
        qty: dict[str, int] = {}
        for l in q["inputs"]["lines"]:
            qty[l["item_code"]] = qty.get(l["item_code"], 0) + int(Decimal(str(l["qty"])))
        return qty, f"UC3 quotation {q['quote_no']} version {q['version']} ({q['status']})"
    app.state.uc2.quote_quantities = quote_quantities

    app.include_router(seed.router(app, current_user))
    app.state.seed_demo = config.SEED_DEMO if seed_demo is None else seed_demo
    if app.state.seed_demo:
        seed.seed_canonical(app)

    @app.get("/api/uc3/hvac-pricing/{sid}")
    def hvac(sid: str, user: dict = Depends(current_user)):
        """FR-3-09 (Should): price a UC1B schedule's lines from the manufactured item list (synthetic prices)."""
        doc = app.state.uc1b_schedule.get(sid)
        r = hvac_pricing.price_outlet_rows(hvac_pricing.rows_from_schedule(doc), app.state.uc3.items(),
                                           app.state.uc3.settings(), provenance=f"UC1B schedule {sid}")
        unverified = sum(1 for x in hvac_pricing.rows_from_schedule(doc) if not x["verified"])
        db.audit(user, "price_hvac_schedule", "selection_schedule", sid, dict(matched=r["matched_lines"]))
        return dict(uc3.jsonable({k: v for k, v in r.items() if k != "quote"}),
                    view=app.state.uc3.view(r["quote"]) if r["quote"] else None, lines=len(doc["lines"]),
                    unverified_sizes=unverified,
                    note="Sizes are the schedule's final sizes; lines whose size is unverified (not checked or "
                         "engineer review) are priced as given and counted in unverified_sizes.")

    _mount_frontend(app)
    return app


def _mount_frontend(app: FastAPI):
    dist = config.FRONTEND_DIST
    if not (dist / "index.html").exists():
        return
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str, request: Request):
        if path.startswith("api/") or path.split("/")[0] in ("docs", "redoc", "openapi.json"):
            raise HTTPException(404)
        f = dist / path
        return FileResponse(f if path and f.is_file() else dist / "index.html")
