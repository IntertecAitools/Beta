"""Source registry: every data source the app uses, with its certification class.

Row counts and per-class breakdowns are computed from the files on every call;
nothing here is a hard-coded result.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from .repository import FILE_PATHS, TABLE_PATHS, DataRepository, MissingSourceError

CERT = {
    "beta_certified": "Beta-certified (lab-tested catalogue data)",
    "from_certified": "Computed with Beta's method from Beta-certified points (interpolated, extrapolated or estimated); not itself certified",
    "beta_data": "Beta's own data (real, not a certification)",
    "intertec_derived": "Intertec-derived, NOT Beta-certified",
    "stand_in": "Stand-in drafted by Intertec, to be replaced by Beta's input",
    "synthetic": "Synthetic (generated, fixed seed)",
    "illustrative": "Illustrative, confirm with Beta",
    "demo_default": "Demo default, source unverified",
}

PERF_STATUS = {"Tested": "beta_certified", "Derived": "intertec_derived", "Stand-in": "stand_in"}


def _by(col: str, mapping: dict) -> Callable[[pd.DataFrame], pd.Series]:
    def f(df: pd.DataFrame) -> pd.Series:
        unknown = set(df[col].astype(str)) - set(map(str, mapping))
        if unknown:
            raise ValueError(f"Unclassified values in {col}: {sorted(unknown)}")
        return df[col].astype(str).map({str(k): v for k, v in mapping.items()})
    return f


def _const(cls: str) -> Callable[[pd.DataFrame], pd.Series]:
    return lambda df: pd.Series([cls] * len(df), index=df.index)


# id, title, used by, classifier, note
SOURCES: list[tuple[str, str, str, Callable, str]] = [
    ("answer_key_counts", "Stand-in drawings: answer key per level", "UC1A",
     _const("stand_in"), "Synthetic drawings SH-EL-LT-L07 / B01 with planted traps; replaced by Beta's complex drawings and counts"),
    ("answer_key_building_totals", "Stand-in drawings: building totals", "UC1A", _const("stand_in"), ""),
    ("upload_limits", "Upload limits proposal", "UC1A", _const("stand_in"), "Proposal pending Beta (BRD Q9)"),
    ("upload_sample_sizes", "Beta's sample file sizes", "UC1A", _const("beta_data"), "Evidence for the limits proposal"),
    ("performance", "Combined performance data", "UC1B",
     _by("data_status", PERF_STATUS), "Tested rows from Beta's catalogue PDFs; 176 grille rows derived by Intertec; louvers and perforated grilles are stand-ins"),
    ("performance_families", "Product families and data coverage", "UC1B", _const("stand_in"), ""),
    ("selection_method", "Selection method", "UC1B", _const("stand_in"), "Method as Beta described it in the meeting, written down by Intertec"),
    ("selection_screens_fields", "Selection screens and fields", "UC1B", _const("stand_in"), "As shown in the meeting; replaced by access to the Beta Selection Software"),
    ("selection_reference_runs", "80 reference selections", "UC1B", _const("stand_in"),
     "Expected answers computed by Intertec's selection_engine.py, not by Beta's software"),
    ("outlet_schedule", "Outlet schedule, Tower B L09-14 (specimen 1)", "UC1B / UC2", _const("beta_data"), ""),
    ("model_map", "Consultant type to Beta model map", "UC1B", _const("beta_data"), "Learned from Beta's specimens"),
    ("selection_line", "Beta's completed selections (specimen 3)", "UC1B", _const("beta_data"), ""),
    ("request_line", "Consultant schedule, level 1 (specimen 2)", "UC1B", _const("beta_data"), ""),
    ("floor_schedule", "SCH floor schedule, tower SP-01", "UC2",
     _by("is_synthetic", {False: "beta_data", True: "illustrative"}), "Real rows reproduce Beta's SCH tab; basement and podium rows are illustrative"),
    ("layout_proposal", "Sensor layout proposals", "UC2 (reference)",
     _by("is_synthetic", {False: "beta_data", True: "synthetic"}), "LAY00001 is Beta's 9 P + 2 C typical floor; the rest is simulated"),
    ("drawing", "Drawing register (dsg_drawing)", "Reference (not read by any screen)",
     lambda df: df["drawing_id"].isin([f"DWG-{i:04d}" for i in range(1, 6)]).map({True: "beta_data", False: "synthetic"}),
     "_manifest.csv: DWG-0001 to DWG-0005 are Beta's real sample-pack files; the rest are fictional (PR0001 = Saffron Heights, D-83)"),
    ("salesrep", "Sales reps", "Reference (not read by any screen)", _const("synthetic"),
     "_manifest.csv: simulated ERP extract, placeholder names"),
    ("ptl_partner", "Partners (partner portal)", "UC4", _by("is_synthetic", {True: "synthetic"}), "Placeholder partner names; simulated portal"),
    ("ptl_request", "Partner requests (330)", "UC4 / UC5", _by("is_synthetic", {True: "synthetic"}), "Simulated portal history (baseline, manual handling)"),
    ("ptl_request_missing_field", "Missing fields per partner request", "UC4 / UC5", _const("synthetic"),
     "_manifest.csv: partner portal (simulated)"),
    ("uc4_required_fields", "Required fields per scope", "UC4", _const("intertec_derived"),
     "Derived by Intertec from the observed missing fields; Beta's list not supplied (INT-20)"),
    ("uc4_routing", "Routing of complete requests", "UC4", _const("stand_in"), "Demo rule (INT-23); Beta's routing not supplied"),
    ("ast_user", "Assistant users and access flags", "UC5", _by("is_synthetic", {True: "synthetic"}), "Placeholder names"),
    ("ast_question_bank", "Question bank (20)", "UC5", _const("stand_in"),
     "Intertec's draft in Beta's words; Beta's own list replaces it (BRD Q6)"),
    ("ast_query_log", "Assistant query log (simulated history)", "UC5", _const("synthetic"),
     "scenario pov_simulated: generated usage, not measured accuracy"),
    ("uc5_access_rules", "Which bank questions need margin or all-customer access", "UC5", _const("intertec_derived"),
     "Derived from the simulated query log (INT-34)"),
    ("uc5_user_salesrep", "Assistant user to sales rep link", "UC5", _const("stand_in"), "Demo rule (INT-31); not in ast_user"),
    ("quotation_header", "Quotation history (ERP)", "UC5", _by("is_synthetic", {True: "synthetic"}), "Simulated ERP extract"),
    ("quotation_line", "Quotation lines (ERP)", "UC5", _const("synthetic"), "_manifest.csv: simulated ERP extract"),
    ("sales_order", "Sales orders (ERP)", "UC5", _by("is_synthetic", {True: "synthetic"}), "Simulated ERP extract"),
    ("invoice", "Invoices (ERP)", "UC5", _by("is_synthetic", {True: "synthetic"}), "Simulated ERP extract"),
    ("purchase_order", "Purchase orders (ERP)", "UC5", _by("is_synthetic", {True: "synthetic"}), "Simulated ERP extract"),
    ("stock_on_hand", "Stock on hand, snapshot 30 Nov 2026 (ERP)", "UC5", _by("is_synthetic", {True: "synthetic"}),
     "Simulated ERP extract"),
    ("item_master", "Item master", "UC3",
     lambda df: (df.price_source == "Beta costing sheet").map({True: "beta_data", False: "synthetic"}),
     "Seven lighting-control rates are from Beta's costing sheet; all other prices synthetic"),
    ("costing_fields", "Costing fields", "UC3", _const("stand_in"), "Drafted from Beta's costing sheet and the meeting (BRD Q13)"),
    ("approval_matrix", "Approval matrix AP-01 to AP-08", "UC3", _const("stand_in"), "Draft approval rules (BRD Q13)"),
    ("customer", "Customers", "UC3", _const("synthetic"), "Fictional names"),
    ("project", "Projects", "UC3",
     _by("is_synthetic", {False: "beta_data", True: "synthetic"}), "SP-01 to SP-07 are Beta's sample packs"),
    ("demo_quantity_defaults", "Related-item quantities for SP-01", "UC3", _const("demo_default"),
     "Given by the product owner from the earlier demo; not confirmed as Beta's BOQ"),
    ("interpretations", "Intertec interpretations", "All", _const("stand_in"), "See DECISIONS.md; each to confirm with Beta"),
    ("schedule_model_coverage", "Which performance table checks each Beta model (schedule mode)", "UC1B", _const("stand_in"),
     "INT-08; follows performance_families.csv, to confirm with Beta"),
    ("schedule_column_synonyms", "Schedule column headings recognised", "UC1B", _const("stand_in"), "Written by Intertec (FR-1B-07)"),
    ("open_questions", "Open questions raised during the build", "All", _const("stand_in"), "Also in DECISIONS.md"),
    ("sch_columns", "SCH column to item mapping and spare rule", "UC2 / UC3", _const("stand_in"),
     "INT-04, INT-05, INT-12; spare per column from BRD FR-2-03"),
    ("costing_reference_quantities", "Costing-sheet quantities used by the UC2 reconciliation", "UC2",
     lambda df: df["class"], "513 and 159 quoted from the BRD (Beta's costing sheet); 2 is a demo default"),
    ("costing_settings", "Costing settings (margin, T&C, VAT, currency, spare)", "UC2 / UC3", lambda df: df["class"],
     "Each setting cites costing_fields.csv or the BRD"),
    ("approval_limits", "Approval matrix as machine-readable limits", "UC3", _const("stand_in"),
     "Intertec translation of approval_matrix.csv (INT-01, INT-02); ported from the earlier POC"),
    ("approver_roles", "Approver ranks and steps", "UC3", _const("stand_in"),
     "Intertec translation of approval_matrix.csv (INT-01); ported from the earlier POC"),
    ("demo_scenarios", "Demo scenarios S1-S9", "UC3", _const("illustrative"),
     "Expected by the earlier POC, assumption, not Beta data"),
    ("demo_scenario_lines", "Demo scenario lines S1-S9", "UC3", _const("illustrative"),
     "Expected by the earlier POC, assumption, not Beta data; LCP/cable 52/58 per F1"),
]


# Data folders read as files (not tables): id in FILE_PATHS, title, used by, class, note.
# The counter (docs/beta/counter), selection_engine.py and the BRD are code or documents, not datasets.
FILE_SOURCES: list[tuple[str, str, str, str, str]] = [
    ("drawings_dir", "Stand-in drawings SH-EL-LT-L07 and B01 (DXF, PDF, previews)", "UC1A", "stand_in",
     "Fictional Saffron Heights, PR0001 in the demo dataset (D-83); synthetic, with answer keys; not Beta's drawings"),
]


def registry_gaps(repo: DataRepository, tables: dict | None = None, sources: list | None = None,
                  file_sources: list | None = None) -> list[str]:
    """Every dataset the app reads must be in the registry, exist, and have a known source type. [] when all is well."""
    tables = TABLE_PATHS if tables is None else tables
    sources = SOURCES if sources is None else sources
    file_sources = FILE_SOURCES if file_sources is None else file_sources
    gaps = []
    by_id = {x[0]: x for x in sources}
    for name in tables:
        if name not in by_id:
            gaps.append(f"{name}: used by the app but has no source type in the registry")
            continue
        try:
            df = repo.table(name)
        except MissingSourceError as e:
            gaps.append(f"{name}: missing ({e})")
            continue
        try:
            classes = set(by_id[name][3](df))
        except Exception as e:                          # noqa: BLE001 - an unclassified value is a gap
            gaps.append(f"{name}: cannot classify ({e})")
            continue
        if not classes or not classes <= set(CERT):
            gaps.append(f"{name}: source type {sorted(map(str, classes))} not in {sorted(CERT)}")
    for name in sorted(set(by_id) - set(tables)):
        gaps.append(f"{name}: in the registry but the app has no such table")
    for fid, _t, _u, cls, _n in file_sources:
        if cls not in CERT:
            gaps.append(f"{fid}: source type {cls!r} unknown")
        try:
            path = repo._resolve(FILE_PATHS[fid]) if hasattr(repo, "_resolve") else None
        except KeyError:
            gaps.append(f"{fid}: not a file the app reads")
            continue
        if path is not None and (not path.exists() or (path.is_dir() and not any(path.iterdir()))):
            gaps.append(f"{fid}: missing ({path})")
    return gaps


def source_registry(repo: DataRepository) -> list[dict]:
    out = []
    for sid, title, used_by, classify, note in SOURCES:
        df = repo.table(sid)
        classes = classify(df)
        counts = classes.value_counts()
        out.append(dict(
            id=sid, title=title, used_by=used_by, location=repo.location(sid), rows=int(len(df)), note=note,
            breakdown=[dict(**{"class": c}, label=CERT[c], rows=int(n)) for c, n in counts.items()],
        ))
    for fid, title, used_by, cls, note in FILE_SOURCES:
        files = sorted(x for x in repo.file_path(fid).iterdir() if x.is_file() and not x.name.endswith(".csv"))
        out.append(dict(id=fid, title=title, used_by=used_by, location=repo.location(fid), rows=len(files), note=note,
                        breakdown=[dict(**{"class": cls}, label=CERT[cls], rows=len(files))]))
    return out
