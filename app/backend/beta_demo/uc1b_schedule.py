"""UC1B schedule mode (FR-1B-07 to FR-1B-11).

A consultant schedule (Excel upload, or one of Beta's specimens read from the dataset) becomes a list of lines.
Each line is mapped to a Beta model (sel_model_map, with overrides), checked at the specified size against its
NC limit (and optional velocity / pressure limits) with the reference engine, and, if it fails, given the
smallest size that passes. Every calculation goes through Uc1bService.select_raw / the engine unchanged.
Which performance table may check which Beta model comes from demo_inputs/schedule_model_coverage.csv (INT-08).
"""
from __future__ import annotations

import copy
import io
import json
import re
import time
import uuid
from datetime import datetime, timezone
from xml.sax.saxutils import escape

import openpyxl
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from .db import Database
from .repository import DataRepository
from .sources import CERT
from .uc1b import Uc1bService, _nn

CHECKED = ("passes", "underperforming", "no_size_passes")
STATUS_TEXT = {
    "passes": "Passes at the specified size",
    "underperforming": "Underperforming: smaller than needed, proposal given",
    "no_size_passes": "Underperforming: no size in the data passes",
    "not_checked": "Not checked",
    "error": "Schedule error",
}
DEFAULT_SETTINGS = dict(default_max_nc=None, max_velocity=None, max_pressure=None, type_overrides={},
                        review_factor=2.0, length_step_mm=50, length_cap_factor=4.0)
PDF_DEFERRED = ("PDF schedule import is deferred in this demo (FR-1B-07 is delivered for Excel only). "
                "Save the schedule as Excel (.xlsx) and upload that.")


def _norm(h) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", str(h or "").lower())).strip()


def _type_key(t) -> str:
    return re.sub(r"\s+", " ", str(t or "").strip().upper())


def _num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return None if v != v else float(v)
    m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", ""))
    return float(m.group()) if m else None


def _limit(v):
    """'NR 35-38' -> 38; 35 -> 35 (INT-09: the upper value of the band)."""
    if v is None or (isinstance(v, float) and v != v):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    nums = re.findall(r"\d+", str(v))
    return int(nums[-1]) if nums else None


def _txt(v):
    if v is None or (isinstance(v, float) and v != v):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return s or None


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------- column recognition (FR-1B-07)

# Shown on every UC1B result and export (frontend brief, step 4).
SUBMITTAL_DISCLAIMER = "Not Beta-certified: verify against Beta's Selection Software before any customer submittal."

class ColumnRecogniser:
    def __init__(self, syn):
        self.syn = [(r.field, _norm(r.synonym)) for r in syn.itertuples()]
        self.required = sorted({r.field for r in syn.itertuples() if r.required == "yes"})
        self.fields = list(dict.fromkeys(f for f, _ in self.syn))

    def score(self, heading):
        h = _norm(heading)
        if not h or "cfm" in h.split() or "m3 h" in h or "m3 hr" in h:  # airflow not in L/s: not recognised
            return []
        out = []
        for field, s in self.syn:
            if h == s:
                out.append((1000 + len(s), field, s, "exact"))
            elif re.search(rf"(^| ){re.escape(s)}( |$)", h):
                out.append((len(s), field, s, "contains"))
        return out

    def recognise(self, headings: list) -> dict:
        cands = []
        for i, h in enumerate(headings):
            for sc, field, s, how in self.score(h):
                cands.append((sc, i, field, s, how))
        cands.sort(key=lambda c: (-c[0], c[1]))
        mapping, used = {}, set()
        for sc, i, field, s, how in cands:
            if field in mapping or i in used:
                continue
            mapping[field] = dict(field=field, column=i, heading=_txt(headings[i]), synonym=s, how=how)
            used.add(i)
        unrecognised = [_txt(h) for i, h in enumerate(headings) if _txt(h) and i not in used]
        return dict(mapping=mapping, unrecognised=unrecognised,
                    missing=[f for f in self.required if f not in mapping])

    def read_pdf(self, data: bytes) -> tuple[list[dict], dict]:
        """A PDF schedule with a text layer: each table row is one text line with cells separated by '|' (or tabs).
        The rows become one in-memory sheet and go through the same column recognition as Excel."""
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(data))
        rows, header = [], None
        for page in reader.pages:
            for line in (page.extract_text() or "").splitlines():
                sep = "|" if "|" in line else ("\t" if "\t" in line else None)
                if not sep:
                    continue
                cells = [c.strip() for c in line.split(sep)]
                if header is None:
                    header = cells
                    rows.append(cells)
                elif cells != header:
                    rows.append(cells)
        if not rows:
            raise ValueError("no table rows found in the PDF text layer (a scanned PDF needs OCR)")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "PDF"
        for r in rows:
            ws.append([float(c) if re.fullmatch(r"-?\d+(\.\d+)?", c) else c for c in r])
        buf = io.BytesIO()
        wb.save(buf)
        lines, cols = self.read_workbook(buf.getvalue())
        cols["pages"] = len(reader.pages)
        return lines, cols

    def read_workbook(self, data: bytes) -> tuple[list[dict], dict]:
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        lines, sheets = [], []
        for ws in wb.worksheets:
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            best = None
            for n, r in enumerate(rows[:20], 1):
                rec = self.recognise(r)
                if len(rec["mapping"]) >= 2 and (best is None or len(rec["mapping"]) > len(best[1]["mapping"])):
                    best = (n, rec)
            if best is None:
                sheets.append(dict(sheet=ws.title, header_row=None, mapping=[], unrecognised=[], missing=self.required,
                                   used=False, note="No heading row recognised in the first 20 rows"))
                continue
            hdr, rec = best
            info = dict(sheet=ws.title, header_row=hdr, mapping=list(rec["mapping"].values()),
                        unrecognised=rec["unrecognised"], missing=rec["missing"], used=not rec["missing"])
            sheets.append(info)
            if rec["missing"]:
                continue
            m = {f: c["column"] for f, c in rec["mapping"].items()}
            for rn, r in enumerate(rows[hdr:], hdr + 1):
                get = lambda f: r[m[f]] if f in m and m[f] < len(r) else None  # noqa: E731
                if all(_txt(get(f)) is None for f in ("consultant_type", "specified_size", "airflow_lps")):
                    continue
                lines.append(dict(sheet=ws.title, row=rn, ref=_txt(get("ref")), level=_txt(get("level")) or ws.title,
                                  location=_txt(get("location")), consultant_type=_txt(get("consultant_type")),
                                  specified_size=_txt(get("specified_size")), qty=_num(get("qty")),
                                  airflow_lps=_num(get("airflow_lps")), acoustic_limit=_txt(get("acoustic_limit"))))
        return lines, dict(sheets=sheets, required=self.required)


# ---------------------------------------------------------------------- service

class ScheduleService:
    def __init__(self, repo: DataRepository, db: Database, uc1b: Uc1bService):
        self.repo, self.db, self.u = repo, db, uc1b
        self.engine = uc1b.engine
        self.perf = uc1b.perf
        self.cov = {r.beta_model: r for r in repo.table("schedule_model_coverage").itertuples()}
        mm = repo.table("model_map")
        self.model_map = {_type_key(t): m for t, m in zip(mm.consultant_type, mm.beta_model)}
        self.recogniser = ColumnRecogniser(repo.table("schedule_column_synonyms"))
        self.known_models = set(self.cov) | set(mm.beta_model) | {p for m in mm.beta_model for p in self._components(m)}
        self._memo: dict = {}

    # ------------------------------------------------ sources
    def sources(self) -> dict:
        sel, req = self.repo.table("selection_line"), self.repo.table("request_line")
        return dict(
            specimens=[
                dict(id="specimen3", title="Beta's completed selections (specimen 3)", lines=len(sel),
                     levels=sel.level.value_counts().to_dict(), location=self.repo.location("selection_line"),
                     note="Beta's own answers are shown next to ours and measured on the acceptance panel."),
                dict(id="specimen2", title="Consultant schedule, level 1 (specimen 2)", lines=len(req),
                     location=self.repo.location("request_line"),
                     note="The input use case 1B starts from. It has no NR column: set a project limit."),
            ],
            formats=[dict(format="xlsx", status="supported", message="Excel (.xlsx): headings are recognised even when they differ."),
                     dict(format="pdf", status="supported", message="PDF with a text layer: table rows are read and their headings recognised as for Excel.")],
            column_synonyms=[dict(field=f, synonyms=[s for g, s in self.recogniser.syn if g == f],
                                  required=f in self.recogniser.required) for f in self.recogniser.fields],
            model_coverage=[dict(beta_model=m, family=_nn(r.family), pattern=_nn(r.pattern), size_rule=r.size_rule,
                                 status=r.status, note=r.note) for m, r in self.cov.items()],
        )

    def specimen_inputs(self, name: str, level: str | None = None) -> tuple[list[dict], str]:
        if name == "specimen3":
            s = self.repo.table("selection_line")
            if level:
                s = s[s.level == level]
            lines = []
            for r in s.itertuples():
                resized = bool(r.resized)
                lines.append(dict(sheet=r.level, row=None, ref=r.selection_line_id, level=r.level, location=_txt(r.location),
                                  consultant_type=_txt(r.consultant_type), specified_size=_txt(r.specified_size),
                                  qty=_nn(r.qty), airflow_lps=_nn(r.airflow_lps), acoustic_limit=_txt(r.acoustic_limit),
                                  beta=dict(beta_model=r.beta_model, specified_size=r.specified_size,
                                            final_size=r.proposed_size if resized else r.specified_size,
                                            proposed_size=_nn(r.proposed_size), nc=_nn(r.nc), velocity_ms=_nn(r.velocity_ms),
                                            pressure_drop_pa=_nn(r.pressure_drop_pa), nr_upper=_nn(r.nr_upper),
                                            meets_limit=None if _nn(r.meets_acoustic_limit) is None else bool(r.meets_acoustic_limit),
                                            resized=resized)))
            return lines, "Specimen 3: Beta's completed selections" + (f", level {level}" if level else "")
        if name == "specimen2":
            lines = [dict(sheet="Level 1", row=None, ref=r.request_line_id, level="Level 1", location=_txt(r.location),
                          consultant_type=_txt(r.consultant_type), specified_size=_txt(r.specified_size), qty=_nn(r.qty),
                          airflow_lps=_nn(r.airflow_lps_each), acoustic_limit=None)
                     for r in self.repo.table("request_line").itertuples()]
            return lines, "Specimen 2: consultant schedule, level 1"
        raise KeyError(name)

    # ------------------------------------------------ create / persist
    def create(self, user: dict, source: str, name: str, inputs: list[dict], columns: dict | None) -> dict:
        sid = uuid.uuid4().hex[:10]
        for i, l in enumerate(inputs, 1):
            l["id"], l["seq"] = f"L{i:04d}", i
        doc = dict(id=sid, name=name, source=source, created_at=_now(), created_by=user["name"], columns=columns,
                   settings=copy.deepcopy(DEFAULT_SETTINGS), inputs=inputs, corrections={})
        self._compute(doc)
        self.db.execute("INSERT INTO selection_schedule (id, created_at, user_id, source, name, doc) VALUES (?,?,?,?,?,?)",
                        (sid, doc["created_at"], user["id"], source, name, json.dumps(doc, default=str)))
        self.db.audit(user, "import_schedule", "selection_schedule", sid,
                      dict(source=source, name=name, lines=len(inputs), summary=doc["summary"]))
        return doc

    def get(self, sid: str) -> dict:
        rows = self.db.query("SELECT doc FROM selection_schedule WHERE id = ?", (sid,))
        if not rows:
            raise HTTPException(404, f"Unknown schedule {sid}")
        return json.loads(rows[0]["doc"])

    def _save(self, doc: dict):
        self.db.execute("UPDATE selection_schedule SET doc = ? WHERE id = ?", (json.dumps(doc, default=str), doc["id"]))

    def list(self) -> list[dict]:
        out = []
        for r in self.db.query("SELECT doc FROM selection_schedule ORDER BY rowid DESC"):
            d = json.loads(r["doc"])
            out.append(dict(id=d["id"], name=d["name"], source=d["source"], created_at=d["created_at"],
                            created_by=d["created_by"], lines=len(d["lines"]), summary=d["summary"]))
        return out

    def update_settings(self, user: dict, sid: str, changes: dict) -> dict:
        doc = self.get(sid)
        for t, m in (changes.get("type_overrides") or {}).items():
            if m and m not in self.known_models:
                raise HTTPException(422, f"Unknown Beta model {m!r}. Known: {', '.join(sorted(self.known_models))}")
        if "type_overrides" in changes:
            changes["type_overrides"] = {_type_key(t): m for t, m in (changes["type_overrides"] or {}).items() if m}
        doc["settings"].update(changes)
        self._compute(doc)
        self._save(doc)
        self.db.audit(user, "schedule_settings", "selection_schedule", sid, changes)
        return doc

    def correct_line(self, user: dict, sid: str, lid: str, changes: dict) -> dict:
        doc = self.get(sid)
        inp = next((l for l in doc["inputs"] if l["id"] == lid), None)
        if inp is None:
            raise HTTPException(404, f"Unknown line {lid}")
        if changes.get("beta_model") and changes["beta_model"] not in self.known_models:
            raise HTTPException(422, f"Unknown Beta model {changes['beta_model']!r}")
        note = changes.pop("note", None)
        prev = doc["corrections"].get(lid, {})
        original = dict(prev.get("original", {}))
        for f in changes:
            original.setdefault(f, inp.get(f) if f != "max_nc" else _limit(inp.get("acoustic_limit")))
        fields = dict(prev.get("fields", {}), **changes)
        doc["corrections"][lid] = dict(fields=fields, original=original, by=user["name"], role=user["role"], at=_now(),
                                       note=note if note is not None else prev.get("note"))
        self._compute(doc)
        self._save(doc)
        self.db.audit(user, "correct_schedule_line", "selection_schedule", f"{sid}/{lid}", dict(changes=changes, note=note))
        return doc

    # ------------------------------------------------ evaluation
    @staticmethod
    def _components(model: str) -> list[str]:
        return [p.strip() for p in re.sub(r"\(.*?\)", "", str(model)).split("/") if p.strip()]

    def _compute(self, doc: dict):
        t0 = time.perf_counter()
        st = doc["settings"]
        lines = [self._line(inp, doc["corrections"].get(inp["id"]), st) for inp in doc["inputs"]]
        doc["lines"] = lines
        doc["compute_seconds"] = round(time.perf_counter() - t0, 3)
        doc["summary"] = self._summary(lines)
        doc["acceptance"] = self._acceptance(doc) if doc["source"].startswith("specimen3") else None

    def _line(self, inp: dict, corr: dict | None, st: dict) -> dict:
        fields = (corr or {}).get("fields", {})
        L = {k: v for k, v in inp.items()}
        L.update({k: v for k, v in fields.items() if k in ("specified_size", "airflow_lps", "qty")})
        flags = []

        # mapping (FR-1B-08)
        key = _type_key(L["consultant_type"])
        if fields.get("beta_model"):
            model, how = fields["beta_model"], "override (line)"
        elif key in (st.get("type_overrides") or {}):
            model, how = st["type_overrides"][key], "override (type)"
        elif key in self.model_map:
            model, how = self.model_map[key], "sel_model_map"
        else:
            model, how = None, "none"
        L["beta_model"], L["mapping"] = model, how

        # limits (INT-09)
        line_nc = fields.get("max_nc") if fields.get("max_nc") is not None else _limit(L.get("acoustic_limit"))
        if line_nc is not None:
            L["max_nc"], L["limit_source"] = line_nc, "corrected" if fields.get("max_nc") is not None else "line"
        elif st.get("default_max_nc") is not None:
            L["max_nc"], L["limit_source"] = st["default_max_nc"], "project"
        else:
            L["max_nc"], L["limit_source"] = None, None
        L["corrected"] = dict(by=corr["by"], role=corr["role"], at=corr["at"], note=corr.get("note"),
                              fields=corr["fields"], original=corr["original"]) if corr else None

        res = dict(status=None, check=None, proposal=None, family=None)
        q = L.get("airflow_lps")
        errors = []
        if not L.get("consultant_type"):
            errors.append("outlet type missing")
        if q is None or q <= 0:
            errors.append("airflow missing or not a number")
        if not L.get("specified_size"):
            errors.append("size missing")
        if errors:
            flags.append(dict(code="SCHEDULE_ERROR", severity="error", text="Cannot select: " + "; ".join(errors) + " (FR-1B-10)."))
            res["status"] = "error"
        elif model is None:
            flags.append(dict(code="UNMAPPED", severity="warn",
                              text=f"Outlet type {L['consultant_type']!r} is not in sel_model_map; pick a Beta model (override)."))
            res["status"] = "not_checked"
        else:
            comps = self._components(model)
            covered = [c for c in comps if c in self.cov and self.cov[c].size_rule != "none"]
            for c in comps:
                if c not in covered:
                    why = self.cov[c].note if c in self.cov else "not in schedule_model_coverage.csv"
                    if covered:
                        flags.append(dict(code="PARTLY_CHECKED", severity="info", text=f"{c} not checked: {why}"))
            if not covered:
                c = comps[0] if comps else model
                why = self.cov[c].note if c in self.cov else f"no performance table is linked to {c} (schedule_model_coverage.csv)"
                flags.append(dict(code="NO_DATA", severity="warn", text=f"Not checked: {why}"))
                res["status"] = "not_checked"
            elif L["max_nc"] is None and st.get("max_velocity") is None and st.get("max_pressure") is None:
                flags.append(dict(code="NO_LIMIT", severity="warn",
                                  text="No NC limit on the line and no project limit set: nothing to check against."))
                res["status"] = "not_checked"
            else:
                comp = covered[0]
                cov = self.cov[comp]
                if str(cov.status).startswith("INT"):
                    flags.append(dict(code="INTERPRETATION", severity="info",
                                      text=f"{comp} checked on the {cov.family} table ({cov.pattern}): {cov.status}."))
                key2 = (comp, L["specified_size"], float(q), L["max_nc"], st.get("max_velocity"), st.get("max_pressure"),
                        st.get("review_factor"), st.get("length_step_mm"), st.get("length_cap_factor"))
                if key2 not in self._memo:
                    self._memo[key2] = self._evaluate(cov, L["specified_size"], float(q), L["max_nc"], st)
                ev = copy.deepcopy(self._memo[key2])
                flags += ev.pop("flags")
                res.update(ev)
                res["checked_model"] = comp

        L.update(res)
        if L["status"] in ("underperforming",) and L["proposal"]:
            L["final_size"], L["final_size_verified"] = L["proposal"]["size"], True
        else:
            L["final_size"] = L.get("specified_size")
            L["final_size_verified"] = L["status"] == "passes"
        L["status_text"] = STATUS_TEXT[L["status"]]
        if any(f["code"] in ("SUSPECT_ROW", "IMPLAUSIBLE") for f in flags):
            # the engine's verdict is kept (OQ-M3-1, option 1), but a size resting on implausible values is not verified
            L["final_size_verified"] = False
            L["status_text"] += " (implausible values: engineer review required)"
        L["flags"] = flags
        return L

    def _evaluate(self, cov, size_text: str, q: float, max_nc, st: dict) -> dict:
        fam, pattern, duty = cov.family, cov.pattern, cov.duty
        flags: list[dict] = []
        f = self.perf[(self.perf.family == fam) & (self.perf.deflection_or_pattern == pattern) & (self.perf.duty == duty)]
        m = re.search(r"(\d+(?:\.\d+)?)\s*[xX×*]\s*(\d+(?:\.\d+)?)", size_text or "")
        if not m:
            flags.append(dict(code="SCHEDULE_ERROR", severity="error",
                              text=f"Size {size_text!r} cannot be read as W x H (FR-1B-10)."))
            return dict(status="error", check=None, proposal=None, family=fam, flags=flags)
        a, b = float(m.group(1)), float(m.group(2))
        maxv, maxp = st.get("max_velocity"), st.get("max_pressure")
        calc = None

        if cov.size_rule == "linear":
            widths = {}
            for lab in f["size"].unique():
                w = re.match(r"(\d+)\s*mm", lab)
                if w:
                    widths[lab] = int(w.group(1))
            lab = min(widths, key=lambda k: abs(widths[k] - b)) if widths else None
            if lab is None or abs(widths[lab] - b) > 0.05 * b:
                flags.append(dict(code="SIZE_NOT_IN_DATA", severity="warn",
                                  text=f"Width {b:g} mm is not in the linear grille data ({', '.join(sorted(widths))}); not scaled."))
                return dict(status="not_checked", check=None, proposal=None, family=fam, flags=flags)
            length = int(round(a))
            qm = round(q / (length / 1000.0), 2)
            calc = dict(airflow_per_m=qm, basis=f"{q:g} L/s / {length / 1000:g} m", width_row=lab)
            check = self.u.select_raw(fam, pattern, duty, qm, max_nc, maxv, lab, maxp)
            curve = self.engine.curve(fam, lab, pattern, duty)
            q_used = qm
        else:
            want = f"{int(a)}x{int(b)}"
            lab = next((s for s in f["size"].unique() if want in [p.strip() for p in s.split("/")]), None)
            if lab is None:
                flags.append(dict(code="SIZE_NOT_IN_DATA", severity="warn",
                                  text=f"Size {want} is not in the {fam} data; the engine does not scale untested sizes."))
                return dict(status="not_checked", check=None, proposal=None, family=fam, flags=flags)
            check = self.u.select_raw(fam, pattern, duty, q, max_nc, maxv, lab, maxp)
            curve = self.engine.curve(fam, lab, pattern, duty)
            q_used = q

        top = float(curve.airflow.max())
        if q_used > st["review_factor"] * top:
            flags.append(dict(code="REVIEW", severity="error",
                              text=f"Review the schedule: airflow {q_used:g} {'L/s per m' if calc else 'L/s'} is "
                                   f"{q_used / top:.1f} x the highest tested point ({top:g}) for this size (FR-1B-10, INT-11)."))
        chk = self._summarise(check, size_text)
        if calc:
            chk["calculated"] = calc
        flags += self._value_flags(check, "specified size")

        if check["result"]["meets_limits"]:
            return dict(status="passes", check=chk, proposal=None, family=fam, flags=flags)

        fails = self.u._limits_fail(check["result"], max_nc, maxv, maxp)
        flags.append(dict(code="UNDERPERFORMING", severity="error", text=f"Fails at {size_text}: {'; '.join(fails)}."))
        if cov.size_rule == "linear":
            step, cap = int(st["length_step_mm"]), int(st["length_cap_factor"] * length)
            found = None
            for n in range(length + step, cap + 1, step):
                out, _ = self.engine.at(curve, round(q / (n / 1000.0), 2))
                if not self.u._limits_fail(out, max_nc, maxv, maxp):
                    found = n
                    break
            if found:
                pr = self.u.select_raw(fam, pattern, duty, round(q / (found / 1000.0), 2), max_nc, maxv, lab, maxp)
                prop = self._summarise(pr, f"{found}x{int(b)}")
                prop["how"] = f"shortest length at the same width that passes, {step} mm steps (INT-10)"
                flags += self._value_flags(pr, "proposed size")
                return dict(status="underperforming", check=chk, proposal=prop, family=fam, flags=flags)
            flags.append(dict(code="NO_SIZE_PASSES", severity="error",
                              text=f"No length up to {cap} mm ({st['length_cap_factor']:g} x specified) passes at this width."))
            return dict(status="no_size_passes", check=chk,
                        proposal=dict(size=None, meets_limits=False, how=f"searched up to {cap} mm"), family=fam, flags=flags)
        pr = self.u.select_raw(fam, pattern, duty, q, max_nc, maxv, None, maxp)
        prop = self._summarise(pr, pr["result"]["size"])
        prop["how"] = "smallest catalogue size that passes (engine size search)"
        flags += self._value_flags(pr, "proposed size")
        if pr["result"]["meets_limits"]:
            return dict(status="underperforming", check=chk, proposal=prop, family=fam, flags=flags)
        flags.append(dict(code="NO_SIZE_PASSES", severity="error",
                          text=f"No size in the {fam} data passes; the largest ({pr['result']['size']}) still fails."))
        return dict(status="no_size_passes", check=chk, proposal=prop, family=fam, flags=flags)

    @staticmethod
    def _summarise(sel: dict, size_label) -> dict:
        r = sel["result"]
        vals = {v["field"]: v for v in sel["values"]}
        return dict(size=size_label, data_row=r.get("size"), meets_limits=bool(r.get("meets_limits")), basis=r.get("basis"),
                    nc=r.get("nc"), velocity_ms=r.get("velocity_ms"), total_pressure_pa=r.get("total_pressure_pa"),
                    data_class=(next(iter(vals.values()))["data_class"] if vals else None),
                    points_used=sel["points_used"])

    @staticmethod
    def _value_flags(sel: dict, where: str) -> list[dict]:
        out = []
        for w in sel["warnings"]:
            code = "SUSPECT_ROW" if "suspect row" in w else "IMPLAUSIBLE"
            out.append(dict(code=code, severity="error", text=f"At the {where}: {w}"))
        return out

    # ------------------------------------------------ summary and acceptance
    @staticmethod
    def _summary(lines: list[dict]) -> dict:
        st, fl = {}, {}
        for l in lines:
            st[l["status"]] = st.get(l["status"], 0) + 1
            for f in {f["code"] for f in l["flags"]}:
                fl[f] = fl.get(f, 0) + 1
        return dict(lines=len(lines), by_status=st, by_flag=fl,
                    corrected=sum(1 for l in lines if l["corrected"]))

    def _acceptance(self, doc: dict) -> dict:
        lines = doc["lines"]
        sel = self.repo.table("selection_line")
        k = sel.meets_acoustic_limit.notna()
        rule_agree = int(((sel.nc[k] <= sel.nr_upper[k]) == sel.meets_acoustic_limit[k].astype(bool)).sum())

        def same(a, b):
            return a is not None and b is not None and re.sub(r"\s+", "", str(a)).lower() == re.sub(r"\s+", "", str(b)).lower()

        checked = [l for l in lines if l["status"] in CHECKED and l["beta"]["meets_limit"] is not None]
        dis = [dict(id=l["id"], ref=l["ref"], beta_model=l["beta_model"], size=l["specified_size"], airflow=l["airflow_lps"],
                    max_nc=l["max_nc"], ours=l["status"], our_nc=(l["check"] or {}).get("nc"), beta_nc=l["beta"]["nc"],
                    beta_meets=l["beta"]["meets_limit"])
               for l in checked if (l["status"] == "passes") != l["beta"]["meets_limit"]]
        over = [l for l in lines if l["beta"]["meets_limit"] is False]
        model_same = [l for l in lines if same(l["beta_model"], l["beta"]["beta_model"])]
        ms_checked = [l for l in model_same if l["status"] in CHECKED and l["final_size_verified"]
                      and same(l["final_size"], l["beta"]["final_size"])]
        ms_any = [l for l in model_same if same(l["final_size"], l["beta"]["final_size"])]
        n = len(lines) or 1

        by_model = {}
        for l in lines:
            m = l["beta"]["beta_model"]
            d = by_model.setdefault(m, dict(model=m, lines=0, checked=0, verdict_agree=0, velocity_within_0_05=0, nc_within_1=0,
                                            not_checked_reason=None))
            d["lines"] += 1
            if l["status"] in CHECKED:
                d["checked"] += 1
                c = l["check"]
                if l["beta"]["meets_limit"] is not None and (l["status"] == "passes") == l["beta"]["meets_limit"]:
                    d["verdict_agree"] += 1
                if c and c["velocity_ms"] is not None and l["beta"]["velocity_ms"] is not None \
                        and abs(c["velocity_ms"] - l["beta"]["velocity_ms"]) <= 0.05:
                    d["velocity_within_0_05"] += 1
                if c and c["nc"] is not None and l["beta"]["nc"] is not None and abs(c["nc"] - l["beta"]["nc"]) <= 1:
                    d["nc_within_1"] += 1
            else:
                why = next((f["text"] for f in l["flags"] if f["severity"] != "info"), "")
                d.setdefault("not_checked", {})
                d["not_checked"][why] = d["not_checked"].get(why, 0) + 1
                d["not_checked_reason"] = d["not_checked_reason"] or why

        return dict(
            lines=len(lines),
            limit_rule=dict(lines_with_verdict=int(k.sum()), agree=rule_agree,
                            text="Beta's verdict equals NC <= upper NR value (INT-09)"),
            model=dict(same=len(model_same),
                       note="sel_model_map was learned from specimen 3 itself, so agreement on the model is expected, not proof."),
            same_model_and_size_checked=len(ms_checked),
            same_model_and_size_checked_pct=round(100 * len(ms_checked) / n, 1),
            same_model_and_size_any=len(ms_any),
            same_model_and_size_any_pct=round(100 * len(ms_any) / n, 1),
            any_note="'Any' also counts lines we could not check, where the consultant's size is kept unverified.",
            checked_lines=sum(1 for l in lines if l["status"] in CHECKED),
            verdict=dict(checked=len(checked), agree=len(checked) - len(dis), disagreements=dis),
            over_limit=dict(beta_total=len(over),
                            flagged=sum(1 for l in over if l["status"] in ("underperforming", "no_size_passes")),
                            not_checked=sum(1 for l in over if l["status"] in ("not_checked", "error")),
                            missed=[dict(id=l["id"], ref=l["ref"], beta_model=l["beta_model"], size=l["specified_size"],
                                         our_nc=(l["check"] or {}).get("nc"), beta_nc=l["beta"]["nc"], max_nc=l["max_nc"])
                                    for l in over if l["status"] == "passes"]),
            by_model=sorted(by_model.values(), key=lambda d: -d["lines"]),
            compute_seconds=doc["compute_seconds"],
            brd=("Demo acceptance (BRD UC1B): at least 95% of specimen 3 lines get the same model and size as Beta's; "
                 "all 53 lines over the limit are flagged; one level runs in under a minute."),
        )

    # ------------------------------------------------ exports
    COLS = [("Line", "seq"), ("Ref", "ref"), ("Level", "level"), ("Location", "location"),
            ("Consultant type", "consultant_type"), ("Beta model", "beta_model"), ("Mapping", "mapping"), ("Qty", "qty"),
            ("Airflow (L/s)", "airflow_lps"), ("Specified size", "specified_size"), ("Max NC", "max_nc"),
            ("Limit source", "limit_source"), ("Status", "status_text")]

    def _row(self, l: dict) -> list:
        c, p = l.get("check") or {}, l.get("proposal") or {}
        row = [l.get(k) for _, k in self.COLS]
        row += [c.get("nc"), c.get("velocity_ms"), c.get("total_pressure_pa"), c.get("basis"),
                CERT.get(c.get("data_class"), c.get("data_class")) if c else None,
                p.get("size"), p.get("nc"), p.get("basis"), l["final_size"], "yes" if l["final_size_verified"] else "NO",
                "; ".join(f"{f['code']}: {f['text']}" for f in l["flags"]),
                (l["corrected"] or {}).get("by"), (l["corrected"] or {}).get("note")]
        if l.get("beta"):
            b = l["beta"]
            row += [b["beta_model"], b["final_size"], b["nc"], b["meets_limit"]]
        return row

    def _head(self, doc) -> list[str]:
        h = [c for c, _ in self.COLS] + ["NC", "Velocity (m/s)", "Total pressure (Pa)", "Basis", "Data class",
                                          "Proposed size", "Proposed NC", "Proposed basis", "Final size", "Final size verified",
                                          "Flags", "Corrected by", "Correction note"]
        if doc["lines"] and doc["lines"][0].get("beta"):
            h += ["Beta model (specimen)", "Beta final size", "Beta NC", "Beta meets limit"]
        return h

    def notes(self, doc) -> list[str]:
        return [
            SUBMITTAL_DISCLAIMER,
            f"Schedule: {doc['name']} (source: {doc['source']}); created {doc['created_at']} by {doc['created_by']}.",
            "DRAFT selection for review: computed by Intertec's demo with the method Beta described; NOT Beta-certified, "
            "not checked by Beta's Selection Software.",
            "Status 'Passes' means the specified size meets the limits on the data in hand. 'Not checked' lines keep the "
            "consultant's size unverified.",
            "Data class: " + "; ".join(f"{k} = {v}" for k, v in CERT.items() if k in
                                       ("beta_certified", "from_certified", "intertec_derived", "stand_in")),
            "Values computed from tested points (interpolated, extrapolated or estimated) are not Beta-certified themselves.",
            "INT-08: SLRB16 / SLG16 are checked on the linear grille table (0 deg, 12 mm spacing) and SARB on the SAR / SAG "
            "table, to confirm with Beta. SADB, RAD, SLD45 and RLD45 have no performance table yet.",
            "INT-09: NC limit = upper value of the NR band. INT-10: a passing size is kept; a failing line gets the smallest "
            "passing size. INT-11: Review = airflow above 2 x the highest tested point.",
            "OQ-M3-1: rows PF-00360 to PF-00365 (212 L/s grille points) may be data-entry errors; lines using them are "
            "flagged SUSPECT_ROW; verify against the catalogue PDF.",
        ]

    def export_xlsx(self, doc) -> bytes:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Selection"
        ws.append(self._head(doc))
        for l in doc["lines"]:
            ws.append(self._row(l))
        ws.freeze_panes = "A2"
        s = wb.create_sheet("Summary")
        s.append(["Status", "Lines"])
        for k, v in doc["summary"]["by_status"].items():
            s.append([STATUS_TEXT[k], v])
        s.append([])
        s.append(["Flag", "Lines"])
        for k, v in doc["summary"]["by_flag"].items():
            s.append([k, v])
        n = wb.create_sheet("Notes")
        for t in self.notes(doc):
            n.append([t])
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def export_pdf(self, doc) -> bytes:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        buf = io.BytesIO()
        pdf = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm,
                                topMargin=10 * mm, bottomMargin=10 * mm, title=f"Air outlet selection - {doc['name']}")
        ss = getSampleStyleSheet()
        small = ss["BodyText"].clone("small", fontSize=7, leading=8.5)
        cell = ss["BodyText"].clone("cell", fontSize=6, leading=7)
        story = [Paragraph(f"Air outlet selection: {escape(doc['name'])}", ss["Title"]),
                 Paragraph("DRAFT for submittal review. NOT Beta-certified; see notes at the end.", ss["Heading4"]),
                 Paragraph(escape(SUBMITTAL_DISCLAIMER), ss["Heading4"]),
                 Spacer(1, 3 * mm)]
        head = ["Line", "Level", "Location", "Type", "Beta model", "Qty", "L/s", "Specified", "Max NC", "NC",
                "Status", "Final size", "Data class", "Flags"]
        data = [head]
        for l in doc["lines"]:
            c = l.get("check") or {}
            data.append([str(l["seq"]), Paragraph(escape(str(l.get("level") or "")), cell),
                         Paragraph(escape(str(l.get("location") or "")), cell), Paragraph(escape(str(l.get("consultant_type") or "")), cell),
                         Paragraph(escape(str(l.get("beta_model") or "-")), cell), _fmt(l.get("qty")), _fmt(l.get("airflow_lps")),
                         Paragraph(escape(str(l.get("specified_size") or "")), cell), _fmt(l.get("max_nc")), _fmt(c.get("nc")),
                         Paragraph(escape(l["status_text"]), cell),
                         Paragraph(escape(str(l["final_size"] or "")) + ("" if l["final_size_verified"] else " (unverified)"), cell),
                         Paragraph(escape(str(c.get("data_class") or "-")), cell),
                         Paragraph(escape(", ".join(sorted({f["code"] for f in l["flags"]}))), cell)])
        widths = [10, 16, 40, 20, 22, 10, 12, 22, 12, 10, 34, 26, 20, 40]
        t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
        t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 6.5), ("FONTSIZE", (0, 1), (-1, -1), 6),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8edf3")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [t, Spacer(1, 4 * mm), Paragraph("Notes", ss["Heading4"])]
        story += [Paragraph(escape(n), small) for n in self.notes(doc)]
        pdf.build(story)
        return buf.getvalue()


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


# ---------------------------------------------------------------------- API

class SettingsIn(BaseModel):
    default_max_nc: float | None = None
    max_velocity: float | None = None
    max_pressure: float | None = None
    type_overrides: dict[str, str | None] | None = None


class LineIn(BaseModel):
    beta_model: str | None = None
    specified_size: str | None = None
    airflow_lps: float | None = None
    qty: float | None = None
    max_nc: float | None = None
    note: str | None = None


def router(service: ScheduleService, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc1b")

    def view(doc):
        return {k: v for k, v in doc.items() if k != "inputs"}

    @r.get("/schedule-sources")
    def sources():
        return service.sources()

    @r.get("/schedules")
    def list_():
        return service.list()

    @r.post("/schedules/specimen/{name}")
    def specimen(name: str, level: str | None = None, user: dict = Depends(current_user)):
        try:
            inputs, title = service.specimen_inputs(name, level)
        except KeyError:
            raise HTTPException(404, f"Unknown specimen {name!r}")
        if not inputs:
            raise HTTPException(404, f"No lines for level {level!r}")
        return view(service.create(user, name if not level else f"{name}:{level}", title, inputs, None))

    @r.post("/schedules")
    async def upload(file: UploadFile = File(...), user: dict = Depends(current_user)):
        name = file.filename or "schedule"
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in ("xlsx", "xlsm", "pdf"):
            raise HTTPException(415, f"Unsupported file type .{ext}: upload an Excel (.xlsx) or PDF schedule.")
        data = await file.read()
        try:
            lines, columns = (service.recogniser.read_pdf(data) if ext == "pdf"
                              else service.recogniser.read_workbook(data))
        except Exception as e:  # not a readable workbook or PDF
            kind = "PDF" if ext == "pdf" else "Excel"
            raise HTTPException(422, dict(message=f"Cannot read {name} as {kind}: {e}", missing=[], sheets=[]))
        if not lines:
            used = [s for s in columns["sheets"] if s["header_row"]]
            missing = sorted(set(used[0]["missing"])) if used else columns["required"]
            raise HTTPException(422, dict(message="No schedule lines found: the required columns were not recognised.",
                                          missing=missing, sheets=columns["sheets"]))
        return view(service.create(user, "upload", name, lines, columns))

    @r.get("/schedules/{sid}")
    def get(sid: str):
        return view(service.get(sid))

    @r.put("/schedules/{sid}/settings")
    def settings(sid: str, body: SettingsIn, user: dict = Depends(current_user)):
        return view(service.update_settings(user, sid, body.model_dump(exclude_unset=True)))

    @r.put("/schedules/{sid}/lines/{lid}")
    def correct(sid: str, lid: str, body: LineIn, user: dict = Depends(current_user)):
        changes = body.model_dump(exclude_unset=True)
        if not changes:
            raise HTTPException(422, "Nothing to change.")
        return view(service.correct_line(user, sid, lid, changes))

    @r.get("/schedules/{sid}/export.xlsx")
    def export_xlsx(sid: str, user: dict = Depends(current_user)):
        doc = service.get(sid)
        service.db.audit(user, "export_schedule", "selection_schedule", sid, dict(format="xlsx", lines=len(doc["lines"])))
        return Response(service.export_xlsx(doc), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="outlet_selection_{sid}.xlsx"'})

    @r.get("/schedules/{sid}/export.pdf")
    def export_pdf(sid: str, user: dict = Depends(current_user)):
        doc = service.get(sid)
        service.db.audit(user, "export_schedule", "selection_schedule", sid, dict(format="pdf", lines=len(doc["lines"])))
        return Response(service.export_pdf(doc), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="outlet_selection_{sid}.pdf"'})

    return r
