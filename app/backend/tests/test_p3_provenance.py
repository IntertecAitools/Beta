"""Part 3.2: every dataset the app reads is in the source registry, exists, and has a source type;
the Data & rules page gets it from /api/sources. The check must fail when a dataset is missing or unclassified."""
import shutil

import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app
from beta_demo.repository import TABLE_PATHS, LocalFileRepository
from beta_demo.sources import CERT, FILE_SOURCES, SOURCES, _const, registry_gaps


@pytest.fixture(scope="module")
def repo():
    return LocalFileRepository()


def test_every_dataset_the_app_reads_has_a_source_type(repo):
    assert registry_gaps(repo) == []


def test_api_sources_covers_every_dataset_with_a_class(tmp_path):
    with TestClient(create_app(state_dir=tmp_path)) as c:
        rows = {s["id"]: s for s in c.get("/api/sources").json()}
    expected = set(TABLE_PATHS) | {f[0] for f in FILE_SOURCES}
    assert set(rows) == expected
    for sid, s in rows.items():
        assert s["location"] and s["breakdown"], sid
        assert all(b["class"] in CERT and b["label"] == CERT[b["class"]] for b in s["breakdown"]), sid
        assert sum(b["rows"] for b in s["breakdown"]) == s["rows"], sid


def test_stand_in_drawings_and_drawing_register_are_labelled_from_the_files(repo, tmp_path):
    with TestClient(create_app(state_dir=tmp_path)) as c:
        rows = {s["id"]: s for s in c.get("/api/sources").json()}
    assert [b["class"] for b in rows["drawings_dir"]["breakdown"]] == ["stand_in"]
    assert "not Beta's drawings" in rows["drawings_dir"]["note"]
    reg = {b["class"]: b["rows"] for b in rows["drawing"]["breakdown"]}
    assert reg["beta_data"] == 5                       # DWG-0001 to DWG-0005 (_manifest.csv)
    assert reg["synthetic"] == rows["drawing"]["rows"] - 5


def test_check_fails_when_a_used_dataset_is_not_in_the_registry(repo):
    gaps = registry_gaps(repo, tables={**TABLE_PATHS, "new_table": "x.csv"})
    assert gaps == ["new_table: used by the app but has no source type in the registry"]
    gaps = registry_gaps(repo, sources=[s for s in SOURCES if s[0] != "item_master"])
    assert gaps == ["item_master: used by the app but has no source type in the registry"]


def test_check_fails_when_a_source_type_is_unknown(repo):
    sources = [s if s[0] != "customer" else (*s[:3], _const("made_up"), s[4]) for s in SOURCES]
    assert registry_gaps(repo, sources=sources) == ["customer: source type ['made_up'] not in " + str(sorted(CERT))]
    files = [(*FILE_SOURCES[0][:3], "beta_certified_maybe", FILE_SOURCES[0][4])]
    assert registry_gaps(repo, file_sources=files) == ["drawings_dir: source type 'beta_certified_maybe' unknown"]


def test_check_fails_when_a_dataset_file_is_missing(tmp_path):
    docs = tmp_path / "beta"
    shutil.copytree(LocalFileRepository().docs_dir, docs, ignore=shutil.ignore_patterns("*.xlsx", "*.pdf", "*.png", "*.docx"))
    (docs / TABLE_PATHS["customer"]).unlink()
    gaps = registry_gaps(LocalFileRepository(docs_dir=docs))
    assert len(gaps) == 1 and gaps[0].startswith("customer: missing")
