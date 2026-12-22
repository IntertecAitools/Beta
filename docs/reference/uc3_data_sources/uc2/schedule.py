"""UC2 phase 3: SCH schedule generator (deterministic, rule-based).

approved counts (phase 1) + confirmed floor mappings (phase 2) + confirmed symbol / room mappings
    -> SCH schedule by floor group and column, with spare per applicable column.

Only confirmed configuration is used. Anything not confirmed (a level without a confirmed mapping, a symbol
without a confirmed SCH column, a detector without a confirmed room classification) is kept as an exception
with its full quantity, so nothing disappears and nothing is assumed.

A configuration set is a folder with the files below. The project set is uc2/config (with the approved counts
in uc2/data); synthetic examples live in their own folders under uc2/examples and never mix with it.
"""
import csv
import io
import re
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

from uc2 import approved_counts as ac
from uc2 import floor_mapping as fm

ROOT = Path(__file__).parent
PROJECT_CONFIG = ROOT / "config"
SPARE_VALUES = ("yes", "no", "unconfirmed")
STATUSES = ("confirmed", "unconfirmed")
SCOPES = ("sch", "not_in_sch")
DEMO_MARKER = "DEMO_SCENARIO.txt"      # a configuration folder holding this file is the DEMO scenario (never REAL)
DEMO_PROVENANCE_PREFIX = "DEMO"
WHOLE = re.compile(r"^\d+$")

# exception types
LEVEL_NOT_MAPPED = "level_not_mapped"
UNSUPPORTED_SYMBOL = "unsupported_symbol"
SYMBOL_UNCONFIRMED = "symbol_mapping_unconfirmed"
NEEDS_CLASSIFICATION = "needs_room_classification"


class ScheduleConfigError(ValueError):
    """A schedule configuration file is missing columns or holds invalid values."""


def _read(path, required):
    path = Path(path)
    text = path.read_text("utf-8-sig") if path.exists() else ""
    reader = csv.DictReader(io.StringIO(text))
    if not path.exists():
        raise ScheduleConfigError(f"{path.name} not found in {path.parent}")
    missing = [c for c in required if c not in (reader.fieldnames or [])]
    if missing:
        raise ScheduleConfigError(f"{path.name} is missing column(s): {', '.join(missing)}")
    rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in reader]
    return [r for r in rows if any(r.values())]


@dataclass
class ScheduleConfig:
    label: str                    # "PROJECT" or e.g. "SYNTHETIC EXAMPLE - not customer-approved"
    folder: Path
    columns: dict                 # column -> {"description", "spare_applies", "basis"} in schedule order
    symbol_map: dict              # symbol -> {"sch_column", "detector_family", "status", "basis"}
    classification: list          # room classification rows
    spare_pct: Decimal
    item_map: dict                # sch_column -> {"item_code", "status", "basis"}
    floor_groups_file: Path
    floor_mapping_file: Path
    approved_counts_file: Path
    provenance: str = ""          # REAL / STAND-IN / SYNTHETIC / UNVERIFIED, from evidence (uc1a_import.classify)
    provenance_basis: str = ""
    scenario: str = "REAL"        # REAL (project) or DEMO (config/demo_scenario: mappings NOT confirmed by Beta)

    @property
    def is_synthetic(self):
        return "SYNTHETIC" in self.label.upper() or self.provenance.upper().startswith("SYNTHETIC")

    @property
    def is_demo(self):
        return self.scenario == "DEMO"


def load_config(folder=PROJECT_CONFIG, approved_counts_file=None, label="PROJECT", provenance=None):
    """Load and validate one configuration set. Raises ScheduleConfigError listing every problem."""
    folder = Path(folder)
    errors = []
    columns = {}
    for r in _read(folder / "sch_columns.csv", ["column", "description", "spare_applies", "basis"]):
        if r["column"] in columns:
            errors.append(f"sch_columns.csv lists {r['column']} twice")
        if r["spare_applies"].lower() not in SPARE_VALUES:
            errors.append(f"sch_columns.csv: spare_applies '{r['spare_applies']}' for {r['column']} must be "
                          f"one of {', '.join(SPARE_VALUES)}")
        columns[r["column"]] = dict(r, spare_applies=r["spare_applies"].lower())

    symbol_map = {}
    for r in _read(folder / "sch_symbol_map.csv", ["symbol", "sch_column", "detector_family", "status", "basis"]):
        if r["symbol"] in symbol_map:
            errors.append(f"sch_symbol_map.csv lists {r['symbol']} twice")
        if r["status"].lower() not in STATUSES:
            errors.append(f"sch_symbol_map.csv: status '{r['status']}' for {r['symbol']} is not valid")
        if r["sch_column"] and r["sch_column"] not in columns:
            errors.append(f"sch_symbol_map.csv: {r['symbol']} -> unknown column {r['sch_column']}")
        scope = (r.get("scope") or "sch").lower()            # optional column: sch (default) | not_in_sch
        if scope not in SCOPES:
            errors.append(f"sch_symbol_map.csv: scope '{r.get('scope')}' for {r['symbol']} must be sch or not_in_sch")
        if scope == "not_in_sch" and r["sch_column"]:
            errors.append(f"sch_symbol_map.csv: {r['symbol']} is not_in_sch but names column {r['sch_column']}")
        symbol_map[r["symbol"]] = dict(r, status=r["status"].lower(), scope=scope)

    classification = []
    for n, r in enumerate(_read(folder / "room_classification.csv",
                                ["drawing_no", "level", "symbol", "sch_column", "qty", "status", "source"]), start=2):
        if r["sch_column"] not in columns:
            errors.append(f"room_classification.csv line {n}: unknown column '{r['sch_column']}'")
        if not WHOLE.match(r["qty"]):
            errors.append(f"room_classification.csv line {n}: qty '{r['qty']}' must be a whole number")
        if r["status"].lower() not in STATUSES:
            errors.append(f"room_classification.csv line {n}: status '{r['status']}' is not valid")
        classification.append(dict(r, status=r["status"].lower(), line=n))

    settings = {r["setting"]: r["value"] for r in _read(folder / "schedule_settings.csv", ["setting", "value"])}
    try:
        spare_pct = Decimal(settings.get("spare_pct", ""))
        if not 0 <= spare_pct < 1:
            raise ValueError
    except Exception:
        errors.append(f"schedule_settings.csv: spare_pct '{settings.get('spare_pct')}' must be a fraction 0 to <1")
        spare_pct = Decimal(0)

    item_map = {}
    for r in _read(folder / "sch_item_map.csv", ["sch_column", "item_code", "status", "basis"]):
        if r["sch_column"] not in columns:
            errors.append(f"sch_item_map.csv: unknown column {r['sch_column']}")
        if r["status"].lower() not in STATUSES:
            errors.append(f"sch_item_map.csv: status '{r['status']}' for {r['sch_column']} is not valid")
        if r["sch_column"] in item_map:
            errors.append(f"sch_item_map.csv lists {r['sch_column']} twice")
        item_map[r["sch_column"]] = dict(r, status=r["status"].lower())

    if errors:
        raise ScheduleConfigError("; ".join(errors))
    counts_file = Path(approved_counts_file) if approved_counts_file else (
        ac.APPROVED_COUNTS if folder == PROJECT_CONFIG else folder / "approved_counts.csv")
    if provenance is None:   # decided from the approved-count file's content, never from the label
        from uc2 import uc1a_import
        data = counts_file.read_bytes() if counts_file.exists() else b""
        try:   # the rows are needed for the content markers (SYN- drawings, SYNTHETIC sources)
            loaded = ac.load_approved_counts(data) if data else ac.LoadResult()
            rows = loaded.rows + [r["row"] for r in loaded.rejected]
        except ac.ApprovedCountError:
            rows = []
        provenance, basis = uc1a_import.classify(data, rows)
    else:
        basis = "given by the caller (uploaded file classified on import)"
    scenario = "DEMO" if (folder / DEMO_MARKER).exists() else "REAL"
    if scenario == "DEMO" and not provenance.startswith(DEMO_PROVENANCE_PREFIX):
        provenance = f"{DEMO_PROVENANCE_PREFIX} ({provenance or 'unknown'})"   # never REAL, whatever the input
    return ScheduleConfig(label, folder, columns, symbol_map, classification, spare_pct, item_map,
                          folder / "floor_groups.csv", folder / "floor_mapping.csv", counts_file,
                          provenance, basis, scenario)


# ---------------------------------------------------------------- schedule

@dataclass
class Schedule:
    config: ScheduleConfig
    groups: list = field(default_factory=list)          # [{"floor_group", "group_label", "floors", ...columns}]
    totals: dict = field(default_factory=dict)          # column -> {"base", "spare", "total", "spare_status"}
    contributions: list = field(default_factory=list)   # one row per mapping x column x source row
    exceptions: list = field(default_factory=list)      # approved rows that could not be scheduled
    notes: list = field(default_factory=list)
    approved_rows: list = field(default_factory=list)
    mapping: object = None
    out_of_scope: list = field(default_factory=list)    # confirmed 'not in SCH' rows (e.g. luminaires), listed

    @property
    def columns(self):
        return list(self.config.columns)

    @property
    def has_rows(self):
        return bool(self.contributions)

    def trace(self, column=None, floor_group=None, group_label=None):
        """Drill-down: the contributions behind a total, a group or a cell."""
        return [c for c in self.contributions
                if (column is None or c["sch_column"] == column)
                and (floor_group is None or c["floor_group"] == floor_group)
                and (group_label is None or c["group_label"] == group_label)]

    def unplaced(self):
        """Conservation check: approved rows (qty > 0) neither fully placed nor listed as an exception."""
        listed = {e["source"] for e in self.exceptions} | {o["source"] for o in self.out_of_scope}
        placed = {}
        for c in self.contributions:
            key = (c["source"], c["mapping_id"])
            placed[key] = placed.get(key, 0) + c["qty_per_floor"]
        missing = []
        for r in self.approved_rows:
            if r["approved_count"] <= 0 or r["source"] in listed:
                continue
            per_mapping = [v for (src, _), v in placed.items() if src == r["source"]]
            if not per_mapping or any(v != r["approved_count"] for v in per_mapping):
                missing.append(r["source"])
        return missing


def _placements(row, cfg):
    """(column, qty_per_floor, basis) list for one approved row, or (None, exception_type, reason)."""
    entry = cfg.symbol_map.get(row["symbol"])
    if entry is None:
        return None, UNSUPPORTED_SYMBOL, "symbol has no SCH column in sch_symbol_map.csv"
    if entry["status"] != "confirmed" and entry.get("scope") == "not_in_sch":
        return None, SYMBOL_UNCONFIRMED, "'not in SCH' is not confirmed"
    if entry["status"] != "confirmed":
        target = entry["sch_column"] or f"the {entry['detector_family']} family"
        return None, SYMBOL_UNCONFIRMED, f"mapping to {target} is not confirmed"
    if entry["sch_column"]:
        return [(entry["sch_column"], row["approved_count"], "sch_symbol_map.csv")], None, None
    rows = [c for c in cfg.classification if c["status"] == "confirmed"
            and (c["drawing_no"], c["level"], c["symbol"]) == (row["drawing_no"], row["level"], row["symbol"])]
    covered = sum(int(c["qty"]) for c in rows)
    if not rows:
        return None, NEEDS_CLASSIFICATION, (f"{row['symbol']} ({entry['detector_family']}) needs a room type "
                                            "to choose its SCH column; no confirmed room classification")
    if covered != row["approved_count"]:
        return None, NEEDS_CLASSIFICATION, (f"room classification covers {covered} of {row['approved_count']}")
    return [(c["sch_column"], int(c["qty"]), f"room_classification.csv line {c['line']}")
            for c in rows if int(c["qty"])], None, None


def build_schedule(cfg, approved=None, mapping=None):
    """Build the SCH schedule for a configuration set. Pure: reads only the set's own files."""
    approved = approved or ac.load_approved_counts(cfg.approved_counts_file)
    if not approved.ok:
        raise ScheduleConfigError(f"{len(approved.rejected)} approved-count row(s) are rejected; fix them first")
    if mapping is None:
        groups_cfg = fm.load_floor_groups(cfg.floor_groups_file)
        levels = {(r["drawing_no"], r["level"]) for r in approved.rows}
        mapping = fm.validate_mapping(cfg.floor_mapping_file, groups_cfg, levels)
    sched = Schedule(cfg, approved_rows=approved.rows, mapping=mapping)

    status = {(l["drawing_no"], l["level"]): l for l in mapping.levels}
    confirmed = {}
    for r in mapping.rows:
        if r.confirmed and not r.errors:
            confirmed.setdefault(r.level_key, []).append(r)
    for key, level in status.items():
        unconfirmed = [m for m in level["mapping_ids"] if m not in {r["mapping_id"] for r in confirmed.get(key, [])}]
        if level["status"] == fm.MAPPED and unconfirmed:
            sched.notes.append(f"{key[0]} / {key[1]}: mapping(s) {', '.join(unconfirmed)} not confirmed; "
                               "their floors are not scheduled")

    for overlap in getattr(mapping, "cross_drawing", []):
        sched.notes.append(f"Possible double count (warning, not rejected): {overlap['message']}")
    if getattr(mapping, "unchecked", []):
        sched.notes.append(f"Confirmed mapping(s) without floors_list, so overlaps across drawings could not be "
                           f"checked: {', '.join(mapping.unchecked)}")

    for row in approved.rows:
        if row["approved_count"] <= 0:
            continue
        entry = cfg.symbol_map.get(row["symbol"])
        if entry and entry.get("scope") == "not_in_sch" and entry["status"] == "confirmed":
            sched.out_of_scope.append({"drawing_no": row["drawing_no"], "level": row["level"], "symbol": row["symbol"],
                                       "description": row["description"], "qty_per_floor": row["approved_count"],
                                       "source": row["source"], "basis": entry["basis"]})
            continue
        key = (row["drawing_no"], row["level"])
        reasons = []
        level = status.get(key)
        if level is None or level["status"] != fm.MAPPED:
            reasons.append((LEVEL_NOT_MAPPED, f"drawing level is {level['status'] if level else fm.MISSING}"))
        placements, kind, why = _placements(row, cfg)
        if placements is None:
            reasons.append((kind, why))
        if reasons:
            sched.exceptions.append({"type": reasons[0][0], "drawing_no": row["drawing_no"], "level": row["level"],
                                     "symbol": row["symbol"], "description": row["description"],
                                     "qty_per_floor": row["approved_count"], "source": row["source"],
                                     "reasons": "; ".join(f"{k}: {w}" for k, w in reasons)})
            continue
        for m in confirmed[key]:
            floors = int(m["floors_represented"])
            for column, qty, basis in placements:
                sched.contributions.append({
                    "sch_column": column, "floor_group": m["floor_group"], "group_label": m["group_label"],
                    "mapping_id": m["mapping_id"], "floors_represented": floors, "floors_list": m["floors_list"],
                    "drawing_no": row["drawing_no"], "level": row["level"], "symbol": row["symbol"],
                    "qty_per_floor": qty, "qty": qty * floors, "source": row["source"], "column_basis": basis})

    order = []
    for r in mapping.rows:                                  # groups in mapping-file order
        k = (r["floor_group"], r["group_label"])
        if r.confirmed and not r.errors and k not in order and any(
                (c["floor_group"], c["group_label"]) == k for c in sched.contributions):
            order.append(k)
    for floor_group, label in order:
        mids = sorted({c["mapping_id"] for c in sched.contributions
                       if (c["floor_group"], c["group_label"]) == (floor_group, label)})
        floors = sum(int(r["floors_represented"]) for r in mapping.rows if r["mapping_id"] in mids)
        group = {"floor_group": floor_group, "group_label": label, "floors": floors, "mapping_ids": mids}
        for column in cfg.columns:
            group[column] = sum(c["qty"] for c in sched.trace(column, floor_group, label))
        sched.groups.append(group)

    for column, spec in cfg.columns.items():
        base = sum(c["qty"] for c in sched.trace(column))
        if spec["spare_applies"] == "yes":   # once per column, on the whole column total (every row alike)
            total = apply_spare(base, cfg.spare_pct)
            spare_status = f"{cfg.spare_pct * 100:g}% applied, rounded up"
        elif spec["spare_applies"] == "unconfirmed":
            total, spare_status = base, "spare not confirmed: none applied"
        else:
            total, spare_status = base, "no spare for this column"
        sched.totals[column] = {"base": base, "spare": total - base, "total": total, "spare_status": spare_status}
    return sched


def apply_spare(base, pct):
    """ceil(base x (1 + pct)), the documented rule (BRD FR-2-03)."""
    return int((Decimal(base) * (1 + Decimal(pct))).to_integral_value(rounding=ROUND_CEILING))
