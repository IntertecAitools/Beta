"""M1: the repository reads every source the app uses, with the row counts in the files."""
import pytest

from beta_demo.repository import TABLE_PATHS, FILE_PATHS, LocalFileRepository, MissingSourceError


def test_every_table_and_file_exists(repo):
    for name in TABLE_PATHS:
        assert len(repo.table(name)) > 0, name
    for name in FILE_PATHS:
        assert repo.file_path(name).exists(), name


@pytest.mark.parametrize("table,rows", [
    ("performance", 579),
    ("selection_reference_runs", 80),
    ("selection_method", 6),
    ("approval_matrix", 8),
    ("costing_fields", 38),
    ("upload_limits", 9),
    ("answer_key_counts", 25),
    ("answer_key_building_totals", 17),
    ("floor_schedule", 20),
    ("item_master", 130),
    ("customer", 60),
    ("outlet_schedule", 367),
    ("model_map", 14),
    ("selection_line", 1974),
    ("request_line", 128),
])
def test_row_counts(repo, table, rows):
    assert len(repo.table(table)) == rows


def test_performance_status_split_matches_brd(repo):
    s = repo.table("performance").data_status.value_counts().to_dict()
    assert s == {"Tested": 365, "Derived": 176, "Stand-in": 38}
    derived = repo.table("performance").query("data_status == 'Derived'")
    assert set(derived.family) == {"Grilles and registers"}


def test_approval_rule_ids(repo):
    assert list(repo.table("approval_matrix").rule_id) == [f"AP-0{i}" for i in range(1, 9)]


def test_floor_schedule_real_and_illustrative_rows(repo):
    fs = repo.table("floor_schedule")
    assert (fs.is_synthetic == False).sum() == 16  # noqa: E712
    assert (fs.is_synthetic == True).sum() == 4  # noqa: E712


def test_beta_costing_sheet_items(repo):
    im = repo.table("item_master")
    codes = set(im[im.price_source == "Beta costing sheet"].item_code)
    assert codes == {"LC-PD360-8M", "LC-HB360-10M", "LC-BRT-TMP", "LC-PB4G", "LC-FR1G", "LC-LCP-IP65", "LC-CBL-C1219"}


def test_demo_quantity_defaults_are_labelled_unverified(repo):
    d = repo.table("demo_quantity_defaults")
    assert dict(zip(d.item_code, d.quantity)) == {
        "LC-BRT-TMP": 2, "LC-PB4G": 55, "LC-FR1G": 55, "LC-LCP-IP65": 52, "LC-CBL-C1219": 58}
    assert set(d.label) == {"Demo default, source unverified"}


def test_tables_are_copies(repo):
    t = repo.table("approval_matrix")
    t.loc[0, "approver"] = "changed"
    assert repo.table("approval_matrix").loc[0, "approver"] == "Sales manager"


def test_missing_source_is_a_clear_error(tmp_path):
    r = LocalFileRepository(docs_dir=tmp_path)
    with pytest.raises(MissingSourceError, match="approval_matrix.csv"):
        r.table("approval_matrix")
