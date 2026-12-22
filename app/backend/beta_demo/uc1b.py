"""UC1B air outlet selection (single selection).

The reference engine docs/beta/Beta_Stand_In_Pack/stand_in/selection_engine.py is imported unchanged and
does every calculation. This module only (1) maps the screen inputs from selection_screens_fields.csv onto
the engine's inputs, (2) labels every output value with its basis and data class, (3) lists every size
tried and why it was rejected (re-using the engine's own curve() and at()), and (4) flags implausible
values (negative outputs) and data-quality problems without changing any number.
"""
from __future__ import annotations

import importlib.util
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .db import Database
from .repository import DataRepository

STATUS_CLASS = {"Tested": "beta_certified", "Derived": "intertec_derived", "Stand-in": "stand_in"}
CLASS_RANK = ["beta_certified", "intertec_derived", "stand_in"]  # a value is only as good as its weakest point
OUT_META = {
    "velocity_ms": ("Velocity", "m/s"),
    "total_pressure_pa": ("Total pressure", "Pa"),
    "throw_low_m": ("Throw (low)", "m"),
    "throw_mid_m": ("Throw (mid)", "m"),
    "throw_high_m": ("Throw (high)", "m"),
    "nc": ("NC", "NC"),
    "sand_efficiency_pct": ("Sand efficiency", "%"),
    "water_penetration_l_m2_h": ("Water penetration", "L/m2/h"),
}
# screen 4 names that are not their own family in the performance data
GROUP_FAMILY = {"Flow bar (future)": "Flow bar"}


def _nn(v):
    """Missing CSV cells (NaN, pd.NA) -> None."""
    try:
        return None if v is None or pd.isna(v) else v
    except (TypeError, ValueError):  # lists and other non-scalars
        return v


def load_engine_module(path: Path):
    spec = importlib.util.spec_from_file_location("selection_engine", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def models_in(covered: str) -> dict[str, str | None]:
    """'4WSAD (supply), 4WRAD (return)' -> {'4WSAD': 'Supply', '4WRAD': 'Return'};
    'SAR, SAG, RAR, RAG (one tested curve)' -> {'SAR': None, ...} (duty chosen on the screen)."""
    out: dict[str, str | None] = {}
    for part in str(covered).split(","):
        m = re.match(r"\s*([A-Z0-9][A-Z0-9\-]*)\s*(?:\(([^)]*)\))?", part)
        if m:
            note = (m.group(2) or "").lower()
            duty = "Supply" if note == "supply" else "Return" if note == "return" else None
            out[m.group(1)] = duty
    return out


class NoData(Exception):
    pass


class Uc1bService:
    def __init__(self, repo: DataRepository, db: Database):
        self.repo, self.db = repo, db
        self.perf = repo.table("performance")
        self.engine_path = repo.file_path("selection_engine")
        self.mod = load_engine_module(self.engine_path)
        self.engine = self.mod.Engine(self.perf)
        self.screens = repo.table("selection_screens_fields")
        self.families = repo.table("performance_families")
        self._suspect = None

    # ---------------- screens
    def screens_view(self) -> dict:
        s = self.screens
        groups_row = s[(s.screen == "3 Product group") & (s.field == "Product group")].iloc[0]
        groups = [g.strip() for g in groups_row.allowed_values.split(";")]
        fam_info = {r.family: r for r in self.families.itertuples()}
        pg, forms = [], {}
        for g in groups:
            fam = GROUP_FAMILY.get(g, g)
            rows = self.perf[self.perf.family == fam]
            info = fam_info.get(fam)
            pg.append(dict(group=g, family=fam, available=len(rows) > 0,
                           data_status={k: int(v) for k, v in rows.data_status.value_counts().items()},
                           data_now=_nn(getattr(info, "data_now", None)), needed_from_beta=_nn(getattr(info, "needed_from_beta", None))))
            fs = s[s.screen == f"4 Selection: {g}"]
            if len(fs):
                forms[g] = dict(
                    inputs=[self._field(r) for r in fs[fs.input_or_output == "Input"].itertuples()],
                    outputs=[self._field(r) for r in fs[fs.input_or_output == "Output"].itertuples()],
                    patterns=sorted(rows.deflection_or_pattern.unique().tolist()),
                    duties=sorted(rows.duty.unique().tolist()),
                    sizes=sorted(rows["size"].unique().tolist(), key=self.mod._area) if len(rows) else [],
                    models_with_data=sorted({m for c in rows.models_covered.unique() for m in models_in(c)}),
                    velocity_basis=sorted(rows.velocity_basis.dropna().unique().tolist()),
                    airflow_unit=sorted(rows.airflow_unit.dropna().unique().tolist()),
                )
        return dict(product_groups=pg, forms=forms,
                    project_fields=[self._field(r) for r in s[s.screen == "1 Project details"].itertuples()],
                    customer_fields=[self._field(r) for r in s[s.screen == "2 Customer details"].itertuples()],
                    method=[dict(step=int(r.step), rule=r.rule, detail=r.detail) for r in self.repo.table("selection_method").itertuples()])

    @staticmethod
    def _field(r) -> dict:
        allowed = [a.strip() for a in str(r.allowed_values).split(";")] if isinstance(r.allowed_values, str) else []
        return dict(field=r.field, unit=_nn(r.unit), allowed=allowed, note=_nn(r.note))

    # ---------------- engine wrapper
    def _points_used(self, c: pd.DataFrame, q: float) -> list[dict]:
        """The tested rows behind a value, mirroring Engine.at()."""
        x = c.airflow.to_numpy()
        if q in set(x):
            rows = c[c.airflow == q].iloc[:1]
        elif x[0] < q < x[-1]:
            i = int((x < q).sum()) - 1
            rows = c.iloc[i:i + 2]
        elif q > x[-1]:
            rows = c.iloc[-2:]
        else:
            rows = c.iloc[:1]
        return [dict(perf_id=r.perf_id, airflow=float(r.airflow), data_status=r.data_status, source=r.source) for r in rows.itertuples()]

    def _limits_fail(self, out: dict, max_nc, max_velocity, max_pressure) -> list[str]:
        # same comparisons as Engine.select (None counts as 0)
        fails = []
        if max_nc is not None and not (out["nc"] or 0) <= max_nc:
            fails.append(f"NC {out['nc']} > max {max_nc}")
        if max_velocity is not None and not (out["velocity_ms"] or 0) <= max_velocity:
            fails.append(f"velocity {out['velocity_ms']} m/s > max {max_velocity}")
        if max_pressure is not None and not (out["total_pressure_pa"] or 0) <= max_pressure:
            fails.append(f"total pressure {out['total_pressure_pa']} Pa > max {max_pressure}")
        return fails

    def select_raw(self, family, pattern, duty, airflow, max_nc=None, max_velocity=None, size=None,
                   max_pressure=None, velocity_label="Velocity") -> dict:
        airflow = float(airflow)
        result = self.engine.select(family, pattern, airflow, duty, max_nc, max_velocity, max_pressure, size)

        f = self.perf[(self.perf.family == family) & (self.perf.deflection_or_pattern == pattern) & (self.perf.duty == duty)]
        sizes = [size] if size else sorted(f["size"].unique(), key=self.mod._area)
        steps, chosen, last_ok = [], None, None
        for sz in sizes:
            c = self.engine.curve(family, sz, pattern, duty)
            if len(c) < 2:
                steps.append(dict(size=sz, status="skipped", reason="fewer than 2 tested points for this size", basis=None))
                continue
            out, basis = self.engine.at(c, airflow)
            fails = self._limits_fail(out, max_nc, max_velocity, max_pressure)
            row = dict(size=sz, basis=basis, nc=out["nc"], velocity_ms=out["velocity_ms"], total_pressure_pa=out["total_pressure_pa"])
            if chosen is None:
                if size:
                    row |= dict(status="checked", reason="size given by the user" + (": fails " + "; ".join(fails) if fails else ": meets all limits"))
                    chosen = sz
                elif not fails:
                    row |= dict(status="chosen", reason="smallest size that meets all limits")
                    chosen = sz
                else:
                    row |= dict(status="fails", reason="; ".join(fails))
                    last_ok = row
            else:
                row |= dict(status="not needed", reason=f"larger than {chosen}, which already meets the limits")
            steps.append(row)
        if chosen is None and last_ok is not None:
            last_ok["status"] = "largest, still fails"
            last_ok["reason"] = "no size meets the limits; " + last_ok["reason"]
        if result.get("size") not in [s["size"] for s in steps if s["status"] in ("chosen", "checked", "largest, still fails")]:
            raise RuntimeError(f"explain() disagrees with the engine for {family} {pattern} {duty} {airflow}")

        points, data_class = [], None
        if result.get("size"):
            c = self.engine.curve(family, result["size"], pattern, duty)
            points = self._points_used(c, airflow)
            classes = {STATUS_CLASS[p["data_status"]] for p in points}
            data_class = max(classes, key=CLASS_RANK.index)
            # only a value read straight from a tested row is certified; anything computed from tested rows is not
            if data_class == "beta_certified" and result.get("basis") != "Tested":
                data_class = "from_certified"

        warnings = self.suspect_warnings(points)
        basis = result.get("basis", "")
        word = basis.split(";")[0].split(" ")[0]
        if word in STATUS_CLASS and word != "Tested":  # exact match on a Derived or Stand-in row
            word = f"Read from {word} row"
        values = []
        for o, (label, unit) in OUT_META.items():
            v = result.get(o)
            if v is None:
                continue
            values.append(dict(field=o, label=velocity_label if o == "velocity_ms" else label, unit=unit, value=v,
                               basis=word, basis_full=basis, data_class=data_class))
            if v < 0:
                warnings.append(f"Implausible: {label.lower()} is negative ({v} {unit}). It comes from {word.lower()} "
                                f"values of a curve whose last points fall; the engine still reports 'meets limits'. "
                                f"Engineer review required; see the data-quality check.")
        return dict(status="ok" if result.get("size") else "no_data", result=result, sizes=steps, values=values,
                    points_used=points, warnings=warnings, inputs=dict(family=family, pattern=pattern, duty=duty, airflow=airflow,
                                                                        max_nc=max_nc, max_velocity=max_velocity, size=size))

    # ---------------- form -> engine inputs
    def select_form(self, p: dict) -> dict:
        group = p.get("group")
        fam = GROUP_FAMILY.get(group, group)
        rows = self.perf[self.perf.family == fam]
        if not len(rows):
            raise NoData(f"No performance data for {group} yet ({self._needed(fam)}).")
        model = p.get("model")
        covered = {}
        for c in rows.models_covered.unique():
            for m, d in models_in(c).items():
                covered[m] = (c, d)
        if group == "Perforated air grilles" and not model:
            model = next(iter(covered))
        if model not in covered:
            raise NoData(f"No performance table for model {model} yet; the data covers {', '.join(sorted(covered))} "
                         f"({self._needed(fam)}).")
        curve_name, model_duty = covered[model]
        mrows = rows[rows.models_covered == curve_name]
        duty = model_duty or p.get("duty") or (mrows.duty.iloc[0] if mrows.duty.nunique() == 1 else None)
        if duty not in set(mrows.duty):
            raise NoData(f"No {str(duty).lower()} performance sheet for {model} yet: only {', '.join(sorted(mrows.duty.unique()))} "
                         f"data is available, and supply and return keep separate sheets (FR-1B-03). Return data is owed by Beta.")
        patterns = sorted(mrows[mrows.duty == duty].deflection_or_pattern.unique())
        calc: list[dict] = []
        airflow = float(p["airflow"])
        size = p.get("size") or None
        max_velocity = p.get("max_velocity")

        if fam == "Grilles and registers":
            pattern = f"{p.get('deflection', '0')} deg"
        elif fam == "Linear grilles":
            length = float(p.get("length") or 0)
            if length <= 0:
                raise ValueError("Length (mm) is needed: linear grille data is per metre of length.")
            q = round(airflow / (length / 1000.0), 2)
            calc.append(dict(field="airflow_per_m", label="Airflow per metre", unit="L/s/m", value=q, basis="Calculated",
                             basis_full=f"airflow {airflow:g} L/s / length {length / 1000:g} m", data_class="calculated"))
            airflow = q
            size = f"{int(p['width'])} mm wide" if p.get("width") else None
            pattern = patterns[0] if len(patterns) == 1 else p.get("pattern")
        elif fam == "Louvers":
            w, h = float(p.get("face_width") or 0), float(p.get("face_height") or 0)
            if w <= 0 or h <= 0:
                raise ValueError("Available face size (width and height, mm) is needed: louver data is per m2 of face.")
            q = round(airflow / (w * h / 1e6), 2)
            calc.append(dict(field="airflow_per_m2", label="Airflow per m2 of face", unit="L/s/m2", value=q, basis="Calculated",
                             basis_full=f"airflow {airflow:g} L/s / face {w:g} x {h:g} mm", data_class="calculated"))
            airflow = q
            size = None
            pattern = patterns[0]
        else:
            pattern = patterns[0] if len(patterns) == 1 else p.get("pattern")

        if pattern not in patterns:
            raise NoData(f"No data for pattern {pattern!r}; available: {', '.join(patterns)}.")
        if size and size not in set(mrows[(mrows.duty == duty) & (mrows.deflection_or_pattern == pattern)]["size"]):
            raise NoData(f"Size {size} is not in the performance data for {model} ({pattern}). The reference engine does not "
                         f"scale untested sizes (DECISIONS D-14).")
        vb = mrows.velocity_basis.dropna().unique()
        vlabel = f"{vb[0].capitalize()} velocity" if len(vb) == 1 else "Velocity"
        res = self.select_raw(fam, pattern, duty, airflow, _nn(p.get("max_nc")), _nn(max_velocity), size, velocity_label=vlabel)
        res["values"] = calc + res["values"]
        res["model"], res["group"] = model, group
        notes = []
        if p.get("required_throw") is not None and fam == "Ceiling diffusers":
            notes.append("Required throw is captured but not used: Beta's method (selection_method.csv) checks NC, velocity "
                         "and pressure drop only.")
        res["notes"] = notes
        res["not_produced"] = self._not_produced(group, res)
        return res

    def _not_produced(self, group: str, res: dict) -> list[str]:
        """Screen outputs (selection_screens_fields.csv) that the engine and data do not produce for this group."""
        s = self.screens
        outs = s[(s.screen == f"4 Selection: {group}") & (s.input_or_output == "Output")].field
        have = {v["field"] for v in res["values"]}
        missing = []
        for name in outs:
            n = name.lower()
            if "size" in n or n.startswith("basis"):
                ok = bool(res.get("result"))
            elif "velocity" in n:
                ok = "velocity_ms" in have
            elif "pressure" in n:
                ok = "total_pressure_pa" in have
            elif "throw" in n:
                ok = any(f.startswith("throw_") for f in have)
            elif n == "nc":
                ok = "nc" in have
            elif "sand" in n:
                ok = "sand_efficiency_pct" in have
            elif "water" in n:
                ok = "water_penetration_l_m2_h" in have
            elif "airflow per metre" in n:
                ok = "airflow_per_m" in have
            else:
                ok = False
            if not ok:
                missing.append(name)
        return missing

    def _needed(self, fam: str) -> str:
        r = self.families[self.families.family == fam]
        return f"needed from Beta: {r.needed_from_beta.iloc[0]}" if len(r) else "not in the performance data"

    # ---------------- reference runs and data quality
    def reference_runs(self) -> dict:
        ref = self.repo.table("selection_reference_runs")
        runs = []
        for r in ref.itertuples():
            res = self.select_raw(r.family, r.pattern, r.duty, r.airflow, _nn(r.max_nc), _nn(r.max_velocity_ms), _nn(r.size_given))["result"]
            diffs = []
            if res.get("size") != r.result_size:
                diffs.append(("size", r.result_size, res.get("size")))
            if str(res.get("meets_limits")) != str(r.meets_limits):
                diffs.append(("meets_limits", r.meets_limits, res.get("meets_limits")))
            if res.get("basis") != r.basis:
                diffs.append(("basis", r.basis, res.get("basis")))
            for o in OUT_META:
                exp, got = _nn(getattr(r, o)), res.get(o)
                if not ((exp is None and got is None) or (exp is not None and got is not None and abs(exp - got) < 1e-9)):
                    diffs.append((o, exp, got))
            runs.append(dict(case_id=r.case_id, purpose=r.purpose, family=r.family, airflow=float(r.airflow), max_nc=_nn(r.max_nc),
                             size_given=_nn(r.size_given), expected_size=r.result_size, got_size=res.get("size"),
                             expected_basis=r.basis, got_basis=res.get("basis"), match=not diffs,
                             diffs=[dict(field=d[0], expected=d[1], got=d[2]) for d in diffs]))
        neg = sorted(r.case_id for r in ref.itertuples() if any((_nn(getattr(r, o)) or 0) < 0 for o in OUT_META))
        return dict(total=len(runs), matched=sum(r["match"] for r in runs), runs=runs,
                    with_negative_output=neg, suspect_rows=sorted(self.suspect_rows()),
                    note="The 80 expected answers were computed by selection_engine.py (Intertec's engine, following the method "
                         "Beta described), not by the Beta Selection Software, so 80/80 shows fidelity to that engine, not "
                         f"correctness against Beta's software. {len(neg)} of them contain a negative pressure, extrapolated "
                         "from suspect rows (OQ-M3-1). Re-run them in Beta's software when Beta gives access (BRD Q3).")

    def suspect_rows(self) -> dict[str, dict]:
        """Tested rows where total pressure falls as airflow rises (OQ-M3-1): the upper point of each falling step.
        Computed from the data on first use; nothing is typed in."""
        if self._suspect is None:
            self._suspect = {d["to_perf_id"]: d for d in self.data_quality()
                             if d["column"] == "total_pressure_pa" and d["data_status"] == ["Tested", "Tested"]}
        return self._suspect

    def suspect_warnings(self, points: list[dict]) -> list[str]:
        sus = self.suspect_rows()
        hit = [p["perf_id"] for p in points if p["perf_id"] in sus]
        if not hit:
            return []
        d = sus[hit[0]]
        return [f"Implausible: uses suspect row {', '.join(hit)} ({d['size']} {d['pattern']}, {d['airflow'][1]:g} L/s, "
                f"{d['source']}), where total pressure falls from {d['values'][0]:g} to {d['values'][1]:g} Pa as airflow "
                f"rises: possible data-entry error; verify against the catalogue PDF (OQ-M3-1). Engineer review required."]

    def data_quality(self) -> list[dict]:
        """Curves where velocity or total pressure falls while airflow rises (pressure grows with velocity squared)."""
        out = []
        p = self.perf
        for (fam, size, pattern, duty), c in p.groupby(["family", "size", "deflection_or_pattern", "duty"]):
            c = c.sort_values("airflow").drop_duplicates("airflow")
            for col in ("velocity_ms", "total_pressure_pa"):
                v = c[col].to_numpy()
                for i in range(len(c) - 1):
                    if v[i + 1] < v[i]:
                        a, b = c.iloc[i], c.iloc[i + 1]
                        out.append(dict(family=fam, size=size, pattern=pattern, duty=duty, column=col,
                                        from_perf_id=a.perf_id, to_perf_id=b.perf_id, airflow=[float(a.airflow), float(b.airflow)],
                                        values=[float(a[col]), float(b[col])], data_status=[a.data_status, b.data_status],
                                        source=b.source))
        return out

    # ---------------- persistence
    def save_run(self, user: dict, inputs: dict, res: dict) -> str:
        rid = uuid.uuid4().hex[:10]
        self.db.execute("INSERT INTO selection_run (id, created_at, user_id, mode, inputs, result) VALUES (?,?,?,?,?,?)",
                        (rid, datetime.now(timezone.utc).isoformat(timespec="seconds"), user["id"], "single",
                         json.dumps(inputs), json.dumps(res, default=str)))
        self.db.audit(user, "select_outlet", "selection_run", rid,
                      dict(group=inputs.get("group"), model=inputs.get("model"), airflow=inputs.get("airflow"),
                           size=(res.get("result") or {}).get("size"), status=res.get("status")))
        return rid

    def runs(self, limit: int = 50) -> list[dict]:
        rows = self.db.query("SELECT * FROM selection_run ORDER BY rowid DESC LIMIT ?", (limit,))
        for r in rows:
            r["inputs"], r["result"] = json.loads(r["inputs"]), json.loads(r["result"])
        return rows


class SelectIn(BaseModel):
    group: str
    model: str | None = None
    duty: str | None = None
    deflection: str | None = None
    pattern: str | None = None
    airflow: float
    max_nc: float | None = None
    max_velocity: float | None = None
    size: str | None = None
    width: float | None = None
    length: float | None = None
    face_width: float | None = None
    face_height: float | None = None
    required_throw: float | None = None
    project: dict = {}
    customer: dict = {}


def router(service: Uc1bService, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc1b")

    @r.get("/screens")
    def screens():
        return service.screens_view()

    @r.post("/select")
    def select(body: SelectIn, user: dict = Depends(current_user)):
        inputs = body.model_dump()
        if body.airflow <= 0:
            raise HTTPException(422, "Airflow must be above 0.")
        try:
            res = service.select_form(inputs)
        except NoData as e:
            res = dict(status="no_data", message=str(e), result=None, sizes=[], values=[], points_used=[], warnings=[])
        except ValueError as e:
            raise HTTPException(422, str(e))
        res["run_id"] = service.save_run(user, inputs, res)
        return res

    @r.get("/runs")
    def runs():
        return service.runs()

    @r.get("/reference-runs")
    def reference_runs():
        return service.reference_runs()

    @r.get("/data-quality")
    def data_quality():
        return service.data_quality()

    return r
