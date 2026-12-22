"""Phase G (independent review follow-up), UC2 side: UC1A import and verification, inputs needed from Beta,
spare consistency and the P+C reconciliation. Temporary files only; project files are checked unchanged."""
import csv
import hashlib
import io
from decimal import Decimal

import pytest

from uc2 import approved_counts as ac
from uc2 import schedule as sc
from uc2 import uc1a_import as ui

PROTECTED = [ac.ANSWER_KEY, sc.ROOT / "source" / "answer_key_building_totals.csv",
             sc.ROOT / "examples" / "reference" / "dsg_floor_schedule.csv", ui.REGISTER,
             ac.APPROVED_COUNTS] + sorted((sc.ROOT / "config").glob("*.csv"))


@pytest.fixture(autouse=True)
def protected_files_unchanged():
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in PROTECTED}
    yield
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in PROTECTED} == before


def answer_key_copy(crlf=False, reorder=False):
    """A copy of the answer-key counts in the UC1A layout (as a stand-in for a UC1A export would look)."""
    rows = ac.normalize()
    fields = list(reversed(ac.FIELDS)) if reorder else ac.FIELDS
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields, lineterminator="\r\n" if crlf else "\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


# ================================================================ 2. UC1A import

def test_answer_key_copy_is_stand_in_not_real(tmp_path):
    exact = ac.APPROVED_COUNTS.read_bytes()
    assert ui.import_uc1a(exact, "export.csv").provenance == ui.STAND_IN
    for data in (answer_key_copy(), answer_key_copy(crlf=True), answer_key_copy(reorder=True)):
        imported = ui.import_uc1a(data, "uc1a_export_real.csv")          # the name is never trusted
        assert imported.provenance == ui.STAND_IN, imported.basis
        assert imported.result.ok and len(imported.result.rows) == 25


def test_stand_in_content_stays_stand_in_even_if_someone_registered_it():
    data = answer_key_copy(crlf=True)
    register = {hashlib.sha256(data).hexdigest(): {"verified_by": "x", "verified_at": "2026-12-16"}}
    assert ui.import_uc1a(data, "a.csv", register=register).provenance == ui.STAND_IN


def test_verify_refuses_stand_in_and_needs_a_name(tmp_path):
    copy = tmp_path / "export.csv"
    copy.write_bytes(answer_key_copy(crlf=True))
    register = tmp_path / "verified.csv"
    register.write_text(",".join(ui.REGISTER_FIELDS) + "\n", encoding="utf-8")
    with pytest.raises(ui.VerificationRefused, match="verified_by is required"):
        ui.verify(copy, "  ", register_path=register)
    with pytest.raises(ui.VerificationRefused, match="STAND-IN"):
        ui.verify(copy, "Reviewer", register_path=register)
    assert register.read_text(encoding="utf-8").strip() == ",".join(ui.REGISTER_FIELDS)


def real_looking_export():
    return (",".join(ac.FIELDS + ac.OPTIONAL_FIELDS) + "\n"
            "T1-L05,LEVEL 05,PD,Presence detector,12,True,,export.csv:row 1,UC1A reviewer,2026-12-10,r3\n"
            "T1-L05,LEVEL 05,HB,High-bay detector,3,True,,export.csv:row 2,UC1A reviewer,2026-12-10,r3\n").encode()


def test_verify_records_sha_name_and_time_only_through_the_command(tmp_path):
    f = tmp_path / "uc1a.csv"
    f.write_bytes(real_looking_export())
    register = tmp_path / "verified.csv"
    register.write_text(",".join(ui.REGISTER_FIELDS) + "\n", encoding="utf-8")
    assert ui.import_uc1a(f.read_bytes(), f.name, register=ui.verified_register(register)).provenance == ui.UNVERIFIED
    row = ui.verify(f, "Test Reviewer", "test file", register_path=register)
    assert (row["sha256"], row["status"], row["verified_by"]) == (
        hashlib.sha256(f.read_bytes()).hexdigest(), "verified", "Test Reviewer") and row["verified_at"]
    assert ui.import_uc1a(f.read_bytes(), f.name, register=ui.verified_register(register)).provenance == ui.REAL
    with pytest.raises(ui.VerificationRefused, match="already registered"):
        ui.verify(f, "Test Reviewer", register_path=register)


def test_verify_command_line_needs_verified_by(tmp_path, capsys, monkeypatch):
    f = tmp_path / "uc1a.csv"
    f.write_bytes(real_looking_export())
    register = tmp_path / "verified.csv"
    monkeypatch.setattr(ui, "REGISTER", register)
    assert ui.main(["verify", str(f)]) == 1
    assert "verified_by is required" in capsys.readouterr().out
    assert not register.exists()


def test_validator_explains_a_foreign_layout():
    foreign = b"Drawing,Floor,Block,Qty\nT1-L05,LEVEL 05,PD,12\n"
    with pytest.raises(ui.UC1AImportError) as e:
        ui.import_uc1a(foreign, "colleague.csv", column_map={})
    msg = str(e.value)
    assert "Missing column(s): drawing_no, level, symbol" in msg
    assert "not recognised: Drawing, Floor, Block, Qty" in msg and "uc1a_column_map.csv" in msg


def test_confirmed_column_map_renames_headers_only(tmp_path):
    text = real_looking_export().decode().replace("drawing_no", "Drawing No").replace("approved_count", "Qty")
    mapping = {"Drawing No": "drawing_no", "Qty": "approved_count"}
    imported = ui.import_uc1a(text.encode(), "colleague.csv", register={}, column_map=mapping)
    assert imported.result.ok and [r["approved_count"] for r in imported.result.rows] == [12, 3]
    assert imported.sha256 == hashlib.sha256(text.encode()).hexdigest()               # hash of the bytes received


def test_column_map_shipped_has_no_confirmed_guesses():
    rows = list(csv.DictReader(open(ui.COLUMN_MAP, encoding="utf-8-sig")))
    assert {r["canonical_column"] for r in rows} == set(ac.FIELDS + ac.OPTIONAL_FIELDS)
    assert all(r["status"] == "unconfirmed" and not r["source_column"] for r in rows)
    assert ui.load_column_map() == {}


def test_unconfirmed_column_map_rows_are_ignored(tmp_path):
    path = tmp_path / "map.csv"
    path.write_text("canonical_column,source_column,status,basis\ndrawing_no,Drawing,unconfirmed,guess\n",
                    encoding="utf-8")
    assert ui.load_column_map(path) == {}


def test_register_is_still_empty():
    assert ui.verified_register() == {}


# ================================================================ 3. inputs needed from Beta, confirm command

from uc2 import beta_inputs as bi          # noqa: E402
from uc2 import config_store as cs         # noqa: E402
from uc2 import sch_export as sx           # noqa: E402


def test_project_config_still_has_exceptions_and_an_incomplete_handoff():
    sched = sc.build_schedule(sc.load_config())
    issues = sx.handoff_issues(sched)
    assert sched.exceptions and not sched.has_rows                       # nothing invented: nothing scheduled
    assert issues and sx.uc3_rows(sched, accept_exceptions=True) == []
    assert any("not scheduled" in i for i in issues) and any("STAND-IN" in i for i in issues)


def test_inputs_list_names_every_empty_floor_field():
    floors = {r["key"]: r for r in bi.floor_inputs()}
    assert set(floors) == {"FM-001", "FM-002"}
    for r in floors.values():
        assert r["empty_fields"] == ", ".join(bi.FLOOR_FIELDS_NEEDED) and r["current_status"] == "unconfirmed"
    assert floors["FM-001"]["qty_affected"] == sum(r["approved_count"] for r in ac.load_approved_counts().rows
                                                   if r["level"] == "LEVEL 07")


def test_inputs_list_covers_symbols_rooms_items_and_spare():
    rows = bi.symbol_inputs()
    by_area = {}
    for r in rows:
        by_area.setdefault(r["area"], []).append(r)
    assert {r["key"] for r in by_area["Symbol -> SCH column"]} >= {"PD", "HB", "DL", "SW1"}
    assert [(r["drawing_no"], r["symbol"], r["qty_affected"]) for r in by_area["Room classification"]] == [
        ("SH-EL-LT-L07", "PD", 5)]                                     # B01 has 0 PD: nothing to classify
    assert {r["key"] for r in by_area["SCH column -> ERP item"]} == set(sc.load_config().columns)
    assert [r["key"] for r in by_area["Spare rule"]] == ["highbay_HB"]


def test_templates_carry_identifiers_only():
    t = bi.templates()
    floor = list(csv.DictReader(io.StringIO(t["template_floor_mapping.csv"].decode())))
    assert [r["mapping_id"] for r in floor] == ["FM-001", "FM-002"]
    assert all(not r[f] for r in floor for f in bi.FLOOR_FIELDS_NEEDED)
    rooms = list(csv.DictReader(io.StringIO(t["template_room_classification.csv"].decode())))
    assert rooms == [{"drawing_no": "SH-EL-LT-L07", "level": "LEVEL 07", "symbol": "PD", "sch_column": "", "qty": "",
                      "status": "unconfirmed", "source": ""}]
    symbols = list(csv.DictReader(io.StringIO(t["template_sch_symbol_map.csv"].decode())))
    assert all(r["status"] == "unconfirmed" for r in symbols)
    assert next(r for r in symbols if r["symbol"] == "DL")["sch_column"] == ""


@pytest.mark.parametrize("by, on, message", [("", "2026-12-10", "name is required"),
                                             ("Beta PM", "10/12/2026", "valid date"),
                                             ("Beta PM", "2999-01-01", "future")])
def test_confirm_needs_name_and_date(by, on, message):
    with pytest.raises(bi.ConfirmRefused, match=message):
        bi.confirm_floor("FM-001", by, on)


def test_confirm_refuses_empty_floors_in_the_project():
    with pytest.raises(bi.ConfirmRefused, match="empty floors_represented, floors_list, floor_group, group_label"):
        bi.confirm_floor("FM-001", "Beta PM", "2026-12-10")


@pytest.fixture
def config_copy(tmp_path):
    import shutil
    folder = tmp_path / "cfg"
    shutil.copytree(sc.ROOT / "config", folder, ignore=shutil.ignore_patterns("history"))
    return folder


def fill(folder, mapping_id, **values):
    rows = cs.read_rows("floor_mapping.csv", folder)
    for r in rows:
        if r["mapping_id"] == mapping_id:
            r.update(values)
    (folder / "floor_mapping.csv").write_bytes(cs.to_bytes("floor_mapping.csv", rows))


def test_confirm_refuses_overlaps_then_confirms_and_the_handoff_stays_incomplete(config_copy):
    # TEST VALUES ONLY (temporary copy): they show the mechanism; they are not Beta's floors
    fill(config_copy, "FM-001", floors_represented="2", floors_list="L07-L08", floor_group="typical",
         group_label="TEST ONLY")
    fill(config_copy, "FM-002", floors_represented="1", floors_list="L08", floor_group="differing",
         group_label="TEST ONLY B")
    with pytest.raises(bi.ConfirmRefused, match="overlap"):
        bi.confirm_floor("FM-001", "Beta PM", "2026-12-10", folder=config_copy)
    fill(config_copy, "FM-001", floors_list="L07-L09")                   # 3 floors listed, 2 represented
    with pytest.raises(bi.ConfirmRefused, match="names 3 floor"):
        bi.confirm_floor("FM-001", "Beta PM", "2026-12-10", folder=config_copy)
    fill(config_copy, "FM-001", floors_list="L07-L08")
    fill(config_copy, "FM-002", floors_list="B1")
    row = bi.confirm_floor("FM-001", "Beta PM", "2026-12-10", folder=config_copy)
    assert (row["mapping_status"], row["confirmed_by"], row["confirmed_at"]) == ("confirmed", "Beta PM", "2026-12-10")
    assert list((config_copy / "history").glob("*floor_mapping.csv"))                # previous version kept
    sched = sc.build_schedule(sc.load_config(config_copy, approved_counts_file=ac.APPROVED_COUNTS))
    assert sched.exceptions and sx.handoff_issues(sched)                  # symbols, approval, provenance remain
    with pytest.raises(bi.ConfirmRefused, match="already confirmed"):
        bi.confirm_floor("FM-001", "Beta PM", "2026-12-10", folder=config_copy)


# ================================================================ 4. spare consistency and P+C reconciliation

from uc2 import reconciliation as rc        # noqa: E402

REFERENCE = sc.ROOT / "examples" / "reference" / "dsg_floor_schedule.csv"


def test_pc_three_figures_side_by_side():
    pc = rc.reference_pc_comparison()
    assert pc["columns"] == ["corridor_lobby_P", "stair_C", "garbage_P", "gym_toilet_P"]
    assert pc["item_mapping_status"] == ["unconfirmed"]                 # labelled as a suggestion
    assert (pc["real"]["base"], pc["real"]["with_spare"]) == (438, 462)
    assert (pc["real_plus_illustrative"]["base"], pc["real_plus_illustrative"]["with_spare"]) == (489, 515)
    assert pc["costing_sheet_qty"] == 513
    assert [r["difference_with_spare"] for r in pc["rows"]] == [51, -2]  # neither basis reconciles
    assert pc["mixed_basis_not_used"] == 513 and "not used anywhere" in " ".join(pc["notes"])


def test_spare_is_applied_once_per_column_to_every_row_alike():
    rows = [{"c": "1"}, {"c": "1"}, {"c": "1"}]
    once = rc.column_totals_with_spare(rows, ["c"], Decimal("0.05"), {"c": "yes"})["c"]
    assert once == {"base": 3, "with_spare": 4}                          # ceil(3 x 1.05), not 3 x ceil(1.05) = 6
    pc = rc.reference_pc_comparison()
    for column, t in pc["real_plus_illustrative"]["by_column"].items():
        real, ill = pc["real"]["by_column"][column], pc["illustrative_only"]["by_column"][column]
        assert t["base"] == real["base"] + ill["base"]
        assert t["with_spare"] == sc.apply_spare(t["base"], "0.05")      # spare on the whole column, never per subset


def test_schedule_spare_matches_the_column_rule():
    syn = sc.build_schedule(sc.load_config(sc.ROOT / "examples" / "synthetic", label="SYNTHETIC EXAMPLE"))
    for column, spec in syn.config.columns.items():
        t = syn.totals[column]
        expected = sc.apply_spare(t["base"], syn.config.spare_pct) if spec["spare_applies"] == "yes" else t["base"]
        assert t["total"] == expected and t["spare"] == expected - t["base"]


def test_reference_reconciliation_never_adds_illustrative_rows(tmp_path):
    sched = sc.build_schedule(sc.load_config(sc.ROOT / "examples" / "synthetic", label="SYNTHETIC EXAMPLE"))
    ref = rc.reconcile_reference(sched)
    totals = {(r["group"], r["sch_column"]): r["reference_qty"] for r in ref["rows"] if r["group"].startswith("TOTAL")}
    assert totals[("TOTAL", "corridor_lobby_P")] == 312 and totals[("TOTAL WITH SPARE", "corridor_lobby_P")] == 328
    assert sum(v for (g, c), v in totals.items() if g == "TOTAL WITH SPARE" and c in rc.reference_pc_comparison()[
        "columns"]) == 462
    illustrative_groups = ("BASEMENT", "PODIUM 1", "PODIUM 2", "PODIUM 3")
    assert all(r["reference_qty"] is None for r in ref["rows"] if r["group"] in illustrative_groups)
    # a row whose is_synthetic flag is not exactly False (blank, typo) is not treated as real
    text = REFERENCE.read_text(encoding="utf-8").replace(",True\n", ",\n", 1)
    odd = tmp_path / "ref.csv"
    odd.write_text(text, encoding="utf-8")
    assert len(rc.reconcile_reference(sched, odd)["excluded"]) == 4


def test_reconciliation_page_shows_the_mismatch():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(sc.ROOT.parent / "poc_app.py"), default_timeout=120).run()
    at.switch_page("poc_pages/uc2_reconciliation.py").run()
    assert not at.exception, at.exception
    assert any("Mismatch" in e.value and "513" in e.value and "438 base / 462" in e.value and "489 / 515" in e.value
               for e in at.error)


# ================================================================ 8. self-audit defects (floor_mapping, sch_export)

from uc2 import floor_mapping as fm         # noqa: E402

SYN = sc.ROOT / "examples" / "synthetic"


@pytest.fixture
def synthetic_copy(tmp_path):
    import shutil
    folder = tmp_path / "syn"
    shutil.copytree(SYN, folder)
    return folder


def test_defect_confirmed_mapping_without_who_or_when_blocks_the_handoff(synthetic_copy):
    rows = cs.read_rows("floor_mapping.csv", synthetic_copy)
    rows[0]["confirmed_by"] = ""                                      # SYN-FM-01: confirmed, but by nobody
    rows[1]["confirmed_at"] = ""                                      # SYN-FM-02: confirmed, but never
    (synthetic_copy / "floor_mapping.csv").write_bytes(cs.to_bytes("floor_mapping.csv", rows))
    sched = sc.build_schedule(sc.load_config(synthetic_copy, label="SYNTHETIC EXAMPLE"))
    issues = " | ".join(sx.handoff_issues(sched))
    assert "without confirmed_by / confirmed_at: SYN-FM-01, SYN-FM-02" in issues
    assert {r["key"] for r in bi.floor_inputs(synthetic_copy, synthetic_copy / "approved_counts.csv")} >= {
        "SYN-FM-01", "SYN-FM-02"}                                     # and listed as inputs needed


def test_defect_handoff_not_complete_when_floors_are_left_out_or_may_double_count(synthetic_copy):
    rows = cs.read_rows("floor_mapping.csv", synthetic_copy)
    rows.append({"mapping_id": "SYN-FM-18", "drawing_no": "SYN-L07", "level": "TYPICAL A", "floors_represented": "1",
                 "floors_list": "L45", "floor_group": "typical", "group_label": "45TH", "mapping_status": "unconfirmed",
                 "confirmed_by": "", "confirmed_at": "", "notes": "test: mapped level with an unconfirmed mapping"})
    for r in rows:
        if r["mapping_id"] == "SYN-FM-13":
            r["floors_list"] = "L22-L24"                 # overlaps SYN-FM-06 (L22-L23) from another drawing
    (synthetic_copy / "floor_mapping.csv").write_bytes(cs.to_bytes("floor_mapping.csv", rows))
    sched = sc.build_schedule(sc.load_config(synthetic_copy, label="SYNTHETIC EXAMPLE"))
    issues = " | ".join(sx.handoff_issues(sched))
    assert "SYN-FM-18" in issues and "not scheduled" in issues
    assert "possible double count" in issues


def test_inputs_command_line_lists_and_exports(tmp_path, capsys):
    assert bi.main(["list"]) == 0
    assert "FM-001" in capsys.readouterr().out
    assert bi.main(["export", "--out", str(tmp_path / "out")]) == 0
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == sorted(bi.templates())
    assert bi.main(["confirm-floor", "FM-001", "--by", "Beta PM", "--date", "2026-12-10"]) == 1
