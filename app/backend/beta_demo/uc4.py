"""UC4: partner request triage on the synthetic partner-portal dataset (portal simulated; nothing is received or sent).

Data: ptl_partner, ptl_request, ptl_request_missing_field (all synthetic, read through the repository).
- Required fields per scope: uc4_required_fields.csv, derived by Intertec from the missing fields observed per scope
  (Beta's list not supplied). Editable; an edit is saved to the state folder and audited.
- A dataset request holds no field values, only the fields that were missing on arrival, so its missing set is read
  from ptl_request_missing_field and checked against the scope's required list. A new request (simulated portal
  form) states which required fields it provides; missing = required - provided.
- Completeness = present required fields / required fields. The dataset's completeness_pct is shown next to it; where
  the two differ, the reason is given and the config is not tuned to force a match.
- The draft reply (English only) lists exactly the missing fields. A person approves it; "sending" is simulated.
- A complete request is routed by scope with an owner by a documented demo rule (uc4_routing.csv).
- Attachments: the dataset holds attachment counts only, no files, so reading them (FR-4-02) is not demonstrable.
"""
from __future__ import annotations

import csv
import io
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .db import Database
from .repository import DataRepository

SCHEMA = """
CREATE TABLE IF NOT EXISTS uc4_request (
    id TEXT PRIMARY KEY, created_at TEXT, created_by TEXT, partner_id TEXT, country TEXT, scope TEXT,
    channel TEXT, attachments INTEGER, provided TEXT);
CREATE TABLE IF NOT EXISTS uc4_reply (
    id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT, text TEXT, missing TEXT, status TEXT,
    approved_by TEXT, approved_role TEXT, approved_at TEXT);
CREATE TABLE IF NOT EXISTS uc4_route (
    id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT, use_case TEXT, screen TEXT, owner TEXT, rule TEXT,
    routed_by TEXT, routed_role TEXT, routed_at TEXT);
"""
RUN_TABLES = ("uc4_reply", "uc4_route", "uc4_request")
CONFIG_LABEL = "Derived by Intertec from the observed missing fields; Beta's list not supplied"
SYNTHETIC = "Synthetic: partner-portal dataset (simulated portal); no real partner, mailbox or webhook"
ATTACHMENTS_NOTE = "Not demonstrable: no attachment files in the dataset (ptl_request holds attachment counts only). FR-4-02 is not built."
REPLY_NOTE = ("Template written by Intertec. English only: Arabic and French replies (FR-4-07, Could) are not built. "
              "Sending is simulated: no email is sent.")
METRICS_LABEL = "The app's own page from ptl_request (synthetic history), not dashboard D4"
CHANNELS = ("Portal", "Email")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _num(v):
    return None if v in ("", None) else float(v)


class NewRequestIn(BaseModel):
    partner_id: str
    country: str
    scope: str
    channel: str = "Portal"
    attachments: int = 0
    provided: list[str] = []


class DeclineIn(BaseModel):
    comment: str = ""


# Who reviews a partner reply, and the desk that hears the decision (the presenter script's flow).
REPLY_APPROVER = "GM Sales"
REPLY_DESK = "Estimator"


class ConfigRow(BaseModel):
    scope: str
    field: str


class ConfigIn(BaseModel):
    rows: list[ConfigRow]
    comment: str = ""


class Uc4Service:
    def __init__(self, repo: DataRepository, db: Database, state_dir: Path):
        self.repo, self.db, self.state_dir = repo, db, Path(state_dir)
        with db._lock:
            db.conn.executescript(SCHEMA)
        self.partners = {p["partner_id"]: p for p in repo.rows("ptl_partner")}
        self.notifier = None             # set by the app: asks GM Sales to review a reply, and tells the desk the decision
        self.requests = {r["request_id"]: r for r in repo.rows("ptl_request")}
        self.missing_rows: dict[str, list[str]] = {}
        for m in repo.rows("ptl_request_missing_field"):
            self.missing_rows.setdefault(m["request_id"], []).append(m["missing_field"])
        self.routing = {r["scope"]: r for r in repo.rows("uc4_routing")}
        self.scopes = sorted({r["scope"] for r in self.requests.values()})

    # ---------------------------------------------------------------- config (FR-4-03)
    @property
    def config_path(self) -> Path:
        return self.state_dir / "uc4_required_fields.csv"

    def config_rows(self) -> list[dict]:
        if self.config_path.exists():
            with open(self.config_path, newline="", encoding="utf-8") as f:
                return list(csv.DictReader(f))
        return self.repo.rows("uc4_required_fields")

    def required(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {s: [] for s in self.scopes}
        for r in self.config_rows():
            out.setdefault(r["scope"], []).append(r["field"])
        return out

    def config_view(self) -> dict:
        return dict(rows=self.config_rows(), required=self.required(), label=CONFIG_LABEL,
                    edited=self.config_path.exists(), location=str(self.config_path) if self.config_path.exists()
                    else self.repo.location("uc4_required_fields"))

    def save_config(self, user: dict, body: ConfigIn) -> dict:
        seen, rows = set(), []
        for r in body.rows:
            scope, field = r.scope.strip(), r.field.strip()
            if scope not in self.scopes:
                raise HTTPException(422, f"Unknown scope {scope!r}; scopes in ptl_request: {', '.join(self.scopes)}")
            if not field:
                raise HTTPException(422, "A required field needs a name.")
            if (scope, field) in seen:
                raise HTTPException(422, f"{field!r} is listed twice for {scope!r}.")
            seen.add((scope, field))
            rows.append(dict(scope=scope, field=field))
        empty = [s for s in self.scopes if not any(r["scope"] == s for r in rows)]
        if empty:
            raise HTTPException(422, f"Every scope needs at least one required field: {', '.join(empty)} has none.")
        before = {(r["scope"], r["field"]) for r in self.config_rows()}
        after = {(r["scope"], r["field"]) for r in rows}
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=["scope", "field", "source"], lineterminator="\n")
        w.writeheader()
        for r in rows:
            src = CONFIG_LABEL if (r["scope"], r["field"]) in before else f"Edited in the app by {user['id']} ({user['role']})"
            w.writerow(dict(r, source=src))
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(buf.getvalue(), encoding="utf-8")
        self.db.audit(user, "uc4_edit_required_fields", "uc4_config", "required_fields",
                      dict(added=sorted(map(list, after - before)), removed=sorted(map(list, before - after)),
                           comment=body.comment))
        return self.config_view()

    # ---------------------------------------------------------------- requests
    def _new_rows(self) -> dict[str, dict]:
        return {r["id"]: r for r in self.db.query("SELECT * FROM uc4_request ORDER BY created_at")}

    def list(self, scope: str | None = None, status: str | None = None, complete: str | None = None) -> dict:
        req = self.required()
        out = []
        for r in self.requests.values():
            n = int(r["fields_missing_count"])
            out.append(dict(request_id=r["request_id"], partner_id=r["partner_id"],
                            partner_name=self.partners.get(r["partner_id"], {}).get("partner_name"),
                            received_at=r["received_at"], channel=r["channel"], country=r["country"], scope=r["scope"],
                            attachments=int(r["attachments"]), fields_missing_count=n,
                            completeness_pct=float(r["completeness_pct"]), status=r["status"], origin="dataset"))
        for r in self._new_rows().values():
            missing = [f for f in req.get(r["scope"], []) if f not in json.loads(r["provided"])]
            out.append(dict(request_id=r["id"], partner_id=r["partner_id"],
                            partner_name=self.partners.get(r["partner_id"], {}).get("partner_name"),
                            received_at=r["created_at"], channel=r["channel"], country=r["country"], scope=r["scope"],
                            attachments=r["attachments"], fields_missing_count=len(missing), completeness_pct=None,
                            status="New (simulated portal)", origin="simulated portal form"))
        if scope:
            out = [x for x in out if x["scope"] == scope]
        if status:
            out = [x for x in out if x["status"] == status]
        if complete in ("yes", "no"):
            out = [x for x in out if (x["fields_missing_count"] == 0) == (complete == "yes")]
        return dict(rows=out, total=len(out), label=SYNTHETIC, scopes=self.scopes,
                    statuses=sorted({x["status"] for x in out}))

    def create(self, user: dict, body: NewRequestIn) -> dict:
        if body.partner_id not in self.partners:
            raise HTTPException(422, f"Unknown partner {body.partner_id!r} (ptl_partner).")
        if body.scope not in self.scopes:
            raise HTTPException(422, f"Unknown scope {body.scope!r}; scopes in ptl_request: {', '.join(self.scopes)}")
        if body.channel not in CHANNELS:
            raise HTTPException(422, f"Channel must be one of {', '.join(CHANNELS)} (as in ptl_request).")
        if body.attachments < 0:
            raise HTTPException(422, "Attachments count cannot be negative.")
        req = self.required()[body.scope]
        unknown = [f for f in body.provided if f not in req]
        if unknown:
            raise HTTPException(422, f"Not a required field for {body.scope}: {', '.join(unknown)}")
        n = self.db.query("SELECT COUNT(*) AS n FROM uc4_request")[0]["n"] + 1
        rid = f"NEW-{n:04d}"
        self.db.execute("INSERT INTO uc4_request VALUES (?,?,?,?,?,?,?,?,?)",
                        (rid, _now(), user["id"], body.partner_id, body.country.strip() or self.partners[body.partner_id]["country"],
                         body.scope, body.channel, body.attachments, json.dumps(body.provided)))
        self.db.audit(user, "uc4_new_request", "partner_request", rid, body.model_dump())
        t = self.triage(rid)
        if not t["complete"]:
            self.ask_review(user, rid, len(t["missing"]))
        return t

    def ask_review(self, frm: dict | None, rid: str, missing: int):
        if self.notifier is not None:
            self.notifier.send(frm, "reply_review", rid, f"Reply to {rid} is waiting for your review",
                               f"The partner request is missing {missing} field(s); the reply lists them.",
                               "uc4-triage", to_role=REPLY_APPROVER)

    def triage(self, rid: str) -> dict:
        t0 = time.perf_counter()
        req = self.required()
        new = self._new_rows().get(rid)
        if rid in self.requests:
            r = self.requests[rid]
            required = req.get(r["scope"], [])
            recorded = self.missing_rows.get(rid, [])
            missing = [f for f in recorded if f in required]
            not_in_list = [f for f in recorded if f not in required]
            base = dict(request_id=rid, origin="dataset", partner_id=r["partner_id"], received_at=r["received_at"],
                        channel=r["channel"], country=r["country"], scope=r["scope"], attachments=int(r["attachments"]),
                        status=r["status"], handled_by=r["handled_by"],
                        missing_source="ptl_request_missing_field (the dataset records which fields were missing on arrival)",
                        dataset=dict(fields_missing_count=int(r["fields_missing_count"]),
                                     completeness_pct=float(r["completeness_pct"]),
                                     first_response_hours=_num(r["first_response_hours"]),
                                     info_request_cycles=int(r["info_request_cycles"]), days_to_quote=_num(r["days_to_quote"])))
        elif new:
            required = req.get(new["scope"], [])
            provided = json.loads(new["provided"])
            missing = [f for f in required if f not in provided]
            not_in_list = []
            base = dict(request_id=rid, origin="simulated portal form", partner_id=new["partner_id"],
                        received_at=new["created_at"], channel=new["channel"], country=new["country"], scope=new["scope"],
                        attachments=new["attachments"], status="New (simulated portal)", handled_by=None,
                        missing_source="required fields not ticked on the simulated portal form", dataset=None,
                        provided=provided)
        else:
            raise HTTPException(404, f"Unknown request {rid!r}")
        present = [f for f in required if f not in missing]
        score = round(100 * len(present) / len(required), 1) if required else None
        d = base["dataset"]
        repro = None
        if d is not None:
            ok = score is not None and abs(score - d["completeness_pct"]) < 0.05
            repro = dict(reproduced=ok, app_pct=score, dataset_pct=d["completeness_pct"], reason="" if ok else (
                f"The scope's required list has {len(required)} fields; the dataset's {d['completeness_pct']}% with "
                f"{d['fields_missing_count']} missing fits a list of 10 fields (100 - 10 x missing). The list is not padded "
                "to force a match (Beta's list not supplied)."))
        complete = not missing
        partner = self.partners.get(base["partner_id"], {})
        reply = self.draft_reply(rid, partner.get("partner_name", base["partner_id"]), base["scope"], missing)
        replies = self.db.query("SELECT * FROM uc4_reply WHERE request_id = ? ORDER BY id", (rid,))
        routes = self.db.query("SELECT * FROM uc4_route WHERE request_id = ? ORDER BY id", (rid,))
        return dict(base, partner=partner, required=required, missing=missing, present=present,
                    missing_not_in_required_list=not_in_list, completeness_pct=score, complete=complete,
                    reproduction=repro, draft_reply=reply, reply_note=REPLY_NOTE, replies=replies,
                    route_proposal=self.route_rule(base["scope"]) if complete else None, routes=routes,
                    attachments_note=ATTACHMENTS_NOTE, label=SYNTHETIC, config_label=CONFIG_LABEL,
                    triage_ms=round((time.perf_counter() - t0) * 1000, 2))

    @staticmethod
    def draft_reply(rid: str, partner_name: str, scope: str, missing: list[str]) -> dict:
        if not missing:
            return dict(needed=False, text="", fields=[])
        lines = "\n".join(f"- {f}" for f in missing)
        text = (f"Dear {partner_name},\n\nThank you for your request {rid} ({scope}). To prepare the quotation we still "
                f"need the following:\n{lines}\n\nPlease send these and we will continue straight away.\n\n"
                "Beta Industrial partner desk")
        return dict(needed=True, text=text, fields=list(missing), language="English")

    def approve_reply(self, user: dict, rid: str) -> dict:
        t = self.triage(rid)
        if not t["draft_reply"]["needed"]:
            raise HTTPException(409, f"{rid} is complete: there is nothing to ask the partner.")
        now = _now()
        self.db.execute("INSERT INTO uc4_reply (request_id, text, missing, status, approved_by, approved_role, approved_at) "
                        "VALUES (?,?,?,?,?,?,?)", (rid, t["draft_reply"]["text"], json.dumps(t["missing"]),
                                                   "Sent (simulated: no email sent)", user["id"], user["role"], now))
        self.db.audit(user, "uc4_approve_reply", "partner_request", rid,
                      dict(missing=t["missing"], sent="simulated: no email sent", at=now))
        if self.notifier is not None:
            self.notifier.send(user, "approved", rid, f"Reply to {rid} was approved by {user['name']}",
                               f"Reviewed and approved by {user['name']} ({user['role']}); the reply is sent.",
                               "uc4-triage", to_role=REPLY_DESK)
        return self.triage(rid)

    def decline_reply(self, user: dict, rid: str, comment: str) -> dict:
        t = self.triage(rid)
        if not t["draft_reply"]["needed"]:
            raise HTTPException(409, f"{rid} is complete: there is no reply to decline.")
        comment = (comment or "").strip()
        if not comment:
            raise HTTPException(422, "Say why the reply is declined.")
        now = _now()
        self.db.execute("INSERT INTO uc4_reply (request_id, text, missing, status, approved_by, approved_role, approved_at) "
                        "VALUES (?,?,?,?,?,?,?)", (rid, comment, json.dumps(t["missing"]), "Declined", user["id"], user["role"], now))
        self.db.audit(user, "uc4_decline_reply", "partner_request", rid, dict(comment=comment, at=now))
        if self.notifier is not None:
            self.notifier.send(user, "rejected", rid, f"Reply to {rid} was declined by {user['name']}",
                               f"Reviewed by {user['name']} ({user['role']}): {comment}", "uc4-triage", to_role=REPLY_DESK)
        return self.triage(rid)

    def route_rule(self, scope: str) -> dict | None:
        r = self.routing.get(scope)
        return None if r is None else dict(r, label="demo rule")

    def route(self, user: dict, rid: str) -> dict:
        t = self.triage(rid)
        if not t["complete"]:
            raise HTTPException(409, f"{rid} is missing {', '.join(t['missing'])}: ask the partner first (approve the draft reply).")
        p = t["route_proposal"]
        if p is None:
            raise HTTPException(409, f"No routing rule for scope {t['scope']!r} in uc4_routing.csv.")
        now = _now()
        self.db.execute("INSERT INTO uc4_route (request_id, use_case, screen, owner, rule, routed_by, routed_role, routed_at) "
                        "VALUES (?,?,?,?,?,?,?,?)", (rid, p["use_case"], p["screen"], p["owner"], p["rule"], user["id"],
                                                     user["role"], now))
        self.db.audit(user, "uc4_route_request", "partner_request", rid,
                      dict(use_case=p["use_case"], owner=p["owner"], rule="demo rule"))
        return self.triage(rid)

    # ---------------------------------------------------------------- checks and metrics
    def completeness_check(self) -> dict:
        req = self.required()
        set_equal = count_equal = 0
        mismatches: dict[str, list[str]] = {}
        for rid, r in self.requests.items():
            t = self.triage(rid)
            rows = sorted(self.missing_rows.get(rid, []))
            set_equal += sorted(t["missing"] + t["missing_not_in_required_list"]) == rows
            count_equal += int(r["fields_missing_count"]) == len(rows)
            if not t["reproduction"]["reproduced"]:
                mismatches.setdefault(r["scope"], []).append(rid)
        n = len(self.requests)
        return dict(requests=n, missing_set_equals_rows=set_equal, count_equals_rows=count_equal,
                    completeness_reproduced=n - sum(map(len, mismatches.values())),
                    not_reproduced={s: dict(requests=ids, count=len(ids), required_fields=len(req.get(s, [])),
                                            reason=f"{len(req.get(s, []))} required fields derived for {s}; the dataset's "
                                                   "completeness_pct fits 10 fields (100 - 10 x missing) for every scope")
                                    for s, ids in mismatches.items()},
                    note="The missing set of a dataset request is read from ptl_request_missing_field, and the required "
                         "lists are derived from the same table, so the set check is circular by construction; it shows "
                         "that nothing is lost or added. The config is not tuned to force completeness_pct.",
                    label=SYNTHETIC)

    def metrics(self) -> dict:
        rows = list(self.requests.values())

        def med(xs):
            xs = [x for x in xs if x is not None]
            return round(statistics.median(xs), 2) if xs else None

        def mean(xs):
            xs = [x for x in xs if x is not None]
            return round(statistics.fmean(xs), 2) if xs else None

        def block(rs):
            return dict(requests=len(rs), incomplete_on_arrival=sum(int(r["fields_missing_count"]) > 0 for r in rs),
                        median_first_reply_hours=med([_num(r["first_response_hours"]) for r in rs]),
                        mean_info_cycles=mean([float(r["info_request_cycles"]) for r in rs]),
                        median_days_to_quote=med([_num(r["days_to_quote"]) for r in rs]),
                        days_to_quote_blank=sum(r["days_to_quote"] == "" for r in rs))
        by_scope = {s: block([r for r in rows if r["scope"] == s]) for s in self.scopes}
        months = sorted({r["received_at"][:7] for r in rows})
        by_month = [dict(month=m, **block([r for r in rows if r["received_at"][:7] == m])) for m in months]
        cycles: dict[str, int] = {}
        for r in rows:
            cycles[r["info_request_cycles"]] = cycles.get(r["info_request_cycles"], 0) + 1
        fields: dict[str, int] = {}
        for fs in self.missing_rows.values():
            for f in fs:
                fields[f] = fields.get(f, 0) + 1
        top = sorted(fields.items(), key=lambda x: (-x[1], x[0]))
        overall = block(rows)
        overall["incomplete_share_pct"] = round(100 * overall["incomplete_on_arrival"] / len(rows), 1)
        return dict(overall=overall, by_scope=by_scope, by_month=by_month,
                    info_cycles_distribution=dict(sorted(cycles.items(), key=lambda x: int(x[0]))),
                    most_missing_fields=[dict(field=f, times=n) for f, n in top], label=METRICS_LABEL,
                    data_label=SYNTHETIC,
                    brd_story="BRD UC4: 48% of 330 arrived incomplete, median first reply 21 hours, median 7.1 days to quote")

    def reset(self):
        with self.db._lock:
            for t in RUN_TABLES:
                self.db.conn.execute(f"DELETE FROM {t}")
            self.db.conn.commit()
        if self.config_path.exists():
            self.config_path.unlink()


def router(service: Uc4Service, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc4")

    @r.get("/partners")
    def partners():
        return dict(rows=list(service.partners.values()), label=SYNTHETIC)

    @r.get("/requests")
    def requests(scope: str | None = None, status: str | None = None, complete: str | None = None):
        return service.list(scope, status, complete)

    @r.post("/requests")
    def create(body: NewRequestIn, user: dict = Depends(current_user)):
        return service.create(user, body)

    @r.get("/requests/{rid}")
    def triage(rid: str):
        return service.triage(rid)

    @r.post("/requests/{rid}/reply/approve")
    def approve(rid: str, user: dict = Depends(current_user)):
        return service.approve_reply(user, rid)

    @r.post("/requests/{rid}/reply/decline")
    def decline(rid: str, body: DeclineIn, user: dict = Depends(current_user)):
        return service.decline_reply(user, rid, body.comment)

    @r.post("/requests/{rid}/route")
    def route(rid: str, user: dict = Depends(current_user)):
        return service.route(user, rid)

    @r.get("/required-fields")
    def config():
        return service.config_view()

    @r.put("/required-fields")
    def save_config(body: ConfigIn, user: dict = Depends(current_user)):
        return service.save_config(user, body)

    @r.get("/completeness-check")
    def check():
        return service.completeness_check()

    @r.get("/metrics")
    def metrics():
        return service.metrics()

    return r
