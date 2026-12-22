"""Rule catalogue for the Data & rules page. Rule text is read from the files;
the few rules stated only in the BRD are quoted with their requirement id."""
from __future__ import annotations

import pandas as pd

from .repository import DataRepository

# Rules that exist only as BRD requirements (quoted, with their id) or in the stand-in README.
BRD_RULES = [
    ("FR-1A-04", "UC1A", "Find the legend table on each drawing and read its symbols and descriptions; every drawing may carry its own legend", "BRD"),
    ("FR-1A-05", "UC1A", "Let the user choose which legend symbols to count", "BRD"),
    ("FR-1A-06", "UC1A", "Count each chosen symbol on each level; flag symbols on the plan that are not in the legend, and duplicated blocks", "BRD"),
    ("FR-1A-07", "UC1A", "Export an Excel report with quantities per symbol for each level and a building total per type", "BRD"),
    ("CNT-TRAPS", "UC1A", "Ignore stacked duplicate blocks and symbols drawn inside the legend table; count rotated blocks; list legend rows unused on a level; count and flag symbols missing from the legend", "Stand-in pack README"),
    ("FR-2-03", "UC2", "Apply a spare percentage (default 5%, rounded up per column)", "BRD"),
    ("FR-2-04", "UC2", "Reconcile schedule totals with costing quantities and flag every difference", "BRD"),
    ("FR-1B-03", "UC1B", "Read performance only from Beta's certified data sheets; one tested curve may serve several models; supply and return keep separate sheets", "BRD"),
    ("FR-1B-09", "UC1B", "Check each line against the NC limit, velocity and pressure drop; flag underperforming selections and propose the smallest size that passes", "BRD"),
]


def rule_catalogue(repo: DataRepository) -> list[dict]:
    rules: list[dict] = []
    loc = repo.location

    for _, r in repo.table("selection_method").iterrows():
        rules.append(dict(id=f"SEL-{r.step}", area="UC1B", title=r.rule, text=r.detail,
                          source=loc("selection_method"), **{"class": "stand_in"},
                          status="Method Beta described in the meeting; written by Intertec"))

    for _, r in repo.table("approval_matrix").iterrows():
        note = "" if pd.isna(r.note) else r.note
        rules.append(dict(id=r.rule_id, area="UC3 approval", title=f"Approver: {r.approver}",
                          text=f"{r.condition} -> {r.approver} (target {r.target_hours} h)", source=loc("approval_matrix"),
                          **{"class": "stand_in"}, status=note or "Draft approval rule (BRD Q13)"))

    cf = repo.table("costing_fields")
    cf = cf[cf.rule_or_formula.notna()]
    for i, r in enumerate(cf.itertuples(), 1):
        rules.append(dict(id=f"COST-{i:02d}", area=f"UC3 {r.section.lower()}", title=r.field, text=r.rule_or_formula,
                          source=loc("costing_fields"), **{"class": "stand_in"}, status=f"Origin: {r.origin}"))

    for i, r in enumerate(repo.table("upload_limits").itertuples(), 1):
        rules.append(dict(id=f"UPL-{i:02d}", area="UC1A upload", title=r.item, text=f"{r.proposed_limit}. {r.evidence}",
                          source=loc("upload_limits"), **{"class": "stand_in"}, status="Proposal, pending Beta (BRD Q9)"))

    for rid, area, text, src in BRD_RULES:
        rules.append(dict(id=rid, area=area, title=rid, text=text, source=src, **{"class": "beta_data"},
                          status="Requirement agreed with Beta"))

    for r in repo.table("interpretations").itertuples():
        rules.append(dict(id=r.id, area=r.area, title="Intertec interpretation", text=r.rule, source=f"{loc('interpretations')} ({r.basis})",
                          **{"class": "stand_in"}, status=r.status))
    return rules
