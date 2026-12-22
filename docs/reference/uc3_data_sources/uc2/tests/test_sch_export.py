"""UC2 phase 5: SCH workbook, UC3 handover CSV and drill-down."""
import csv
import io

import pytest
from openpyxl import load_workbook

from uc2 import reconciliation as r
from uc2 import sch_export as x
from uc2 import schedule as s

SYN = s.ROOT / "examples" / "synthetic"
LABEL = "SYNTHETIC EXAMPLE - not customer-approved"


@pytest.fixture(scope="module")
def synthetic():
    return s.build_schedule(s.load_config(SYN, label=LABEL))


@pytest.fixture(scope="module")
def project():
    return s.build_schedule(s.load_config())


def sheet_values(wb, name):
    return [tuple(row) for row in wb[name].iter_rows(values_only=True)]


# ---------- UC3 handover ----------

def test_handover_blocked_while_exceptions_are_open(synthetic, project):
    for sched in (synthetic, project):
        with pytest.raises(x.ExportBlocked, match="not scheduled"):
            x.uc3_rows(sched)


def test_project_handover_is_empty(project):
    assert x.uc3_rows(project, accept_exceptions=True) == []


def test_synthetic_handover_rows(synthetic):
    rows = x.uc3_rows(synthetic, accept_exceptions=True)
    assert [(r_["line_ref"], r_["item_code"], r_["qty"], r_["uom"], r_["item_map_status"]) for r_ in rows] == [
        ("UC2-SCH-corridor_lobby_P", "LC-PD360-8M", "309", "", "confirmed"),
        ("UC2-SCH-stair_C", "LC-PD360-8M", "80", "", "confirmed"),
        ("UC2-SCH-garbage_P", "", "39", "", "unconfirmed"),                # no invented code
        ("UC2-SCH-highbay_HB", "LC-HB360-10M", "22", "", "confirmed"),
    ]
    assert all(int(r_["qty"]) > 0 for r_ in rows)                         # zero columns left out
    stair = rows[1]
    assert (stair["base_qty"], stair["spare_qty"], stair["open_exceptions"]) == (76, 4, 3)
    assert "typical 7TH-9TH" in stair["floor_groups"] and "roof ROOF" in stair["floor_groups"]
    assert stair["drawings"] == "SYN-L07 / TYPICAL A, SYN-L24 / TYPICAL B, SYN-RF / ROOF"
    assert stair["schedule_label"] == LABEL


def test_handover_csv_is_accepted_by_uc3(synthetic):
    import matching
    from rules import load_items
    data = x.uc3_csv_bytes(x.uc3_rows(synthetic, accept_exceptions=True))
    header = next(csv.reader(io.StringIO(data.decode())))
    assert header[:5] == x.UC3_FIELDS
    matches = {m["line_ref"]: m for m in matching.match_schedule(matching.load_schedule(data), load_items())}
    assert matches["UC2-SCH-corridor_lobby_P"]["status"] == "matched"
    assert matches["UC2-SCH-garbage_P"]["status"] in ("review", "unmatched")   # needs a person


# ---------- SCH workbook ----------

def test_workbook_layout_and_totals(synthetic):
    wb = load_workbook(io.BytesIO(x.workbook_bytes(synthetic)))
    assert wb.sheetnames == ["SCH", "Traceability", "Exceptions", "Status"]
    rows = sheet_values(wb, "SCH")
    assert "SYNTHETIC" in rows[1][0]
    header = rows[3]
    assert header[:3] == ("floor_group", "floor_category", "floors_in_group")
    assert list(header[3:9]) == ["light_sensor", "corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P",
                                 "highbay_HB"]
    body = {r_[0]: r_ for r_ in rows[4:] if r_[0]}
    assert body["7TH-9TH"][2:9] == (3, 0, 24, 6, 3, 0, 0)
    assert body["TOTAL"][3:9] == (0, 294, 76, 37, 0, 22)
    assert body["SPARE"][3:9] == (0, 15, 4, 2, 0, 0)
    assert body["TOTAL WITH SPARE"][3:9] == (0, 309, 80, 39, 0, 22)


def test_workbook_traceability_and_exceptions(synthetic):
    wb = load_workbook(io.BytesIO(x.workbook_bytes(synthetic)))
    trace = sheet_values(wb, "Traceability")
    assert len(trace) - 1 == len(synthetic.contributions)
    assert sum(r_[10] for r_ in trace[1:]) == sum(t["base"] for t in synthetic.totals.values())
    ex = sheet_values(wb, "Exceptions")
    assert len(ex) - 1 == 3 and {r_[3] for r_ in ex[1:]} == {"DL", "PD"}


def test_workbook_with_reconciliation(synthetic):
    rec = r.reconcile(synthetic, r.load_uc3_quantities_csv())
    wb = load_workbook(io.BytesIO(x.workbook_bytes(synthetic, rec)))
    rows = sheet_values(wb, "Reconciliation")
    pd = next(r_ for r_ in rows if r_[0] == "LC-PD360-8M")
    assert pd[1:4] == (389, 513, 124)


def test_project_workbook_says_empty(project):
    wb = load_workbook(io.BytesIO(x.workbook_bytes(project)))
    assert "No confirmed floor mappings" in sheet_values(wb, "SCH")[1][0]
    assert len(sheet_values(wb, "Exceptions")) - 1 == 23
    status = dict(r_ for r_ in sheet_values(wb, "Status")[1:] if r_[0] in ("Configuration", "Open exceptions"))
    assert status == {"Configuration": "PROJECT", "Open exceptions": 23}
