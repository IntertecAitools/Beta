"""M4: UC2 SCH floor schedule, spare, reconciliation (FR-2-02, 03, 04, 05, 07).

Tests marked PORTED come from the earlier POC (uc3_data@f3415b4, uc2/tests/test_schedule.py,
uc2/tests/test_phase_g_uc2.py, uc2/tests/test_sch_export.py), adapted to this app's repository.
"""
import io
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from conftest import as_user

P_C = ["corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P"]


@pytest.fixture(scope="module")
def svc(repo):
    from beta_demo.uc2 import Uc2Service
    return Uc2Service(repo, db=None)


@pytest.fixture(scope="module")
def sch(svc):
    return svc.schedule("SP-01")


# ---------------------------------------------------------------- PORTED: spare rule

def test_ported_documented_spare_rule_on_beta_totals(sch):
    """PORTED from test_schedule.py::test_documented_spare_rule_on_beta_totals."""
    from beta_demo.uc2 import apply_spare
    base = {c: t["base"] for c, t in sch["totals"].items()}
    assert base == {"light_sensor": 1, "corridor_lobby_P": 312, "stair_C": 84, "garbage_P": 40,
                    "gym_toilet_P": 2, "highbay_HB": 0}
    assert [apply_spare(base[c], "0.05") for c in P_C + ["light_sensor"]] == [328, 89, 42, 3, 2]


def test_ported_spare_is_applied_once_per_column():
    """PORTED from test_phase_g_uc2.py::test_spare_is_applied_once_per_column_to_every_row_alike."""
    from beta_demo.uc2 import column_totals_with_spare
    rows = [{"c": "1"}, {"c": "1"}, {"c": "1"}]
    once = column_totals_with_spare(rows, ["c"], Decimal("0.05"), {"c": "yes"})["c"]
    assert once == {"base": 3, "with_spare": 4}          # ceil(3 x 1.05), not 3 x ceil(1.05) = 6


def test_ported_pc_three_figures_side_by_side(sch):
    """PORTED from test_phase_g_uc2.py::test_pc_three_figures_side_by_side."""
    pc = sch["reconciliation"]["pc_comparison"]
    assert pc["columns"] == P_C
    assert (pc["real"]["base"], pc["real"]["with_spare"]) == (438, 462)
    assert (pc["real_plus_illustrative"]["base"], pc["real_plus_illustrative"]["with_spare"]) == (489, 515)
    assert pc["costing_sheet_qty"] == 513
    assert [r["difference_with_spare"] for r in pc["rows"]] == [51, -2]       # neither basis reconciles alone
    assert pc["mixed_basis"] == 513 and "INT-03" in " ".join(pc["notes"])


def test_ported_strict_real_row_flag(repo, tmp_path):
    """PORTED from test_phase_g_uc2.py::test_reference_reconciliation_never_adds_illustrative_rows:
    a row whose is_synthetic flag is not exactly False (blank, typo) is not treated as real."""
    from beta_demo.uc2 import is_real
    assert is_real({"is_synthetic": "False"}) and is_real({"is_synthetic": " false "})
    assert not any(is_real({"is_synthetic": v}) for v in ("True", "", "Flase", None))


# ---------------------------------------------------------------- acceptance numbers

def test_sch_has_16_real_and_4_illustrative_rows(sch):
    assert len(sch["groups"]) == 16 and all(g["class"] == "beta_data" for g in sch["groups"])
    assert [g["floor_group"] for g in sch["illustrative"]] == ["BASEMENT", "PODIUM 1", "PODIUM 2", "PODIUM 3"]
    assert all(g["class"] == "illustrative" for g in sch["illustrative"])


def test_spare_totals_2_328_89_42_3(sch):
    t = sch["totals"]
    got = [t[c]["with_spare"] for c in ["light_sensor"] + P_C]
    assert got == [2, 328, 89, 42, 3]
    assert [t[c]["spare"] for c in ["light_sensor"] + P_C] == [1, 16, 5, 2, 1]
    assert sch["presence"]["with_spare"] == 462 and sch["presence"]["base"] == 438


def test_guard_per_line_rounding_is_not_used(sch):
    """Rounding up per row would give 337 / 99 / 54: must never be the schedule's answer."""
    g = sch["guards"]["per_row_rounding"]
    assert (g["corridor_lobby_P"], g["stair_C"], g["garbage_P"]) == (337, 99, 54)
    t = sch["totals"]
    assert (t["corridor_lobby_P"]["with_spare"], t["stair_C"]["with_spare"], t["garbage_P"]["with_spare"]) != (337, 99, 54)


def test_guard_spare_on_all_rows_is_not_used(sch):
    """Spare on real + illustrative rows would give 369 / 101 / 42 / 3 = 515: must never be the answer."""
    g = sch["guards"]["spare_on_all_rows"]
    assert [g[c] for c in P_C] == [369, 101, 42, 3] and sum(g[c] for c in P_C) == 515
    assert sch["presence"]["with_spare"] != 515


def test_illustrative_rows_never_get_or_lose_spare(sch):
    for g in sch["illustrative"]:
        assert "spare" not in g and g["excluded_from_totals"] is True
    assert sch["totals"]["highbay_HB"]["base"] == 0                 # no real high-bay rows


def test_spare_percentage_is_editable(svc):
    s = svc.schedule("SP-01", spare_pct=Decimal("0.10"))
    assert s["totals"]["corridor_lobby_P"]["with_spare"] == 344      # ceil(312 x 1.10) = 343.2 -> 344
    with pytest.raises(ValueError):
        svc.schedule("SP-01", spare_pct=Decimal("-0.1"))


# ---------------------------------------------------------------- reconciliation (FR-2-04)

def test_reconciliation_462_vs_513_gap_51_flagged(sch):
    rec = {r["item_code"]: r for r in sch["reconciliation"]["rows"]}
    pd = rec["LC-PD360-8M"]
    assert (pd["scheduled_with_spare"], pd["priced"], pd["difference"]) == (462, 513, 51)
    assert pd["flagged"] is True and pd["illustrative_base"] == 51
    assert "UC3 prices more" in pd["status_text"]


def test_reconciliation_highbay_0_vs_159_flagged(sch):
    hb = {r["item_code"]: r for r in sch["reconciliation"]["rows"]}["LC-HB360-10M"]
    assert (hb["scheduled_with_spare"], hb["priced"], hb["difference"], hb["flagged"]) == (0, 159, 159, True)
    assert hb["illustrative_base"] == 159


def test_reconciliation_light_sensor_matches_but_labels_source(sch):
    ls = {r["item_code"]: r for r in sch["reconciliation"]["rows"]}["LC-BRT-TMP"]
    assert (ls["scheduled_with_spare"], ls["priced"], ls["flagged"]) == (2, 2, False)
    assert ls["priced_class"] == "demo_default"


def test_reconciliation_lists_open_questions(sch):
    text = " ".join(sch["reconciliation"]["open_questions"])
    assert "Q4" in text and "high-bay" in text.lower() and "basement" in text.lower()


def test_priced_quantities_come_from_files_not_code(repo, svc):
    ref = {r["item_code"]: r for r in repo.rows("costing_reference_quantities")}
    assert ref["LC-PD360-8M"]["quantity"] == "513" and "BRD" in ref["LC-PD360-8M"]["source"]


# ---------------------------------------------------------------- traceability (FR-2-05)

def test_every_total_drills_to_its_rows(sch):
    for col, t in sch["totals"].items():
        trace = [x for x in sch["trace"] if x["sch_column"] == col]
        assert sum(x["qty"] for x in trace) == t["base"]
        assert all("dsg_floor_schedule.csv line" in x["source"] for x in trace)


# ---------------------------------------------------------------- API and Excel (FR-2-07)

def test_api_schedule_and_export(client):
    h = as_user(client, "Estimator")
    r = client.get("/api/uc2/sch?project=SP-01", headers=h)
    assert r.status_code == 200 and r.json()["presence"]["with_spare"] == 462
    x = client.get("/api/uc2/sch.xlsx?project=SP-01", headers=h)
    assert x.status_code == 200
    wb = load_workbook(io.BytesIO(x.content))
    assert wb.sheetnames == ["SCH", "Traceability", "Reconciliation", "Status"]
    assert client.get("/api/audit").json()[0]["action"] == "export_sch"


def test_ported_workbook_layout_and_plain_number_totals(client):
    """PORTED (adapted) from test_sch_export.py::test_workbook_layout_and_totals; totals must be plain
    numbers, read back without recalculation (decision 15)."""
    x = client.get("/api/uc2/sch.xlsx?project=SP-01", headers=as_user(client, "Estimator"))
    wb = load_workbook(io.BytesIO(x.content))             # data_only=False: a formula would show as '=...'
    rows = [tuple(c.value for c in r) for r in wb["SCH"].iter_rows()]
    header = next(r for r in rows if r and r[0] == "floor_group")
    cols = list(header[2:8])
    assert cols == ["light_sensor", "corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P", "highbay_HB"]
    body = {r[0]: r for r in rows if r and isinstance(r[0], str)}
    assert body["7TH-9TH"][1:8] == (3, 0, 24, 6, 3, 0, 0)
    assert body["TOTAL"][2:8] == (1, 312, 84, 40, 2, 0)
    assert body["SPARE"][2:8] == (1, 16, 5, 2, 1, 0)
    assert body["TOTAL WITH SPARE"][2:8] == (2, 328, 89, 42, 3, 0)
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                assert not (isinstance(c.value, str) and c.value.startswith("=")), f"formula in {ws.title}!{c.coordinate}"
    illus = [r for r in rows if r and r[0] in ("BASEMENT", "PODIUM 1")]
    assert illus and all("ILLUSTRATIVE" in str(r[-1]).upper() for r in illus)


def test_reconciliation_sheet_shows_gaps(client):
    x = client.get("/api/uc2/sch.xlsx?project=SP-01", headers=as_user(client, "Estimator"))
    rows = [tuple(c.value for c in r) for r in load_workbook(io.BytesIO(x.content))["Reconciliation"].iter_rows()]
    pd = next(r for r in rows if r[0] == "LC-PD360-8M")
    assert pd[2:5] == (462, 513, 51)
