"""Quantities for the SP-01 quotation, each with its source and label, and the split sensitivity note.

alternative_splits and sensitivity_note are ported from uc3_data@f3415b4/rules.py (DECISIONS.md P-05),
pointed at demo_inputs/demo_quantity_defaults.csv instead of config/sample_quantities.csv.
"""
from __future__ import annotations

from decimal import Decimal

from .repository import DataRepository

SPLIT_ITEMS = ("LC-LCP-IP65", "LC-CBL-C1219")     # the two local-purchase items behind the 44,600 total


class QuantityMismatch(ValueError):
    """UC2's detector quantities no longer equal the costing-sheet quantities quoted in the BRD."""

    def __init__(self, mismatches: list[dict]):
        self.mismatches = mismatches
        parts = [f"{m['item_code']}: the UC2 schedule gives {m['schedule']} ({m['scheduled_with_spare']} scheduled "
                 f"with spare + {m['illustrative_base']} illustrative), Beta's costing sheet in the BRD {m['brd']}"
                 for m in mismatches]
        super().__init__("The SP-01 quotation cannot be built: its detector quantities no longer match Beta's "
                         "costing sheet. " + "; ".join(parts) + ". Check the spare setting and the floor schedule "
                         "on the UC2 screen.")


def sp01_quantities(repo: DataRepository, sch: dict | None = None) -> list[dict]:
    """Quantities priced for SP-01. Detectors come from the UC2 schedule (INT-03, INT-04, INT-12) and are
    checked against the costing-sheet quantities the BRD quotes; related items are demo defaults (FR-3-03 gap)."""
    from .uc2 import Uc2Service
    sch = sch or Uc2Service(repo).schedule("SP-01")
    rec = {r["item_code"]: r for r in sch["reconciliation"]["rows"]}
    ref = {r["item_code"]: r for r in repo.rows("costing_reference_quantities")}
    lines, mismatches = [], []
    for code in ("LC-PD360-8M", "LC-HB360-10M"):
        r = rec[code]
        q = r["scheduled_with_spare"] + r["illustrative_base"]
        brd = int(ref[code]["quantity"])
        if q != brd:
            mismatches.append(dict(item_code=code, schedule=q, brd=brd, scheduled_with_spare=r["scheduled_with_spare"],
                                   illustrative_base=r["illustrative_base"]))
            continue
        lines.append(dict(
            item_code=code, qty=q, **{"class": "beta_data"},
            label=f"Equals Beta's costing sheet ({brd}, quoted in the BRD)",
            source=f"UC2: {r['scheduled_with_spare']} (real SCH rows with 5% spare) + {r['illustrative_base']} "
                   f"(illustrative basement/podium rows, no spare) = {q} (INT-03; BRD Q4 open)"))
    if mismatches:
        raise QuantityMismatch(mismatches)
    ls = rec["LC-BRT-TMP"]
    lines.append(dict(item_code="LC-BRT-TMP", qty=ls["scheduled_with_spare"], **{"class": "beta_data"},
                      label="SCH light_sensor column with spare; item mapping INT-04 (to confirm)",
                      source=f"UC2: light_sensor {ls['scheduled_base']} + spare = {ls['scheduled_with_spare']}; "
                             "also the demo default (D-01)"))
    for r in repo.rows("demo_quantity_defaults"):
        if r["item_code"] == "LC-BRT-TMP":
            continue
        lines.append(dict(item_code=r["item_code"], qty=int(r["quantity"]), **{"class": "demo_default"},
                          label=r["label"], source=r["note"] + " FR-3-03 (Beta's ratios) not available: gap."))
    return lines


def _split(repo):
    q = {r["item_code"]: Decimal(r["quantity"]) for r in repo.rows("demo_quantity_defaults")}
    items = {r["item_code"]: Decimal(r["supplier_list_price_aed"]) for r in repo.rows("item_master")
             if r["item_code"] in SPLIT_ITEMS}
    (a, b) = SPLIT_ITEMS
    return a, q[a], items[a], b, q[b], items[b]


def alternative_splits(repo) -> list[tuple[int, int]]:
    """Other whole-number quantity pairs giving the same local-purchase total, nearest first. Ported."""
    a, qa, ra, b, qb, rb = _split(repo)
    total = qa * ra + qb * rb
    out = []
    for x in range(0, int(total / ra) + 1):
        rest = total - x * ra
        if rest >= 0 and rest % rb == 0 and (x, rest / rb) != (qa, qb):
            out.append((x, int(rest / rb)))
    return sorted(out, key=lambda p: (abs(p[0] - qa) + abs(p[1] - qb), p[0]))


def sensitivity_note(repo) -> str:
    """Plain statement that the LCP/cable split is not identified by the total. Ported, reworded for F1."""
    a, qa, ra, b, qb, rb = _split(repo)
    total = qa * ra + qb * rb
    alts = alternative_splits(repo)
    text = (f"{a} ({qa}) and {b} ({qb}) are demo defaults, source unverified: "
            f"{qa} x {ra:,.0f} + {qb} x {rb:,.0f} = {total:,.0f}, Beta's local-purchase total.")
    if alts:
        near = next((p for p in alts if p == (57, 55)), alts[0])
        text += (f" {near[0]} x {ra:,.0f} + {near[1]} x {rb:,.0f} also equals {total:,.0f} (the earlier POC's "
                 f"split), so the total does not identify the split ({len(alts) + 1} whole-number splits give the "
                 "same total). Totals are unchanged; the quantities must be confirmed by Beta.")
    return text
