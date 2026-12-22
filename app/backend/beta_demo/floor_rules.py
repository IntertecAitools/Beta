"""F1 (FR-2-01): floor-grouping rules applied to the SCH roll-up.

Beta's grouping rules were not supplied. The defaults are derived by Intertec from Beta's SCH tab
(dsg_floor_schedule.csv): each real SCH row gets one rule; ROOF and LANDSCAPE by name; a row whose per-floor counts
equal the most common per-floor pattern is 'typical'; a row with gym/toilet detectors is 'amenity'; any other row is
'differing'. The SCH rows themselves are never changed: the rules only decide which roll-up group a row counts in,
or exclude it. Spare stays 5%, rounded up once per column on the counted rows (FR-2-03, uc2.column_totals_with_spare).
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .uc2 import column_totals_with_spare, is_real
from .users import acts_as

KINDS = ("typical", "amenity", "differing", "roof", "landscape", "excluded")
GROUP_NAME = {"typical": "Typical floors", "amenity": "Amenity floors", "differing": "Differing floors",
              "roof": "Roof", "landscape": "Landscape", "excluded": "Not counted"}
EDIT_ROLES = ("Estimator",)
SOURCE_LABEL = ("Default rules derived by Intertec from Beta's SCH tab (dsg_floor_schedule.csv); Beta's floor-grouping "
                "rules were not supplied (FR-2-01). Beta's SCH rows are not changed; the rules decide how they roll up.")


class RuleIn(BaseModel):
    id: str = ""
    group: str
    kind: str
    floors: str
    note: str = ""


class RulesIn(BaseModel):
    rules: list[RuleIn]


class FloorRulesService:
    def __init__(self, uc2, store, db):
        self.uc2, self.store, self.db = uc2, store, db

    def _rows(self, project: str):
        rows = [r for r in self.uc2.repo.rows("floor_schedule") if r["project_id"] == project and is_real(r)]
        if not rows:
            raise KeyError(f"No SCH rows for project {project!r}")
        return rows

    def defaults(self, project: str) -> list[dict]:
        rows = self._rows(project)
        names = [c["sch_column"] for c in self.uc2.columns()]

        def per_floor(r):
            n = int(r["floors_in_group"])
            return tuple(Decimal(int(r[c])) / n for c in names) if n else None
        common = Counter(per_floor(r) for r in rows if r["floor_group"] not in ("ROOF", "LANDSCAPE")
                         and per_floor(r)).most_common(1)[0][0]
        pattern = ", ".join(f"{v.normalize()} {c}" for c, v in zip(names, common) if v)
        out = []
        for i, r in enumerate(rows, start=1):
            fg = r["floor_group"]
            if fg in ("ROOF", "LANDSCAPE"):
                kind, why = fg.lower(), "named in the SCH"
            elif per_floor(r) == common:
                kind, why = "typical", f"per-floor counts equal the most common pattern ({pattern} per floor)"
            elif int(r.get("gym_toilet_P") or 0):
                kind, why = "amenity", "only row with gym/toilet detectors"
            else:
                kind, why = "differing", "per-floor counts differ from the most common pattern"
            out.append(dict(id=f"FG-{i:02d}", group=GROUP_NAME[kind], kind=kind, floors=fg,
                            note=f"Derived by Intertec: {why}."))
        return out

    def current(self, project: str) -> dict:
        v = self.store.latest("floor_rules", project)
        rules = v["data"] if v else self.defaults(project)
        return dict(version=v["version"] if v else 0, updated_by=v and v["by"], updated_at=v and v["at"],
                    rules=rules, kinds=list(KINDS), edit_roles=list(EDIT_ROLES), source_label=SOURCE_LABEL,
                    rollup=self.rollup(project, rules))

    def validate(self, project: str, rules: list[dict]) -> list[dict]:
        known = {r["floor_group"] for r in self._rows(project)}
        seen: set[str] = set()
        out = []
        for i, r in enumerate(rules, start=1):
            fg = r["floors"].strip()
            if r["kind"] not in KINDS:
                raise ValueError(f"Rule {i}: kind {r['kind']!r} is not one of {', '.join(KINDS)}.")
            if not r["group"].strip():
                raise ValueError(f"Rule {i}: the group name is empty.")
            if fg not in known:
                raise ValueError(f"Rule {i}: {fg!r} is not an SCH floor group of {project}.")
            if fg in seen:
                raise ValueError(f"{fg} is in more than one rule; each SCH row may count once.")
            seen.add(fg)
            out.append(dict(id=r.get("id") or f"FG-{i:02d}", group=r["group"].strip(), kind=r["kind"], floors=fg,
                            note=r.get("note", "").strip()))
        return out

    def rollup(self, project: str, rules: list[dict]) -> dict:
        rows = {r["floor_group"]: r for r in self._rows(project)}
        cols = self.uc2.columns()
        names = [c["sch_column"] for c in cols]
        applies = {c["sch_column"]: c["spare_applies"] for c in cols}
        pct = self.uc2.default_spare_pct()
        groups: dict[str, dict] = {}
        counted = []
        for rule in rules:
            if rule["kind"] == "excluded":
                continue
            r = rows[rule["floors"]]
            counted.append(r)
            g = groups.setdefault(rule["group"], dict(group=rule["group"], kind=rule["kind"], sch_rows=[], floors=0,
                                                      values={c: 0 for c in names}))
            g["sch_rows"].append(rule["floors"])
            g["floors"] += int(r["floors_in_group"])
            for c in names:
                g["values"][c] += int(r[c])
        ct = column_totals_with_spare(counted, names, pct, applies)
        totals = {c: dict(base=ct[c]["base"], with_spare=ct[c]["with_spare"]) for c in names}
        pc = [c["sch_column"] for c in cols if c["detector_family"] == "P+C"]
        hb = [c["sch_column"] for c in cols if c["detector_family"] == "HB"]
        presence = dict(columns=pc, base=sum(totals[c]["base"] for c in pc),
                        with_spare=sum(totals[c]["with_spare"] for c in pc))
        ref = {r["item_code"]: int(r["quantity"]) for r in self.uc2.repo.rows("costing_reference_quantities")}
        item = {c["sch_column"]: c["item_code"] for c in cols}
        cs_pc, cs_hb = ref.get(item[pc[0]]), ref.get(item[hb[0]]) if hb else None
        hb_sched = sum(totals[c]["with_spare"] for c in hb)
        ruled = {r["floors"] for r in rules}
        return dict(
            groups=list(groups.values()), totals=totals, presence=presence, spare_pct=str(pct),
            excluded=[r["floors"] for r in rules if r["kind"] == "excluded"],
            unassigned=[fg for fg in rows if fg not in ruled],
            costing_sheet_pc=cs_pc, pc_gap=None if cs_pc is None else cs_pc - presence["with_spare"],
            costing_sheet_hb=cs_hb, hb_gap=None if cs_hb is None else cs_hb - hb_sched,
            note="Beta's 513 P+C and 159 high-bay are the costing-sheet quantities; the gaps are open (BRD Q4).")

    def save(self, user: dict, project: str, rules: list[dict]) -> dict:
        if not acts_as(user, *EDIT_ROLES):
            raise PermissionError(f"Floor-grouping rules are edited by {', '.join(EDIT_ROLES)}; you are {user['role']}.")
        clean = self.validate(project, rules)
        before = self.current(project)
        v = self.store.save("floor_rules", project, clean, user)
        self.db.audit(user, "save_floor_rules", "floor_rules", project,
                      dict(version=v["version"], before=before["rules"], after=clean))
        return self.current(project)


def router(service: FloorRulesService, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc2")

    @r.get("/floor-rules")
    def get_rules(project: str = "SP-01", user: dict = Depends(current_user)):
        try:
            return service.current(project)
        except KeyError as e:
            raise HTTPException(404, str(e))

    @r.put("/floor-rules")
    def put_rules(body: RulesIn, project: str = "SP-01", user: dict = Depends(current_user)):
        try:
            return service.save(user, project, [x.model_dump() for x in body.rules])
        except PermissionError as e:
            raise HTTPException(403, str(e))
        except KeyError as e:
            raise HTTPException(404, str(e))
        except ValueError as e:
            raise HTTPException(422, str(e))
    return r
