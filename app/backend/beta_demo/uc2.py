"""UC2: SCH floor schedule, spare per column, reconciliation with the costing quantities, Excel export.

apply_spare, is_real and column_totals_with_spare are ported from the product owner's earlier POC:
    Ported from uc3_data@f3415b4/uc2/schedule.py (apply_spare) and uc3_data@f3415b4/uc2/reconciliation.py
    (_is_real, column_totals_with_spare, reference_pc_comparison); workbook layout from uc2/sch_export.py.
    Changes: data read through the DataRepository; no DuckDB, no Streamlit, no configuration folders.
See DECISIONS.md P-01 to P-03.
"""
from __future__ import annotations

import io
from decimal import Decimal, ROUND_CEILING

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .repository import DataRepository

SPARE_RULE = "Spare = total x (1 + spare %), rounded up, once per column on the real SCH rows (BRD FR-2-03)."
BOLD = Font(bold=True)
WARN = PatternFill("solid", fgColor="FFF2CC")
ILLUS = PatternFill("solid", fgColor="FCE4D6")


def apply_spare(base, pct) -> int:
    """ceil(base x (1 + pct)), the documented rule (BRD FR-2-03). Ported unchanged."""
    return int((Decimal(base) * (1 + Decimal(str(pct)))).to_integral_value(rounding=ROUND_CEILING))


def is_real(row) -> bool:
    """Only rows explicitly marked is_synthetic = False are real; anything else (True, blank, typo) is not."""
    return (row.get("is_synthetic") or "").strip().lower() == "false"


def column_totals_with_spare(rows, columns, spare_pct, spare_applies):
    """{column: {"base", "with_spare"}} for exactly the rows given. Spare is applied once per column, on the
    column total, so every row of a column is treated the same way. Ported unchanged."""
    out = {}
    for column in columns:
        base = sum(int(r[column]) for r in rows)
        out[column] = {"base": base, "with_spare": apply_spare(base, spare_pct)
                       if spare_applies.get(column) == "yes" else base}
    return out


class Uc2Service:
    def __init__(self, repo: DataRepository, db=None):
        self.repo, self.db = repo, db
        self.quote_quantities = None    # set by the app: quote_id -> ({item_code: qty}, label)

    def columns(self) -> list[dict]:
        return self.repo.rows("sch_columns")

    def default_spare_pct(self) -> Decimal:
        s = {r["setting"]: r for r in self.repo.rows("costing_settings")}
        return Decimal(s["spare_pct"]["value"])

    def schedule(self, project: str = "SP-01", spare_pct: Decimal | None = None, quote_id: str | None = None) -> dict:
        pct = self.default_spare_pct() if spare_pct is None else Decimal(str(spare_pct))
        if pct < 0 or pct > 1:
            raise ValueError(f"Spare must be between 0% and 100%, got {pct}")
        cols = self.columns()
        names = [c["sch_column"] for c in cols]
        applies = {c["sch_column"]: c["spare_applies"] for c in cols}
        raw = [(n, r) for n, r in enumerate(self.repo.rows("floor_schedule"), start=2) if r["project_id"] == project]
        if not raw:
            raise KeyError(f"No SCH rows for project {project!r}")
        real = [(n, r) for n, r in raw if is_real(r)]
        illus = [(n, r) for n, r in raw if not is_real(r)]
        src = self.repo.location("floor_schedule").rsplit("/", 1)[-1]

        def group(n, r, cls):
            g = dict(line=n, floor_group=r["floor_group"], floors_in_group=int(r["floors_in_group"]),
                     values={c: int(r[c]) for c in names}, source=r["source"], **{"class": cls},
                     ref=f"{src} line {n}")
            if cls == "illustrative":
                g["excluded_from_totals"] = True
                g["label"] = "ILLUSTRATIVE: not Beta data; excluded from totals and spare (confirm with Beta, BRD Q4)"
            return g

        totals = {}
        ct = column_totals_with_spare([r for _, r in real], names, pct, applies)
        for c in names:
            totals[c] = dict(base=ct[c]["base"], with_spare=ct[c]["with_spare"],
                             spare=ct[c]["with_spare"] - ct[c]["base"], spare_applies=applies[c])
        pc_cols = [c["sch_column"] for c in cols if c["detector_family"] == "P+C"]
        presence = dict(columns=pc_cols, base=sum(totals[c]["base"] for c in pc_cols),
                        with_spare=sum(totals[c]["with_spare"] for c in pc_cols))
        # Guards: the two wrong spare rules, computed so the screen and tests can show they are not used.
        per_row = {c: sum(apply_spare(int(r[c]), pct) for _, r in real) for c in names}
        all_rows = {c: apply_spare(sum(int(r[c]) for _, r in raw), pct) for c in names}
        trace = [dict(sch_column=c, floor_group=r["floor_group"], floors_in_group=int(r["floors_in_group"]),
                      qty=int(r[c]), source=f"{src} line {n}", origin=r["source"], **{"class": "beta_data"})
                 for c in names for n, r in real if int(r[c])]
        sched = dict(
            project=project, spare_pct=str(pct), spare_rule=SPARE_RULE, columns=cols,
            groups=[group(n, r, "beta_data") for n, r in real],
            illustrative=[group(n, r, "illustrative") for n, r in illus],
            totals=totals, presence=presence, trace=trace,
            guards=dict(
                per_row_rounding=per_row, spare_on_all_rows=all_rows,
                note="Not used: rounding up per floor group, and giving spare to the illustrative rows, "
                     "give different totals. Spare is applied once per column on the real rows."),
            drill_limit="FR-2-05 partial: each total drills to its floor groups and source rows; the SCH rows do not "
                        "name their drawings (dsg_drawing has only DWG-0001/0002, typical floor 7th, for SP-01).",
        )
        priced, label = None, None
        if quote_id:
            if self.quote_quantities is None:
                raise KeyError("Quotations are not available")
            qty, label = self.quote_quantities(quote_id)
            priced = {c: dict(qty=q, cls="uc3_quotation", source=label) for c, q in qty.items()}
        sched["reconciliation"] = self.reconcile(sched, real, illus, priced, label)
        return sched

    # ------------------------------------------------------------------ FR-2-04
    def reconcile(self, sched: dict, real, illus, priced: dict | None = None, priced_label: str | None = None) -> dict:
        """Compare schedule quantities per ERP item with the priced quantities. `priced` defaults to the
        costing-sheet quantities file; M7 passes the quantities of a UC3 quotation instead."""
        cols = sched["columns"]
        pct = Decimal(sched["spare_pct"])
        applies = {c["sch_column"]: c["spare_applies"] for c in cols}
        if priced is None:
            ref = self.repo.rows("costing_reference_quantities")
            priced = {r["item_code"]: dict(qty=int(r["quantity"]), cls=r["class"], source=r["source"]) for r in ref}
            priced_label = "Beta's costing sheet (513 and 159 quoted in the BRD); 2 is a demo default"
        by_item: dict[str, list[str]] = {}
        for c in cols:
            by_item.setdefault(c["item_code"], []).append(c["sch_column"])
        rows = []
        for item, cs in by_item.items():
            sched_base = sum(sched["totals"][c]["base"] for c in cs)
            sched_spare = sum(sched["totals"][c]["with_spare"] for c in cs)
            ill = sum(int(r[c]) for _, r in illus for c in cs)
            p = priced.get(item)
            pq = None if p is None else p["qty"]
            diff = None if pq is None else pq - sched_spare
            if pq is None:
                status = "UC2 quantity with no priced line"
            elif diff == 0:
                status = "Matched"
            elif diff > 0:
                status = "UC3 prices more than the UC2 schedule"
            else:
                status = "UC3 prices less than the UC2 schedule"
            closes = pq is not None and diff and sched_spare + ill == pq
            rows.append(dict(
                item_code=item, sch_columns=cs, mapping=sorted({c["mapping"] for c in cols if c["item_code"] == item}),
                scheduled_base=sched_base, scheduled_with_spare=sched_spare, priced=pq,
                priced_class=None if p is None else p["cls"], priced_source=None if p is None else p["source"],
                difference=diff, flagged=bool(diff) or pq is None, status_text=status, illustrative_base=ill,
                explanation=(f"Illustrative basement/podium rows hold {ill} (no spare): {sched_spare} + {ill} = {pq}, "
                             "which reproduces the priced quantity (INT-03). These rows are not Beta data."
                             if closes else ("" if not diff else
                                             f"Not explained by the illustrative rows ({ill})."))))
        pc_cols = sched["presence"]["columns"]
        pc_item = next(c["item_code"] for c in cols if c["sch_column"] in pc_cols)

        def figures(rs):
            t = column_totals_with_spare(rs, pc_cols, pct, applies)
            return dict(base=sum(v["base"] for v in t.values()), with_spare=sum(v["with_spare"] for v in t.values()),
                        by_column=t)
        rf, af, inf = figures([r for _, r in real]), figures([r for _, r in real + illus]), figures([r for _, r in illus])
        costing = priced.get(pc_item, {}).get("qty")
        mixed = rf["with_spare"] + inf["base"]
        pc = dict(
            item_code=pc_item, columns=pc_cols, real=rf, real_plus_illustrative=af, illustrative_only=inf,
            costing_sheet_qty=costing, mixed_basis=mixed,
            rows=[dict(basis="Real SCH rows only (Beta data)", base=rf["base"], with_spare=rf["with_spare"],
                       costing_sheet_qty=costing,
                       difference_with_spare=None if costing is None else costing - rf["with_spare"]),
                  dict(basis="Real + illustrative rows, spare on every row (illustrative rows are not Beta data)",
                       base=af["base"], with_spare=af["with_spare"], costing_sheet_qty=costing,
                       difference_with_spare=None if costing is None else costing - af["with_spare"])],
            notes=[f"Neither basis equals the priced quantity ({costing}). It is reproduced only as "
                   f"{rf['with_spare']} (real rows with spare) + {inf['base']} (illustrative rows without spare) = "
                   f"{mixed}: Intertec interpretation INT-03, to confirm with Beta (BRD Q4).",
                   "The illustrative rows were set by the dataset author so that totals reconcile; they are not "
                   "Beta's figures and are not adjusted here."])
        return dict(
            priced_label=priced_label, rows=rows, pc_comparison=pc,
            open_questions=[
                "BRD Q4: are the extra 51 presence/stair detectors and the 159 high-bay detectors in the costing "
                "sheet for the basement and podiums?",
                "Open (INT-12): does spare apply to high-bay detectors and to the basement/podium rows? "
                "Today they are priced without spare.",
                "BRD Q2: what detector type C means and where the SCH's C detectors come from.",
            ])

    # ------------------------------------------------------------------ FR-2-07
    def workbook_bytes(self, sched: dict) -> bytes:
        wb = Workbook()
        ws = wb.active
        ws.title = "SCH"
        names = [c["sch_column"] for c in sched["columns"]]
        ws["A1"] = f"SCH floor schedule - {sched['project']}"
        ws["A1"].font = Font(bold=True, size=13)
        ws["A2"] = (f"Real rows reproduce Beta's SCH tab (Beta data). {SPARE_RULE} Spare: "
                    f"{Decimal(sched['spare_pct']) * 100:g}%. Illustrative rows are listed below the totals, "
                    "excluded from totals and spare.")
        r = 4
        for i, h in enumerate(["floor_group", "floors_in_group"] + names + ["source", "class"], start=1):
            ws.cell(r, i, h).font = BOLD
        for g in sched["groups"]:
            r += 1
            vals = [g["floor_group"], g["floors_in_group"]] + [g["values"][c] for c in names] + [g["ref"], "Beta data"]
            for i, v in enumerate(vals, start=1):
                ws.cell(r, i, v)
        for label, key in (("TOTAL", "base"), ("SPARE", "spare"), ("TOTAL WITH SPARE", "with_spare")):
            r += 1
            ws.cell(r, 1, label).font = BOLD
            for i, c in enumerate(names, start=3):
                ws.cell(r, i, sched["totals"][c][key]).font = BOLD
        r += 1
        ws.cell(r, 1, "P+C detectors with spare")
        ws.cell(r, 3, sched["presence"]["with_spare"]).font = BOLD
        r += 2
        ws.cell(r, 1, "ILLUSTRATIVE rows (not Beta data; excluded from totals and spare; confirm with Beta, BRD Q4)").fill = ILLUS
        for g in sched["illustrative"]:
            r += 1
            vals = [g["floor_group"], g["floors_in_group"]] + [g["values"][c] for c in names] + [g["ref"], "ILLUSTRATIVE"]
            for i, v in enumerate(vals, start=1):
                ws.cell(r, i, v).fill = ILLUS
        ws.column_dimensions["A"].width = 22

        tr = wb.create_sheet("Traceability")
        fields = ["sch_column", "floor_group", "floors_in_group", "qty", "source", "origin", "class"]
        for i, h in enumerate(fields, start=1):
            tr.cell(1, i, h).font = BOLD
        for n, t in enumerate(sched["trace"], start=2):
            for i, f in enumerate(fields, start=1):
                tr.cell(n, i, t[f])
        tr.cell(len(sched["trace"]) + 3, 1, sched["drill_limit"])

        rc = wb.create_sheet("Reconciliation")
        rec = sched["reconciliation"]
        fields = ["item_code", "scheduled_base", "scheduled_with_spare", "priced", "difference", "status_text",
                  "illustrative_base", "priced_class", "explanation"]
        for i, h in enumerate(fields, start=1):
            rc.cell(1, i, h).font = BOLD
        for n, x in enumerate(rec["rows"], start=2):
            for i, f in enumerate(fields, start=1):
                rc.cell(n, i, x[f])
            if x["flagged"]:
                for i in range(1, len(fields) + 1):
                    rc.cell(n, i).fill = WARN
        n = len(rec["rows"]) + 3
        rc.cell(n, 1, f"Priced quantities: {rec['priced_label']}").font = BOLD
        for note in rec["pc_comparison"]["notes"] + rec["open_questions"]:
            n += 1
            rc.cell(n, 1, note)

        st = wb.create_sheet("Status")
        lines = [("Project", sched["project"]), ("Spare %", float(Decimal(sched["spare_pct"]) * 100)),
                 ("Spare rule", SPARE_RULE), ("Real rows", len(sched["groups"])),
                 ("Illustrative rows (excluded)", len(sched["illustrative"])), ("Drill-down", sched["drill_limit"]),
                 ("Not used", sched["guards"]["note"])]
        lines += [("Column mapping", f"{c['sch_column']} -> {c['item_code']} ({c['mapping']}, to confirm with Beta)")
                  for c in sched["columns"]]
        for i, h in enumerate(["What", "Value"], start=1):
            st.cell(1, i, h).font = BOLD
        for n, (a, b) in enumerate(lines, start=2):
            st.cell(n, 1, a)
            st.cell(n, 2, b)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()


def router(service: Uc2Service, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc2")

    def _sched(project: str, spare_pct: str | None, quote_id: str | None = None):
        try:
            return service.schedule(project, None if spare_pct in (None, "") else Decimal(spare_pct), quote_id)
        except KeyError as e:
            raise HTTPException(404, str(e))
        except (ValueError, ArithmeticError) as e:
            raise HTTPException(422, str(e))

    @r.get("/sch")
    def sch(project: str = "SP-01", spare_pct: str | None = None, quote_id: str | None = None):
        return _sched(project, spare_pct, quote_id)

    @r.get("/sch.xlsx")
    def sch_xlsx(project: str = "SP-01", spare_pct: str | None = None, user: dict = Depends(current_user)):
        s = _sched(project, spare_pct)
        data = service.workbook_bytes(s)
        if service.db is not None:
            service.db.audit(user, "export_sch", "sch", project, dict(spare_pct=s["spare_pct"]))
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="SCH_{project}.xlsx"'})
    return r
