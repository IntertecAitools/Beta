"""Feature status flags and the "not built" endpoints the UI already calls.

docs/feature_status.csv is the single source of truth for what is built. The UI reads it through /api/features and
shows a "Not built yet" banner (NOT-BUILT) or the validation note (BUILT-UNVALIDATED) per screen.

Every screen whose backend does not exist yet still has its endpoints here: they answer 501 "Not built yet".
When a backend is built, replace its stub with the real route and change the CSV flag; the screen needs no change.
PROBES names, per feature, the endpoints a test calls to check that the flag and the backend agree
(tests/test_fe_features.py): a BUILT feature must not answer 501, a NOT-BUILT one must.
"""
from __future__ import annotations

import csv
import os
import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from . import config

FEATURES_CSV = Path(os.environ.get("BETA_FEATURES_CSV", config.REPO_ROOT / "docs" / "feature_status.csv"))
MUST_DOC = config.REPO_ROOT / "docs" / "MUST_TRACEABILITY.md"
COLUMNS = ["feature_id", "name", "status", "validated_on", "note"]
STATUSES = ("BUILT", "BUILT-UNVALIDATED", "NOT-BUILT")
NOT_BUILT_PREFIX = "Not built yet"

# (method, path) per feature. Paths are concrete: "probe" stands in for an id.
PROBES: dict[str, list[tuple[str, str]]] = {
    "DEMO-USERS": [("GET", "/api/users")],
    "AUTH-LOGIN": [("POST", "/api/auth/login")],
    "ADMIN-USERS": [("GET", "/api/admin/users"), ("POST", "/api/admin/users"), ("PUT", "/api/admin/users/probe/role")],
    "INT-DWG": [("GET", "/api/admin/integrations/dwg"), ("POST", "/api/admin/integrations/dwg/test")],
    "INT-OCR": [("GET", "/api/admin/integrations/ocr"), ("POST", "/api/admin/integrations/ocr/test")],
    "INT-ERP": [("GET", "/api/admin/integrations/erp")],
    "UC1A-DXF": [("GET", "/api/uc1a/limits"), ("GET", "/api/uc1a/batches")],
    "UC1A-DWG": [("GET", "/api/admin/integrations/dwg")],
    "UC1A-PDF": [("GET", "/api/uc1a/files/probe/text-layer")],
    "UC1B-GRILLES": [("GET", "/api/uc1b/screens"), ("GET", "/api/uc1b/reference-runs")],
    "UC1B-OTHERS": [("GET", "/api/uc1b/screens")],
    "UC1B-SCHED-XLSX": [("GET", "/api/uc1b/schedule-sources"), ("GET", "/api/uc1b/schedules")],
    "UC1B-SCHED-PDF": [("GET", "/api/uc1b/pdf-imports"), ("POST", "/api/uc1b/pdf-imports"),
                       ("GET", "/api/uc1b/pdf-imports/probe"), ("POST", "/api/uc1b/pdf-imports/probe/columns")],
    "VERIFY-QUEUE": [("GET", "/api/verify-queue"), ("POST", "/api/verify-queue/probe/confirm"),
                     ("POST", "/api/verify-queue/bulk-confirm")],
    "UC2-SCH": [("GET", "/api/uc2/sch?project=SP-01")],
    "UC2-DRILL": [("GET", "/api/uc2/sch?project=SP-01")],
    "UC2-DRILL-RULES": [("GET", "/api/uc2/drill/probe")],
    "UC2-FLOOR-RULES": [("GET", "/api/uc2/floor-rules"), ("PUT", "/api/uc2/floor-rules")],
    "UC2-HVAC": [("GET", "/api/uc2/hvac-schedule"), ("GET", "/api/uc2/hvac-schedule.xlsx")],
    "HANDOFF": [("GET", "/api/handoff/mappings"), ("POST", "/api/handoff/mappings/probe/confirm")],
    "UC3-COSTING": [("GET", "/api/uc3/sp01"), ("GET", "/api/uc3/settings")],
    "UC3-RULES": [("GET", "/api/uc3/costing-rules"), ("GET", "/api/uc3/costing-rules/versions"),
                  ("POST", "/api/uc3/costing-rules")],
    "UC3-RATIOS": [("GET", "/api/uc3/ratios"), ("PUT", "/api/uc3/ratios")],
    "UC3-APPROVAL": [("GET", "/api/uc3/scenarios"), ("GET", "/api/uc3/quotes")],
    "UC3-ERP-POSTING": [("GET", "/api/uc3/quotes/probe/erp-status"), ("POST", "/api/uc3/quotes/probe/erp-retry")],
    "HVAC-PRICING": [("GET", "/api/uc3/hvac-pricing/probe")],
    "AUDIT": [("GET", "/api/audit")],
    "BUILD-STATUS": [("GET", "/api/features"), ("GET", "/api/build-status")],
    "DEMO-RESET": [("POST", "/api/admin/reset-demo")],
    "UC4-TRIAGE": [("GET", "/api/uc4/requests"), ("GET", "/api/uc4/requests/PRQ00001"), ("GET", "/api/uc4/required-fields")],
    "UC4-METRICS": [("GET", "/api/uc4/metrics")],
    "UC4-ATTACHMENTS": [("POST", "/api/uc4/requests/probe/attachments/extract")],
    "UC5-ASSISTANT": [("GET", "/api/uc5/bank"), ("GET", "/api/uc5/match?text=stock")],
    "UC5-BENCHMARK": [("POST", "/api/uc5/benchmark")],
    "UC5-HISTORY": [("GET", "/api/uc5/history")],
    "UC5-FREE-TEXT": [("GET", "/api/uc5/chat/status")],
}

# The stubs: (method, route path, feature). Route paths use FastAPI parameters.
STUBS: list[tuple[str, str, str]] = [
    ("POST", "/api/uc4/requests/{rid}/attachments/extract", "UC4-ATTACHMENTS"),
    ("POST", "/api/auth/login", "AUTH-LOGIN"),
    ("GET", "/api/admin/users", "ADMIN-USERS"),
    ("POST", "/api/admin/users", "ADMIN-USERS"),
    ("PUT", "/api/admin/users/{uid}/role", "ADMIN-USERS"),
    ("GET", "/api/admin/integrations/dwg", "INT-DWG"),
    ("PUT", "/api/admin/integrations/dwg", "INT-DWG"),
    ("POST", "/api/admin/integrations/dwg/test", "INT-DWG"),
    ("GET", "/api/admin/integrations/ocr", "INT-OCR"),
    ("PUT", "/api/admin/integrations/ocr", "INT-OCR"),
    ("POST", "/api/admin/integrations/ocr/test", "INT-OCR"),
    ("GET", "/api/uc1a/files/{fid}/text-layer", "UC1A-PDF"),
    ("GET", "/api/uc1b/pdf-imports", "UC1B-SCHED-PDF"),
    ("POST", "/api/uc1b/pdf-imports", "UC1B-SCHED-PDF"),
    ("GET", "/api/uc1b/pdf-imports/{iid}", "UC1B-SCHED-PDF"),
    ("POST", "/api/uc1b/pdf-imports/{iid}/columns", "UC1B-SCHED-PDF"),
    ("GET", "/api/verify-queue", "VERIFY-QUEUE"),
    ("POST", "/api/verify-queue/bulk-confirm", "VERIFY-QUEUE"),
    ("POST", "/api/verify-queue/{item_id}/confirm", "VERIFY-QUEUE"),
    ("GET", "/api/uc2/drill/{column}", "UC2-DRILL-RULES"),
    ("GET", "/api/uc2/hvac-schedule", "UC2-HVAC"),
    ("GET", "/api/uc2/hvac-schedule.xlsx", "UC2-HVAC"),
    ("GET", "/api/handoff/mappings", "HANDOFF"),
    ("POST", "/api/handoff/mappings/{mid}/confirm", "HANDOFF"),
    ("GET", "/api/uc3/costing-rules", "UC3-RULES"),
    ("GET", "/api/uc3/costing-rules/versions", "UC3-RULES"),
    ("POST", "/api/uc3/costing-rules", "UC3-RULES"),
    ("GET", "/api/uc3/ratios", "UC3-RATIOS"),
    ("PUT", "/api/uc3/ratios", "UC3-RATIOS"),
]


def read_features(path: Path | None = None) -> list[dict]:
    path = Path(path or FEATURES_CSV)
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: columns must be {COLUMNS}, found {reader.fieldnames}")
        rows = [dict(r) for r in reader]
    seen: set[str] = set()
    for r in rows:
        if r["status"] not in STATUSES:
            raise ValueError(f"{path.name}: {r['feature_id']} has status {r['status']!r}; allowed: {', '.join(STATUSES)}")
        if r["feature_id"] in seen:
            raise ValueError(f"{path.name}: duplicate feature_id {r['feature_id']}")
        seen.add(r["feature_id"])
    return rows


def must_totals(path: Path | None = None) -> dict:
    """Counts per status in the Must table of docs/MUST_TRACEABILITY.md (rows starting '| FR-')."""
    text = Path(path or MUST_DOC).read_text(encoding="utf-8")
    counts: dict[str, int] = {}
    for line in text.splitlines():
        m = re.match(r"\|\s*FR-[0-9A-B]+-\d+\s*\|[^|]*\|\s*([A-Z][A-Z \-]*?)(?:\s*\([^|]*\))?\s*\|", line)
        if m:
            counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    return dict(source="docs/MUST_TRACEABILITY.md", total=sum(counts.values()), by_status=counts)


# How each feature relates to the Must rows of docs/MUST_TRACEABILITY.md (41 rows):
#   covers: the feature implements those rows; its status follows the weakest of them (D-61):
#           all MET -> BUILT; any MET-DEMO or PARTIAL -> BUILT-UNVALIDATED; any NOT MET or OUT OF SCOPE -> NOT-BUILT.
#   gap:    the feature is the unbuilt part of those rows; it must be NOT-BUILT and none of the rows may be MET or
#           MET-DEMO (a fully met row has no unbuilt part).
#   none:   no Must row (a Should, a demo tool, or the platform itself); the reason is given.
MUST_LINKS: dict[str, tuple[str, list[str], str]] = {
    "DEMO-USERS": ("none", [], "Demo substitute for login; FR-1B-12 itself is the AUTH-LOGIN gap."),
    "AUTH-LOGIN": ("gap", ["FR-1B-12"], ""),
    "ADMIN-USERS": ("gap", ["FR-1B-12"], ""),
    "INT-DWG": ("gap", ["FR-1A-01"], ""),
    "INT-OCR": ("gap", ["FR-1A-01", "FR-1B-07"], ""),
    "INT-ERP": ("covers", ["FR-3-08"], "Odoo connection status; the key is never shown."),
    "UC1A-DXF": ("covers", ["FR-1A-03", "FR-1A-04", "FR-1A-05", "FR-1A-06", "FR-1A-07", "FR-1A-10"], ""),
    "UC1A-DWG": ("gap", ["FR-1A-01"], ""),
    "UC1A-PDF": ("gap", ["FR-1A-01"], ""),
    "UC1B-GRILLES": ("covers", ["FR-1B-02", "FR-1B-04", "FR-1B-05", "FR-1B-06"], ""),
    "UC1B-OTHERS": ("covers", ["FR-1B-03"], ""),
    "UC1B-SCHED-XLSX": ("covers", ["FR-1B-07", "FR-1B-08", "FR-1B-09", "FR-1B-11"], ""),
    "UC1B-SCHED-PDF": ("gap", ["FR-1B-07"], ""),
    "VERIFY-QUEUE": ("gap", ["FR-1A-01", "FR-1B-07"], ""),
    "UC2-SCH": ("covers", ["FR-2-02", "FR-2-03", "FR-2-04"], ""),
    "UC2-DRILL": ("covers", ["FR-2-05"], ""),
    "UC2-DRILL-RULES": ("gap", ["FR-2-05"], ""),
    "UC2-FLOOR-RULES": ("covers", ["FR-2-01"], ""),
    "UC2-HVAC": ("gap", ["FR-2-07"], ""),
    "HANDOFF": ("none", [], "No Must row: the UC1A-to-UC2 path for Saffron Heights was cut (D-50)."),
    "UC3-COSTING": ("covers", ["FR-3-01", "FR-3-02", "FR-3-04"], ""),
    "UC3-RULES": ("gap", ["FR-3-02"], ""),
    "UC3-RATIOS": ("gap", ["FR-3-03"], ""),
    "UC3-APPROVAL": ("covers", ["FR-3-06"], ""),
    "UC3-ERP-POSTING": ("covers", ["FR-3-08"], "Approved quotation posted to Odoo (sale.order) over XML-RPC."),
    "HVAC-PRICING": ("none", [], "FR-3-09 is a Should."),
    "AUDIT": ("none", [], "The audit trail is the platform's own; FR-3-06's audit part is covered by UC3-APPROVAL."),
    "BUILD-STATUS": ("none", [], "A page of this demo, not a BRD requirement."),
    "DEMO-RESET": ("none", [], "A demo tool, not a BRD requirement."),
    "UC4-TRIAGE": ("covers", ["FR-4-01", "FR-4-03", "FR-4-04", "FR-4-05"], ""),
    "UC4-METRICS": ("covers", ["FR-4-06"], ""),
    "UC4-ATTACHMENTS": ("gap", ["FR-4-02"], ""),
    "UC5-ASSISTANT": ("covers", ["FR-5-01", "FR-5-02", "FR-5-03"], ""),
    "UC5-BENCHMARK": ("covers", ["FR-5-04"], ""),
    "UC5-HISTORY": ("none", [], "A page showing the simulated history; no Must row."),
    "UC5-FREE-TEXT": ("covers", ["FR-5-01"], "Chat: Claude on Amazon Bedrock; read-only SQL on the data platform (Trino) with the role rules; cited sources."),
}
_RANK = {"MET": 0, "MET-DEMO": 1, "PARTIAL": 1, "NOT MET": 2, "OUT OF SCOPE": 2}
_FROM_RANK = {0: "BUILT", 1: "BUILT-UNVALIDATED", 2: "NOT-BUILT"}


def must_statuses(path: Path | None = None) -> dict[str, str]:
    """FR id -> status word, from the Must table of docs/MUST_TRACEABILITY.md ("MET (grilles)" reads as MET)."""
    text = Path(path or MUST_DOC).read_text(encoding="utf-8")
    out = {}
    for line in text.splitlines():
        m = re.match(r"\|\s*(FR-[0-9A-B]+-\d+)\s*\|[^|]*\|\s*([A-Z][A-Z \-]*?)(?:\s*\([^|]*\))?\s*\|", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def must_disagreements(rows: list[dict] | None = None, must: dict[str, str] | None = None) -> list[str]:
    """Every place where docs/feature_status.csv and docs/MUST_TRACEABILITY.md disagree (MUST_LINKS rules)."""
    rows = rows if rows is not None else read_features()
    must = must if must is not None else must_statuses()
    problems = []
    for r in rows:
        fid, status = r["feature_id"], r["status"]
        if fid not in MUST_LINKS:
            problems.append(f"{fid}: no MUST_LINKS entry")
            continue
        kind, frs, _ = MUST_LINKS[fid]
        named = ", ".join(f"{fr} {must.get(fr, '?')}" for fr in frs)
        if kind == "covers":
            want = _FROM_RANK[max(_RANK[must[fr]] for fr in frs)]
            if status != want:
                problems.append(f"{fid} is {status} in the CSV but its Must rows ({named}) give {want}")
        elif kind == "gap":
            if status != "NOT-BUILT":
                problems.append(f"{fid} is {status} in the CSV but it is the unbuilt part of {named}")
            met = [fr for fr in frs if must[fr] in ("MET", "MET-DEMO")]
            if met:
                problems.append(f"{fid} is the unbuilt part of {', '.join(met)}, which the Must table marks met")
    return problems


def not_built(feature_id: str, features: dict[str, dict]):
    name = features.get(feature_id, {}).get("name", feature_id)
    raise HTTPException(501, f"{NOT_BUILT_PREFIX}: {name} ({feature_id}). See docs/feature_status.csv.")


def router(current_user) -> APIRouter:
    r = APIRouter()

    @r.get("/api/features")
    def features():
        return read_features()

    @r.get("/api/build-status")
    def build_status():
        rows = read_features()
        counts = {s: sum(1 for x in rows if x["status"] == s) for s in STATUSES}
        return dict(features=rows, counts=counts, must=must_totals())

    def make_stub(fid: str):
        def stub(user: dict = Depends(current_user)):
            not_built(fid, {f["feature_id"]: f for f in read_features()})
        stub.__name__ = f"not_built_{fid.lower().replace('-', '_')}"
        return stub

    for method, path, fid in STUBS:
        r.add_api_route(path, make_stub(fid), methods=[method], include_in_schema=False)
    return r
