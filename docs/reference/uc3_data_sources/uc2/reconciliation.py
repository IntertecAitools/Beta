"""UC2 phase 4: reconcile UC2 schedule quantities with UC3 costing quantities (BRD FR-2-04).

UC2 side: SCH column totals (with spare) from the schedule, linked to ERP items only through CONFIRMED rows
of sch_item_map.csv. UC3 side: quantities read read-only from a UC3 quantity CSV or a saved quotation.
Nothing in UC3 is changed. Illustrative Beta figures (e.g. 51 and 159) are never used as UC2 quantities.
"""
import csv
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).parent
UC3_SAMPLE_QUANTITIES = ROOT.parent / "config" / "sample_quantities.csv"     # UC3's costing quantities

MATCHED = "matched"
UC3_EXCESS = "uc3_higher"          # UC3 prices more than UC2 schedules
UC3_SHORTAGE = "uc3_lower"         # UC3 prices less than UC2 schedules
UC3_ONLY = "not_in_uc2"            # UC3 item with no confirmed UC2 quantity
UC2_ONLY = "not_in_uc3"            # UC2 quantity with no UC3 line
UNMAPPED = "uc2_column_not_mapped" # UC2 quantity whose column has no confirmed ERP item

STATUS_TEXT = {
    MATCHED: "Matched",
    UC3_EXCESS: "UC3 prices more than the UC2 schedule",
    UC3_SHORTAGE: "UC3 prices less than the UC2 schedule",
    UC3_ONLY: "UC3 item not covered by a confirmed UC2 quantity",
    UC2_ONLY: "UC2 quantity with no UC3 line",
    UNMAPPED: "UC2 column has no confirmed ERP item",
}


# ---------------------------------------------------------------- G4: sample/reference reconciliation

REFERENCE = ROOT / "examples" / "reference" / "dsg_floor_schedule.csv"
REFERENCE_LABEL = ("SAMPLE/REFERENCE reconciliation against Beta's SCH tab for the sample tower (SP-01). "
                   "This is not validation of the current project.")
REF_MATCHED, REF_HIGHER, REF_LOWER = "matched", "uc2_higher", "uc2_lower"
REF_NOT_IN_UC2, REF_NOT_IN_REFERENCE = "not_in_uc2", "not_in_reference"


def _is_real(row):
    """Only rows explicitly marked is_synthetic = False are real; anything else (True, blank, typo) is not."""
    return (row.get("is_synthetic") or "").strip().lower() == "false"


def column_totals_with_spare(rows, columns, spare_pct, spare_applies):
    """{column: {"base", "with_spare"}} for exactly the rows given. Spare is applied once per column, on the
    column total, so every row of a column is treated the same way (never spare on some rows and not others)."""
    from uc2.schedule import apply_spare
    out = {}
    for column in columns:
        base = sum(int(r[column]) for r in rows)
        out[column] = {"base": base, "with_spare": apply_spare(base, spare_pct)
                       if spare_applies.get(column) == "yes" else base}
    return out


def _read_reference(reference):
    with open(reference, newline="", encoding="utf-8-sig") as f:
        return [(n, r) for n, r in enumerate(csv.DictReader(f), start=2)]


def reconcile_reference(schedule, reference=REFERENCE):
    """Compare schedule groups and column totals with Beta's real SCH rows (is_synthetic = False).
    The reference's illustrative rows are excluded and listed, never used as quantities, never added to a total
    and never given (or denied) spare: the WITH SPARE reference totals are computed from the real rows alone."""
    ref_rows = _read_reference(reference)
    real = [(n, r) for n, r in ref_rows if _is_real(r)]
    excluded = [f"{Path(reference).name} line {n}: {r['floor_group']} ({r['source']})"
                for n, r in ref_rows if not _is_real(r)]
    columns = [c for c in schedule.columns if c in (real[0][1] if real else {})]
    ref_by_group = {r["floor_group"].strip().upper(): (n, r) for n, r in real}
    uc2_by_group = {(g["group_label"] or g["floor_group"]).strip().upper(): g for g in schedule.groups}
    rows = []

    def status(uc2, ref):
        if uc2 is None:
            return REF_NOT_IN_UC2
        if ref is None:
            return REF_NOT_IN_REFERENCE
        return REF_MATCHED if uc2 == ref else (REF_HIGHER if uc2 > ref else REF_LOWER)

    for key in list(ref_by_group) + [k for k in uc2_by_group if k not in ref_by_group]:
        line, ref = ref_by_group.get(key, (None, None))
        group = uc2_by_group.get(key)
        for column in ["floors"] + columns:
            ref_qty = None if ref is None else int(ref["floors_in_group" if column == "floors" else column])
            uc2_qty = None if group is None else group[column]
            if not ref_qty and not uc2_qty:
                continue
            trace = [] if group is None else schedule.trace(None if column == "floors" else column,
                                                           group["floor_group"], group["group_label"])
            rows.append({"group": key, "sch_column": column, "uc2_qty": uc2_qty, "reference_qty": ref_qty,
                         "difference": (uc2_qty or 0) - (ref_qty or 0), "status": status(uc2_qty, ref_qty),
                         "uc2_source": ", ".join(sorted({c["mapping_id"] for c in trace})) if group else "",
                         "reference_source": f"{Path(reference).name} line {line}" if ref else ""})
    spare_applies = {c: v["spare_applies"] for c, v in schedule.config.columns.items()}
    ref_totals = column_totals_with_spare([r for _, r in real], columns, schedule.config.spare_pct, spare_applies)
    for column in columns:
        ref_total = ref_totals[column]["base"]
        uc2_total = schedule.totals[column]["base"]
        if ref_total or uc2_total:
            rows.append({"group": "TOTAL", "sch_column": column, "uc2_qty": uc2_total, "reference_qty": ref_total,
                         "difference": uc2_total - ref_total, "status": status(uc2_total, ref_total),
                         "uc2_source": "schedule column total", "reference_source": "sum of real SCH rows"})
    for column in columns:
        ref_total = ref_totals[column]["with_spare"]
        uc2_total = schedule.totals[column]["total"]
        if ref_total or uc2_total:
            rows.append({"group": "TOTAL WITH SPARE", "sch_column": column, "uc2_qty": uc2_total,
                         "reference_qty": ref_total, "difference": uc2_total - ref_total,
                         "status": status(uc2_total, ref_total), "uc2_source": "schedule column total with spare",
                         "reference_source": "real SCH rows only, spare on the column total"})
    return {"label": REFERENCE_LABEL, "schedule_label": schedule.config.label, "rows": rows, "excluded": excluded}


# ---------------------------------------------------------------- P+C: base, with spare, costing-sheet quantity

PC_ITEM = "LC-PD360-8M"     # costing-sheet line "(type P+C)": presence and stair detectors priced as one line


def reference_pc_comparison(reference=REFERENCE, uc3_quantities=None, config=None, item_code=PC_ITEM):
    """Beta's SCH reference against the costing-sheet quantity for the P+C line, three figures side by side.

    - real rows only (is_synthetic = False): base and with spare;
    - real + illustrative rows (ILLUSTRATIVE, is_synthetic = True; not Beta data): base and with spare, spare
      applied the same way to every row of a column;
    - the costing-sheet quantity.
    The columns are those whose item mapping names the P+C item (the mapping is a suggestion until Beta confirms
    it; the result says so). Nothing is adjusted to make the figures agree."""
    from uc2 import schedule as sc
    cfg = config or sc.load_config(provenance="listing")
    uc3 = uc3_quantities if uc3_quantities is not None else load_uc3_quantities_csv()
    columns = [c for c, v in cfg.item_map.items() if v["item_code"] == item_code]
    mapping_status = sorted({cfg.item_map[c]["status"] for c in columns})
    spare_applies = {c: v["spare_applies"] for c, v in cfg.columns.items()}
    ref_rows = [r for _, r in _read_reference(reference)]
    real = [r for r in ref_rows if _is_real(r)]
    illustrative = [r for r in ref_rows if not _is_real(r)]

    def figures(rows):
        t = column_totals_with_spare(rows, columns, cfg.spare_pct, spare_applies)
        return {"base": sum(v["base"] for v in t.values()), "with_spare": sum(v["with_spare"] for v in t.values()),
                "by_column": t}
    real_f, all_f, ill_f = figures(real), figures(real + illustrative), figures(illustrative)
    costing = uc3.get(item_code, {}).get("qty")
    costing = int(costing) if costing is not None and costing == int(costing) else costing
    mixed = real_f["with_spare"] + ill_f["base"]
    rows = [
        {"basis": "Real SCH rows only (is_synthetic = False)", "base": real_f["base"],
         "with_spare": real_f["with_spare"], "costing_sheet_qty": costing,
         "difference_with_spare": None if costing is None else costing - real_f["with_spare"]},
        {"basis": "Real + ILLUSTRATIVE rows (is_synthetic = True, not Beta data)", "base": all_f["base"],
         "with_spare": all_f["with_spare"], "costing_sheet_qty": costing,
         "difference_with_spare": None if costing is None else costing - all_f["with_spare"]},
    ]
    notes = [f"Columns: {', '.join(columns)} (item mapping to {item_code}: {', '.join(mapping_status)}).",
             f"Spare {cfg.spare_pct * 100:g}% is applied once per column on the column total, the same way for every "
             "row included.",
             f"Neither basis equals the costing sheet ({costing}). {costing} is reproduced only by giving spare to the "
             f"real rows and not to the illustrative rows ({real_f['with_spare']} + {ill_f['base']} = {mixed}); that "
             "mixes two spare rules in one column, so it is not used anywhere.",
             "The illustrative rows were set by the dataset author so that totals reconcile; they are not Beta's "
             "figures and are not adjusted here."]
    return {"item_code": item_code, "columns": columns, "item_mapping_status": mapping_status, "rows": rows,
            "real": real_f, "real_plus_illustrative": all_f, "illustrative_only": ill_f, "costing_sheet_qty": costing,
            "mixed_basis_not_used": mixed, "notes": notes, "label": REFERENCE_LABEL}


def load_uc3_quantities_csv(path=UC3_SAMPLE_QUANTITIES):
    """{item_code: {"qty": Decimal, "source": text}} from a UC3 quantity file (item_code, qty, ...)."""
    out = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for n, r in enumerate(csv.DictReader(f), start=2):
            code = (r.get("item_code") or "").strip()
            if not code:
                continue
            entry = out.setdefault(code, {"qty": Decimal(0), "source": []})
            entry["qty"] += Decimal(r["qty"])
            entry["source"].append(f"{Path(path).name}:line {n}")
    return {k: {"qty": v["qty"], "source": ", ".join(v["source"])} for k, v in out.items()}


def load_uc3_quote_quantities(db_path, quote_id, con=None):
    """Quantities of a saved UC3 quotation, read read-only from quotes.duckdb (or through an open connection)."""
    sql = "SELECT item_code, qty, line_no FROM erp_quotation_line WHERE quote_id = ? ORDER BY line_no"
    if con is not None:
        rows = con.execute(sql, [quote_id]).fetchall()
    else:
        import duckdb
        own = duckdb.connect(str(db_path), read_only=True)
        try:
            rows = own.execute(sql, [quote_id]).fetchall()
        finally:
            own.close()
    if not rows:
        raise KeyError(f"Quotation {quote_id} has no lines")
    out = {}
    for code, qty, line_no in rows:
        entry = out.setdefault(code, {"qty": Decimal(0), "source": []})
        entry["qty"] += Decimal(str(qty))
        entry["source"].append(f"{quote_id} line {line_no}")
    return {k: {"qty": v["qty"], "source": ", ".join(v["source"])} for k, v in out.items()}


def uc2_item_quantities(schedule):
    """(per confirmed ERP item, unmapped columns). Quantities are column totals including spare."""
    items, unmapped = {}, []
    for column, total in schedule.totals.items():
        if total["total"] <= 0:
            continue
        trace = schedule.trace(column)
        detail = {"column": column, "total": total["total"], "base": total["base"], "spare": total["spare"],
                  "mapping_ids": sorted({c["mapping_id"] for c in trace}),
                  "drawings": sorted({f"{c['drawing_no']} / {c['level']}" for c in trace})}
        entry = schedule.config.item_map.get(column)
        if entry and entry["status"] == "confirmed" and entry["item_code"]:
            item = items.setdefault(entry["item_code"], {"qty": 0, "columns": []})
            item["qty"] += total["total"]
            item["columns"].append(detail)
        else:
            status = (f"item mapping unconfirmed (suggested {entry['item_code']})" if entry and entry["item_code"]
                      else "no item mapping")
            unmapped.append(dict(detail, item_map_status=status))
    return items, unmapped


def _uc2_source(columns):
    return "; ".join(f"{c['column']} {c['base']} + spare {c['spare']} = {c['total']} "
                     f"[{', '.join(c['mapping_ids'])}]" for c in columns)


def reconcile(schedule, uc3_quantities):
    """Compare per ERP item. Returns {"rows", "label", "open_exceptions", "notes"}."""
    items, unmapped = uc2_item_quantities(schedule)
    rows = []
    for code in sorted(set(items) | set(uc3_quantities)):
        uc2 = items.get(code)
        uc3 = uc3_quantities.get(code)
        uc2_qty = Decimal(uc2["qty"]) if uc2 else None
        uc3_qty = uc3["qty"] if uc3 else None
        if uc2 is None:
            status = UC3_ONLY
        elif uc3 is None:
            status = UC2_ONLY
        elif uc3_qty == uc2_qty:
            status = MATCHED
        else:
            status = UC3_EXCESS if uc3_qty > uc2_qty else UC3_SHORTAGE
        rows.append({"item_code": code, "uc2_qty": uc2_qty, "uc3_qty": uc3_qty,
                     "difference": (uc3_qty or 0) - (uc2_qty or 0), "status": status,
                     "status_text": STATUS_TEXT[status],
                     "uc2_source": _uc2_source(uc2["columns"]) if uc2 else "",
                     "uc3_source": uc3["source"] if uc3 else ""})
    for c in unmapped:
        rows.append({"item_code": "", "uc2_qty": Decimal(c["total"]), "uc3_qty": None, "difference": None,
                     "status": UNMAPPED, "status_text": f"{STATUS_TEXT[UNMAPPED]}: {c['item_map_status']}",
                     "uc2_source": _uc2_source([c]), "uc3_source": ""})
    notes = []
    if schedule.exceptions:
        notes.append(f"{len(schedule.exceptions)} approved-count row(s) are not in the schedule (see exceptions); "
                     "UC2 quantities are incomplete until they are resolved.")
    if not schedule.has_rows:
        notes.append("No confirmed schedule rows: every UC3 item shows as not covered by UC2.")
    return {"rows": rows, "label": schedule.config.label, "open_exceptions": len(schedule.exceptions),
            "notes": notes}
