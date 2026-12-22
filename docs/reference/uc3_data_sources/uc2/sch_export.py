"""UC2 phase 5: SCH workbook (documented layout) and UC3 handover CSV, with traceability.

The SCH sheet follows Beta's SCH tab as documented in the dataset (dsg_floor_schedule):
floor group, floors in group, light sensor, corridor/lobby P, stair C, garbage P, gym/toilet P, high-bay HB.
"""
import csv
import io
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

UC3_FIELDS = ["line_ref", "description", "item_code", "qty", "uom"]
TRACE_FIELDS = ["sch_column", "base_qty", "spare_qty", "spare_status", "item_map_status", "floor_groups",
                "mapping_ids", "drawings", "schedule_label", "open_exceptions",
                "dataset_provenance", "handoff_status", "counts_approval"]
COMPLETE, INCOMPLETE = "COMPLETE", "INCOMPLETE"


def handoff_issues(schedule):
    """Everything that keeps a handoff from being complete. An empty list means COMPLETE."""
    issues = []
    if schedule.exceptions:
        issues.append(f"{len(schedule.exceptions)} approved-count row(s) not scheduled")
    unapproved = [r for r in schedule.approved_rows if r.get("approval_status") != "approved"]
    if unapproved:
        issues.append(f"approval metadata missing on {len(unapproved)} of {len(schedule.approved_rows)} "
                      "approved-count row(s)")
    for column, total in schedule.totals.items():
        if total["total"] <= 0:
            continue
        entry = schedule.config.item_map.get(column)
        if not (entry and entry["status"] == "confirmed" and entry["item_code"]):
            issues.append(f"{column}: no confirmed ERP item")
        if schedule.config.columns[column]["spare_applies"] == "unconfirmed":
            issues.append(f"{column}: spare rule not confirmed")
    if schedule.config.is_demo:
        # DEMO scenario: not REAL by definition and stamped DEMO everywhere; every other check still applies.
        pass
    elif not schedule.config.provenance.startswith("REAL"):
        issues.append(f"dataset provenance is {schedule.config.provenance or 'unknown'}, not REAL")
    # Phase G self-audit: quantities left out silently or possibly counted twice keep the handoff incomplete
    mapping = schedule.mapping
    if mapping is not None:
        for level in mapping.levels:
            confirmed = {r["mapping_id"] for r in mapping.rows if r.confirmed and not r.errors}
            left = [m for m in level["mapping_ids"] if m not in confirmed]
            if level["status"] == "Mapped" and left:
                issues.append(f"{level['drawing_no']} / {level['level']}: mapping(s) {', '.join(left)} not confirmed; "
                              "their floors are not scheduled")
        anonymous = [r["mapping_id"] for r in mapping.rows if r.confirmed and not r.errors
                     and not (r["confirmed_by"] and r["confirmed_at"])]
        if anonymous:
            issues.append("confirmed mapping(s) without confirmed_by / confirmed_at: " + ", ".join(anonymous))
        for overlap in getattr(mapping, "cross_drawing", []):
            issues.append(f"possible double count: {overlap['message']}")
        if getattr(mapping, "unchecked", []):
            issues.append("confirmed mapping(s) without floors_list (overlaps not checkable): "
                          + ", ".join(mapping.unchecked))
    return issues


def counts_approval(schedule):
    rows = schedule.approved_rows
    unapproved = sum(1 for r in rows if r.get("approval_status") != "approved")
    return "approved" if rows and not unapproved else f"approval metadata missing on {unapproved} of {len(rows)} rows"
BOLD, WARN = Font(bold=True), PatternFill("solid", fgColor="FCE4D6")


class ExportBlocked(ValueError):
    """The schedule has unresolved exceptions and they were not explicitly accepted."""


# ---------------------------------------------------------------- UC3 handover

def uc3_rows(schedule, accept_exceptions=False):
    """One UC3 line per SCH column with a quantity (total including spare). item_code only from a CONFIRMED
    sch_item_map row; uom is never filled (no documented unit). Zero quantities are left out."""
    if schedule.exceptions and not accept_exceptions:
        raise ExportBlocked(f"{len(schedule.exceptions)} approved-count row(s) are not scheduled; resolve them or "
                            "accept them explicitly before handing over to UC3.")
    rows = []
    for column, spec in schedule.config.columns.items():
        total = schedule.totals[column]
        if total["total"] <= 0:
            continue
        entry = schedule.config.item_map.get(column)
        confirmed = bool(entry and entry["status"] == "confirmed" and entry["item_code"])
        trace = schedule.trace(column)
        rows.append({
            "line_ref": f"UC2-SCH-{column}", "description": spec["description"],
            "item_code": entry["item_code"] if confirmed else "", "qty": str(total["total"]), "uom": "",
            "sch_column": column, "base_qty": total["base"], "spare_qty": total["spare"],
            "spare_status": total["spare_status"],
            "item_map_status": "confirmed" if confirmed else ("unconfirmed" if entry else "none"),
            "floor_groups": "; ".join(dict.fromkeys(f"{c['floor_group']} {c['group_label']}".strip() for c in trace)),
            "mapping_ids": ", ".join(sorted({c["mapping_id"] for c in trace})),
            "drawings": ", ".join(sorted({f"{c['drawing_no']} / {c['level']}" for c in trace})),
            "schedule_label": schedule.config.label, "open_exceptions": len(schedule.exceptions)})
    status = INCOMPLETE if handoff_issues(schedule) else COMPLETE
    for row in rows:
        row.update(dataset_provenance=schedule.config.provenance, handoff_status=status,
                   counts_approval=counts_approval(schedule))
    return rows


def official_handoff(schedule, accept_exceptions=False, user=None, out_path=None, con=None):
    """Build the official handoff, register it (SHA-256, provenance, status) in the shared database and,
    when out_path is given, write it. Returns (rows, data, sha256, issues)."""
    from uc2 import handoff_registry
    import db
    rows = uc3_rows(schedule, accept_exceptions=accept_exceptions)
    data = uc3_csv_bytes(rows)
    issues = handoff_issues(schedule)
    name = Path(out_path).name if out_path else "uc3_handoff_sch.csv"

    def _register(c):
        return handoff_registry.register(c, data, name, schedule.config.provenance, schedule.config.label, len(rows),
                                         INCOMPLETE if issues else COMPLETE, issues, user or db.current_user())
    if con is not None:
        digest = _register(con)
    else:
        with db.session() as c:
            digest = _register(c)
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_bytes(data)
    return rows, data, digest, issues


def uc3_csv_bytes(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=UC3_FIELDS + TRACE_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def write_uc3_csv(path, rows):
    Path(path).write_bytes(uc3_csv_bytes(rows))
    return path


# ---------------------------------------------------------------- SCH workbook

def _table(ws, start_row, headers, rows):
    for col, h in enumerate(headers, start=1):
        ws.cell(start_row, col, h).font = BOLD
    for r, values in enumerate(rows, start=start_row + 1):
        for col, v in enumerate(values, start=1):
            ws.cell(r, col, v)
    return start_row + len(rows) + 1


def workbook(schedule, reconciliation=None):
    """openpyxl Workbook with sheets SCH, Traceability, Exceptions, Reconciliation (optional) and Status."""
    cfg = schedule.config
    wb = Workbook()
    ws = wb.active
    ws.title = "SCH"
    ws["A1"] = f"SCH floor schedule - {cfg.label}"
    ws["A1"].font = Font(bold=True, size=13)
    if cfg.is_synthetic:
        ws["A2"] = "SYNTHETIC EXAMPLE: not Beta data and not customer-approved"
        ws["A2"].fill = WARN
    elif not schedule.has_rows:
        ws["A2"] = "No confirmed floor mappings: the schedule is empty. See the Exceptions sheet."
        ws["A2"].fill = WARN
    columns = cfg.columns
    headers = ["floor_group", "floor_category", "floors_in_group"] + list(columns)
    body = [[g["group_label"] or g["floor_group"], g["floor_group"], g["floors"]] + [g[c] for c in columns]
            for g in schedule.groups]
    row = _table(ws, 4, headers, body)
    for label, key in (("TOTAL", "base"), ("SPARE", "spare"), ("TOTAL WITH SPARE", "total")):
        ws.cell(row, 1, label).font = BOLD
        for i, c in enumerate(columns, start=4):
            ws.cell(row, i, schedule.totals[c][key]).font = BOLD if key == "total" else Font()
        row += 1
    ws.cell(row, 1, "Spare rule")
    for i, c in enumerate(columns, start=4):
        ws.cell(row, i, schedule.totals[c]["spare_status"])
    ws.cell(row + 2, 1, f"Spare: {cfg.spare_pct * 100:g}% rounded up per column where spare_applies = yes. "
                        "Columns: " + "; ".join(f"{c} = {v['description']}" for c, v in columns.items()))

    tr = wb.create_sheet("Traceability")
    fields = ["sch_column", "floor_group", "group_label", "mapping_id", "floors_list", "floors_represented",
              "drawing_no", "level", "symbol", "qty_per_floor", "qty", "source", "column_basis"]
    _table(tr, 1, fields, [[c[f] for f in fields] for c in schedule.contributions])

    ex = wb.create_sheet("Exceptions")
    fields = ["type", "drawing_no", "level", "symbol", "description", "qty_per_floor", "source", "reasons"]
    _table(ex, 1, fields, [[e[f] for f in fields] for e in schedule.exceptions])

    if reconciliation:
        rc = wb.create_sheet("Reconciliation")
        fields = ["item_code", "uc2_qty", "uc3_qty", "difference", "status_text", "uc2_source", "uc3_source"]
        end = _table(rc, 1, fields, [[None if x[f] is None else (float(x[f]) if f in ("uc2_qty", "uc3_qty", "difference")
                                      else x[f]) for f in fields] for x in reconciliation["rows"]])
        for n, note in enumerate(reconciliation["notes"], start=end + 1):
            rc.cell(n, 1, note)

    st = wb.create_sheet("Status")
    lines = [("Configuration", cfg.label), ("Folder", str(cfg.folder)),
             ("Schedule rows", len(schedule.contributions)), ("Open exceptions", len(schedule.exceptions))]
    lines += [("Symbol map", f"{k} -> {v['sch_column'] or v['detector_family']} ({v['status']})")
              for k, v in cfg.symbol_map.items()]
    lines += [("Item map", f"{k} -> {v['item_code']} ({v['status']})") for k, v in cfg.item_map.items()]
    lines += [("Note", n) for n in schedule.notes]
    _table(st, 1, ["What", "Value"], lines)
    return wb


def workbook_bytes(schedule, reconciliation=None):
    buf = io.BytesIO()
    workbook(schedule, reconciliation).save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- G5: separate CSV reports
EXCEPTION_REPORT_FIELDS = ["schedule_label", "type", "drawing_no", "level", "symbol", "description", "qty_per_floor",
                           "source", "reasons"]
TRACEABILITY_REPORT_FIELDS = ["schedule_label", "sch_column", "floor_group", "group_label", "mapping_id",
                              "floors_list", "floors_represented", "drawing_no", "level", "symbol", "qty_per_floor",
                              "qty", "source", "column_basis"]
RECONCILIATION_REPORT_FIELDS = ["schedule_label", "item_code", "uc2_qty", "uc3_qty", "difference", "status",
                                "status_text", "uc2_source", "uc3_source"]
REFERENCE_REPORT_FIELDS = ["reference_label", "schedule_label", "group", "sch_column", "uc2_qty", "reference_qty",
                           "difference", "status", "uc2_source", "reference_source"]


def _csv(fields, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: "" if row.get(k) is None else row.get(k) for k in fields})
    return buf.getvalue().encode("utf-8")


def exceptions_csv_bytes(schedule):
    return _csv(EXCEPTION_REPORT_FIELDS, [dict(e, schedule_label=schedule.config.label) for e in schedule.exceptions])


def traceability_csv_bytes(schedule):
    return _csv(TRACEABILITY_REPORT_FIELDS,
                [dict(c, schedule_label=schedule.config.label) for c in schedule.contributions])


def reconciliation_csv_bytes(reconciliation):
    return _csv(RECONCILIATION_REPORT_FIELDS,
                [dict(r, schedule_label=reconciliation["label"]) for r in reconciliation["rows"]])


def reference_csv_bytes(reference):
    return _csv(REFERENCE_REPORT_FIELDS, [dict(r, reference_label=reference["label"],
                                               schedule_label=reference["schedule_label"]) for r in reference["rows"]])


# ---------------------------------------------------------------- G6: official handoff and reports (command line)
OUTPUT = Path(__file__).parent / "output"
OFFICIAL_HANDOFF = OUTPUT / "uc3_handoff_sch.csv"     # the official UC2 -> UC3 file (SCH schedule)


def main(argv=None):
    """python -m uc2.sch_export handoff [--accept-exceptions] [--out FILE]
       python -m uc2.sch_export reports --out FOLDER
    Uses the project configuration. Never overwrites approved counts or configuration."""
    import sys
    from uc2 import reconciliation as rc
    from uc2 import schedule as sc
    args = list(sys.argv[1:] if argv is None else argv)
    out = Path(args[args.index("--out") + 1]) if "--out" in args else None
    sched = sc.build_schedule(sc.load_config())
    if args[:1] == ["handoff"]:
        try:
            rows = uc3_rows(sched, accept_exceptions="--accept-exceptions" in args)
        except ExportBlocked as e:
            print(f"NOT WRITTEN: {e}")
            return 1
        path = out or OFFICIAL_HANDOFF
        rows, _, digest, issues = official_handoff(sched, accept_exceptions="--accept-exceptions" in args,
                                                   out_path=path)
        print(f"Wrote the official UC3 handoff ({len(rows)} rows) to {path}; registered as {digest[:16]}; "
              f"status {INCOMPLETE if issues else COMPLETE}" + (f" ({'; '.join(issues)})" if issues else ""))
        return 0
    if args[:1] == ["reports"] and out:
        out.mkdir(parents=True, exist_ok=True)
        recon = rc.reconcile(sched, rc.load_uc3_quantities_csv())
        files = {"uc2_exceptions.csv": exceptions_csv_bytes(sched),
                 "uc2_traceability.csv": traceability_csv_bytes(sched),
                 "uc2_reconciliation_uc3.csv": reconciliation_csv_bytes(recon),
                 "uc2_reconciliation_reference_SAMPLE.csv": reference_csv_bytes(rc.reconcile_reference(sched)),
                 "uc2_sch_schedule.xlsx": workbook_bytes(sched, recon)}
        for name, data in files.items():
            (out / name).write_bytes(data)
        print(f"Wrote {len(files)} reports to {out}")
        return 0
    print(main.__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
