"""UC2 phase 3: SCH schedule engine. Synthetic data lives in uc2/examples/synthetic only."""
import csv
import hashlib
import shutil
from pathlib import Path

import pytest

from uc2 import schedule as s

SYN = s.ROOT / "examples" / "synthetic"
REFERENCE = s.ROOT / "examples" / "reference" / "dsg_floor_schedule.csv"
LABEL = "SYNTHETIC EXAMPLE - not customer-approved"
SCH_COLS = ["light_sensor", "corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P", "highbay_HB"]


@pytest.fixture(scope="module")
def project():
    return s.build_schedule(s.load_config())


@pytest.fixture(scope="module")
def synthetic():
    return s.build_schedule(s.load_config(SYN, label=LABEL))


def copy_synthetic(tmp_path):
    folder = tmp_path / "syn"
    shutil.copytree(SYN, folder)
    return folder


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def beta_sch_rows():
    with open(REFERENCE, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["is_synthetic"] == "False"]


# ---------- project configuration: nothing confirmed, nothing scheduled ----------

def test_project_schedule_is_empty_and_everything_stays_visible(project):
    assert project.contributions == [] and project.groups == []
    assert all(t["total"] == 0 for t in project.totals.values())
    assert len(project.exceptions) == 23                         # every positive approved row
    assert {e["type"] for e in project.exceptions} == {s.LEVEL_NOT_MAPPED}
    assert sum(e["qty_per_floor"] for e in project.exceptions) == 346
    assert project.unplaced() == []
    assert not project.config.is_synthetic


def test_project_config_is_unconfirmed(project):
    cfg = project.config
    assert all(v["status"] == "unconfirmed" for v in cfg.symbol_map.values())
    assert all(v["status"] == "unconfirmed" for v in cfg.item_map.values())
    assert cfg.classification == []
    assert cfg.columns["highbay_HB"]["spare_applies"] == "unconfirmed"


def test_project_exception_reasons_show_every_gap(project):
    pd = next(e for e in project.exceptions if e["symbol"] == "PD")
    assert "level_not_mapped" in pd["reasons"] and "symbol_mapping_unconfirmed" in pd["reasons"]
    dl = next(e for e in project.exceptions if e["symbol"] == "DL")
    assert "unsupported_symbol" in dl["reasons"]


# ---------- synthetic: reproduces Beta's SCH groups ----------

def test_synthetic_groups_equal_beta_sch_rows(synthetic):
    beta = {r["floor_group"]: r for r in beta_sch_rows()}
    typical = [g for g in synthetic.groups if g["group_label"] in beta]
    assert len(typical) == 14                                    # all except 4TH-6TH and LANDSCAPE
    for g in typical:
        ref = beta[g["group_label"]]
        assert g["floors"] == int(ref["floors_in_group"]), g["group_label"]
        for col in SCH_COLS:
            assert g[col] == int(ref[col]), (g["group_label"], col)


def test_synthetic_totals_and_spare(synthetic):
    t = synthetic.totals
    assert (t["corridor_lobby_P"]["base"], t["corridor_lobby_P"]["total"]) == (294, 309)
    assert (t["stair_C"]["base"], t["stair_C"]["total"]) == (76, 80)
    assert (t["garbage_P"]["base"], t["garbage_P"]["total"]) == (37, 39)
    assert t["highbay_HB"] == {"base": 22, "spare": 0, "total": 22, "spare_status": "spare not confirmed: none applied"}
    assert synthetic.config.is_synthetic


def test_documented_spare_rule_on_beta_totals():
    beta = beta_sch_rows()
    totals = {c: sum(int(r[c]) for r in beta) for c in SCH_COLS}
    assert totals == {"light_sensor": 1, "corridor_lobby_P": 312, "stair_C": 84, "garbage_P": 40,
                      "gym_toilet_P": 2, "highbay_HB": 0}
    assert [s.apply_spare(totals[c], "0.05") for c in ("corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P",
                                                        "light_sensor")] == [328, 89, 42, 3, 2]


def test_spare_is_rounded_up_once_per_column_not_per_group(synthetic):
    per_group = sum(s.apply_spare(g["garbage_P"], "0.05") for g in synthetic.groups)
    assert per_group != synthetic.totals["garbage_P"]["total"] == 39


def test_spare_is_configurable(tmp_path):
    folder = copy_synthetic(tmp_path)
    edit(folder / "schedule_settings.csv", "0.05", "0.10")
    t = s.build_schedule(s.load_config(folder, label=LABEL)).totals
    assert t["corridor_lobby_P"]["total"] == 324                 # ceil(294 x 1.10)


def test_column_with_no_spare(tmp_path):
    folder = copy_synthetic(tmp_path)
    edit(folder / "sch_columns.csv", "stair_C,Stair detectors (type C),yes", "stair_C,Stair detectors (type C),no")
    t = s.build_schedule(s.load_config(folder, label=LABEL)).totals["stair_C"]
    assert (t["total"], t["spare_status"]) == (76, "no spare for this column")


# ---------- exceptions and conservation ----------

def test_synthetic_exceptions(synthetic):
    by = {(e["drawing_no"], e["symbol"]): e for e in synthetic.exceptions}
    assert set(by) == {("SYN-L07", "DL"), ("SYN-L04", "PD"), ("SYN-L44", "PD")}
    assert by[("SYN-L07", "DL")]["type"] == s.UNSUPPORTED_SYMBOL and by[("SYN-L07", "DL")]["qty_per_floor"] == 87
    assert by[("SYN-L04", "PD")]["type"] == s.NEEDS_CLASSIFICATION
    assert by[("SYN-L44", "PD")]["type"] == s.LEVEL_NOT_MAPPED


def test_zero_count_rows_are_not_exceptions(synthetic):
    assert ("SYN-B01", "PD") not in {(e["drawing_no"], e["symbol"]) for e in synthetic.exceptions}


def test_conservation(synthetic):
    assert synthetic.unplaced() == []
    placed = {c["source"] for c in synthetic.contributions}
    listed = {e["source"] for e in synthetic.exceptions}
    positive = {r["source"] for r in synthetic.approved_rows if r["approved_count"] > 0}
    assert placed | listed == positive and not placed & listed


def test_partial_room_classification_is_not_scheduled(tmp_path):
    folder = copy_synthetic(tmp_path)
    edit(folder / "room_classification.csv", "SYN-L07,TYPICAL A,PD,garbage_P,1,confirmed",
         "SYN-L07,TYPICAL A,PD,garbage_P,1,unconfirmed")
    sched = s.build_schedule(s.load_config(folder, label=LABEL))
    exc = next(e for e in sched.exceptions if e["drawing_no"] == "SYN-L07" and e["symbol"] == "PD")
    assert "covers 10 of 11" in exc["reasons"]
    assert sched.trace(floor_group="typical", group_label="7TH-9TH") == []


def test_unconfirmed_symbol_mapping_is_not_scheduled(tmp_path):
    folder = copy_synthetic(tmp_path)
    edit(folder / "sch_symbol_map.csv", "HB,highbay_HB,HB,confirmed", "HB,highbay_HB,HB,unconfirmed")
    sched = s.build_schedule(s.load_config(folder, label=LABEL))
    assert sched.totals["highbay_HB"]["total"] == 0
    assert any(e["type"] == s.SYMBOL_UNCONFIRMED and e["symbol"] == "HB" for e in sched.exceptions)


def test_unconfirmed_extra_mapping_on_a_mapped_level_is_a_note(tmp_path):
    folder = copy_synthetic(tmp_path)
    with open(folder / "floor_mapping.csv", "a", encoding="utf-8") as f:
        f.write("SYN-FM-99,SYN-RF,ROOF,1,RF2,roof,ROOF 2,unconfirmed,,,draft\n")
    sched = s.build_schedule(s.load_config(folder, label=LABEL))
    assert any("SYN-FM-99 not confirmed" in n for n in sched.notes)
    assert sched.totals["stair_C"]["base"] == 76                  # unchanged


# ---------- drill-down ----------

def test_trace_cell_to_mapping_floor_drawing_and_source(synthetic):
    [c] = synthetic.trace("corridor_lobby_P", "typical", "7TH-9TH")
    assert (c["mapping_id"], c["floors_list"], c["drawing_no"], c["level"], c["symbol"]) == \
        ("SYN-FM-01", "L07-L09", "SYN-L07", "TYPICAL A", "PD")
    assert (c["qty_per_floor"], c["floors_represented"], c["qty"]) == (8, 3, 24)
    assert c["source"] == "SYNTHETIC approved_counts.csv:line 2"
    assert c["column_basis"].startswith("room_classification.csv line")


def test_trace_total_adds_up(synthetic):
    for col in SCH_COLS:
        assert sum(c["qty"] for c in synthetic.trace(col)) == synthetic.totals[col]["base"]


def test_one_drawing_level_feeds_many_groups(synthetic):
    groups = {c["group_label"] for c in synthetic.contributions if c["drawing_no"] == "SYN-L07"}
    assert len(groups) == 12


# ---------- configuration validation and isolation ----------

@pytest.mark.parametrize("file, old, new, message", [
    ("sch_columns.csv", "light_sensor,Light sensor,yes", "light_sensor,Light sensor,maybe", "spare_applies"),
    ("sch_symbol_map.csv", "HB,highbay_HB", "HB,highbay_XX", "unknown column"),
    ("room_classification.csv", "corridor_lobby_P,8,", "corridor_lobby_P,8.5,", "whole number"),
    ("schedule_settings.csv", "0.05", "5", "spare_pct"),
    ("sch_item_map.csv", "highbay_HB,LC-HB360-10M,confirmed", "highbay_HB,LC-HB360-10M,approved", "status"),
])
def test_invalid_configuration_is_rejected(tmp_path, file, old, new, message):
    folder = copy_synthetic(tmp_path)
    edit(folder / file, old, new)
    with pytest.raises(s.ScheduleConfigError, match=message):
        s.load_config(folder, label=LABEL)


def test_synthetic_data_never_appears_in_project_config():
    for path in (s.PROJECT_CONFIG).glob("*.csv"):
        assert "SYN-" not in path.read_text(encoding="utf-8") and "SYNTHETIC" not in path.read_text(encoding="utf-8")


def test_building_a_schedule_changes_no_files(tmp_path):
    files = sorted(list(s.PROJECT_CONFIG.glob("*.csv")) + list(SYN.glob("*.csv")) + [s.ac.APPROVED_COUNTS])
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    s.build_schedule(s.load_config())
    s.build_schedule(s.load_config(SYN, label=LABEL))
    assert before == {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
