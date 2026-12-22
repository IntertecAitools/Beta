"""Data access layer.

All reference data is read through a DataRepository. LocalFileRepository reads the
CSV files shipped in docs/beta (and the few app-owned inputs in demo_inputs/).
A PRISM IDP (Trino) repository could implement the same interface later; it is
deliberately not built here.
"""
from __future__ import annotations

import re

import csv
from abc import ABC, abstractmethod
from functools import lru_cache
from pathlib import Path

import pandas as pd

from . import config

STAND_IN = "Beta_Stand_In_Pack/stand_in"
DATASET = "Beta_PRISM_Demo_Dataset_1/data"

# logical table name -> path relative to DOCS_DIR (or "app:" for app-owned inputs)
TABLE_PATHS: dict[str, str] = {
    # stand-in pack (Beta still owes the real versions)
    "performance": f"{STAND_IN}/combined_performance_data.csv",
    "performance_families": f"{STAND_IN}/performance_families.csv",
    "selection_method": f"{STAND_IN}/selection_method.csv",
    "selection_reference_runs": f"{STAND_IN}/selection_reference_runs.csv",
    "selection_screens_fields": f"{STAND_IN}/selection_screens_fields.csv",
    "approval_matrix": f"{STAND_IN}/approval_matrix.csv",
    "costing_fields": f"{STAND_IN}/costing_fields.csv",
    "upload_limits": f"{STAND_IN}/upload_limits_proposal.csv",
    "upload_sample_sizes": f"{STAND_IN}/upload_sample_file_sizes.csv",
    "answer_key_counts": f"{STAND_IN}/drawings/answer_key_counts.csv",
    "answer_key_building_totals": f"{STAND_IN}/drawings/answer_key_building_totals.csv",
    # demo dataset
    "floor_schedule": f"{DATASET}/design_1a/dsg_floor_schedule.csv",
    "layout_proposal": f"{DATASET}/design_1a/dsg_layout_proposal.csv",
    "drawing": f"{DATASET}/design_1a/dsg_drawing.csv",
    "item_master": f"{DATASET}/adam_erp/erp_item_master.csv",
    "customer": f"{DATASET}/adam_erp/erp_customer.csv",
    "project": f"{DATASET}/adam_erp/erp_project.csv",
    "salesrep": f"{DATASET}/adam_erp/erp_salesrep.csv",
    "outlet_schedule": f"{DATASET}/selection_1b/sel_outlet_schedule.csv",
    "model_map": f"{DATASET}/selection_1b/sel_model_map.csv",
    "selection_line": f"{DATASET}/selection_1b/sel_selection_line.csv",
    "request_line": f"{DATASET}/selection_1b/sel_request_line.csv",
    # app-owned inputs (given by the product owner, not by Beta)
    # UC4 partner portal and UC5 ERP assistant (synthetic) and the rest of the synthetic ERP
    "ptl_partner": f"{DATASET}/partner_portal/ptl_partner.csv",
    "ptl_request": f"{DATASET}/partner_portal/ptl_request.csv",
    "ptl_request_missing_field": f"{DATASET}/partner_portal/ptl_request_missing_field.csv",
    "ast_user": f"{DATASET}/erp_assistant/ast_user.csv",
    "ast_question_bank": f"{DATASET}/erp_assistant/ast_question_bank.csv",
    "ast_query_log": f"{DATASET}/erp_assistant/ast_query_log.csv",
    "quotation_header": f"{DATASET}/adam_erp/erp_quotation_header.csv",
    "quotation_line": f"{DATASET}/adam_erp/erp_quotation_line.csv",
    "sales_order": f"{DATASET}/adam_erp/erp_sales_order.csv",
    "invoice": f"{DATASET}/adam_erp/erp_invoice.csv",
    "purchase_order": f"{DATASET}/adam_erp/erp_purchase_order.csv",
    "stock_on_hand": f"{DATASET}/adam_erp/erp_stock_on_hand.csv",
    "uc4_required_fields": "app:uc4_required_fields.csv",
    "uc4_routing": "app:uc4_routing.csv",
    "uc5_access_rules": "app:uc5_access_rules.csv",
    "uc5_user_salesrep": "app:uc5_user_salesrep.csv",
    "demo_quantity_defaults": "app:demo_quantity_defaults.csv",
    "interpretations": "app:interpretations.csv",
    "schedule_model_coverage": "app:schedule_model_coverage.csv",
    "schedule_column_synonyms": "app:schedule_column_synonyms.csv",
    "open_questions": "app:open_questions.csv",
    "sch_columns": "app:sch_columns.csv",
    "costing_reference_quantities": "app:costing_reference_quantities.csv",
    "costing_settings": "app:costing_settings.csv",
    "approval_limits": "app:approval_limits.csv",
    "approver_roles": "app:approver_roles.csv",
    "demo_scenarios": "app:demo_scenarios.csv",
    "demo_scenario_lines": "app:demo_scenario_lines.csv",
}

FILE_PATHS: dict[str, str] = {
    "drawings_dir": f"{STAND_IN}/drawings",
    "selection_engine": f"{STAND_IN}/selection_engine.py",
    "counter_dir": "counter",
    "brd": "Beta_Industrial___AI_Demo_Platform_on_PRISM_IDP_Business_Requirements_1_1.docx",
}


class DataRepository(ABC):
    """What the application needs from a data source."""

    @abstractmethod
    def table(self, name: str) -> pd.DataFrame: ...

    @abstractmethod
    def rows(self, name: str) -> list[dict[str, str]]: ...

    @abstractmethod
    def location(self, name: str) -> str:
        """Human-readable location of a table or file (for the Data & rules page)."""

    @abstractmethod
    def file_path(self, name: str) -> Path: ...

    def table_names(self) -> list[str]:
        return list(TABLE_PATHS)


class MissingSourceError(FileNotFoundError):
    pass


class LocalFileRepository(DataRepository):
    def __init__(self, docs_dir: Path | None = None, app_inputs_dir: Path | None = None):
        self.docs_dir = Path(docs_dir or config.DOCS_DIR)
        self.app_inputs_dir = Path(app_inputs_dir or config.APP_INPUTS_DIR)
        self._cache: dict[str, pd.DataFrame] = {}

    def _resolve(self, rel: str) -> Path:
        if rel.startswith("app:"):
            return self.app_inputs_dir / rel[4:]
        return self.docs_dir / rel

    def location(self, name: str) -> str:
        rel = TABLE_PATHS.get(name) or FILE_PATHS.get(name)
        if rel is None:
            raise KeyError(name)
        return rel.replace("app:", "app/backend/beta_demo/demo_inputs/") if rel.startswith("app:") else f"docs/beta/{rel}"

    def file_path(self, name: str) -> Path:
        if name not in FILE_PATHS:
            raise KeyError(f"unknown file {name!r}")
        p = self._resolve(FILE_PATHS[name])
        if not p.exists():
            raise MissingSourceError(f"Missing source file: {p}")
        return p

    def rows(self, name: str) -> list[dict[str, str]]:
        """The table as text rows, exactly as written in the file (no type guessing). Money and
        flags are read this way so that 500.0 stays a Decimal and a blank flag stays blank."""
        if name not in TABLE_PATHS:
            raise KeyError(f"unknown table {name!r}")
        p = self._resolve(TABLE_PATHS[name])
        if not p.exists():
            raise MissingSourceError(f"Missing source file: {p}")
        with open(p, newline="", encoding="utf-8-sig") as f:
            return [dict(r) for r in csv.DictReader(f)]

    def table(self, name: str) -> pd.DataFrame:
        if name not in TABLE_PATHS:
            raise KeyError(f"unknown table {name!r}")
        if name not in self._cache:
            p = self._resolve(TABLE_PATHS[name])
            if not p.exists():
                raise MissingSourceError(f"Missing source file: {p}")
            df = pd.read_csv(p)
            if name == "project":
                df = display_projects(df)
            self._cache[name] = df
        return self._cache[name].copy()


_PACK_NAME = re.compile(r"^Sample tower (.+?) \(Beta sample pack.*\)$")
_PACK_SUFFIX = re.compile(r"\s*\(sample pack\)$")
# Display values of Beta's reference projects SP-01 to SP-07, which the dataset files as its "sample pack".
PACK_DISPLAY = {"consultant": {"(from Beta's sample pack)": "Beta reference"}, "stage": {"Sample pack": "Reference"}}


def display_project_name(name, project_type) -> str:
    """The name a project is shown by. Beta's reference tower is filed as "Sample tower <form> (Beta sample pack, ...)":
    it is shown as "<project_type> <form>", both from the same row; a trailing "(sample pack)" is left out.
    The PRISM Spark silver step applies the same rule."""
    m = _PACK_NAME.match(str(name))
    if m and isinstance(project_type, str):
        return f"{project_type} {m.group(1)}"
    return _PACK_SUFFIX.sub("", name) if isinstance(name, str) else name


def display_projects(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["project_name"] = [display_project_name(n, t) for n, t in zip(df.project_name, df.project_type)]
    for col, mapping in PACK_DISPLAY.items():
        if col in df.columns:
            df[col] = df[col].replace(mapping)
    return df


@lru_cache(maxsize=1)
def default_repository() -> LocalFileRepository:
    return LocalFileRepository()
