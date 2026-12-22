"""PRISM IDP page: status, table preview and load report, with Trino replaced by a stand-in object."""
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from beta_demo import prism
from beta_demo.repository import LocalFileRepository, display_project_name

PACK = "Sample tower B+G+3P+41 (Beta sample pack, Oct 2026)"


class FakeTrino:
    def __init__(self, up=True):
        self._up = up

    def up(self):
        return self._up

    def query(self, sql):
        if sql.startswith("SHOW TABLES FROM hive.beta_bronze"):
            return [["erp_project"], ["erp_customer"]]
        if sql.startswith("SHOW TABLES FROM iceberg.beta_silver"):
            return [["erp_project"]]
        if sql.startswith("SHOW TABLES FROM iceberg.beta_gold"):
            return [["ar_ageing"]]
        if sql.startswith("SELECT count(*)"):
            return [[95]]
        raise RuntimeError("unexpected " + sql)

    def columns(self, sql):
        return (["project_id", "project_name", "project_type", "is_sample_pack", "is_synthetic"],
                [["SP-01", PACK, "Residential tower", "True", "False"]])


def client(trino, tmp_path):
    app = FastAPI()
    app.include_router(prism.router(lambda: {"id": "u"}, trino=trino, state_dir=tmp_path))
    return TestClient(app)


def test_status_lists_services_and_layers(tmp_path):
    d = client(FakeTrino(), tmp_path).get("/api/prism/status").json()
    assert d["trino_up"] is True
    assert [s["name"] for s in d["services"]] == ["NiFi", "Ozone", "Spark", "Iceberg", "Trino", "Superset"]
    assert d["counts"] == {"bronze": 2, "silver": 1, "gold": 1}


def test_status_when_trino_is_down_has_empty_layers(tmp_path):
    d = client(FakeTrino(up=False), tmp_path).get("/api/prism/status").json()
    assert d["trino_up"] is False and d["counts"] == {"bronze": 0, "silver": 0, "gold": 0}


def test_preview_hides_flags_and_shows_the_display_name(tmp_path):
    d = client(FakeTrino(), tmp_path).get("/api/prism/tables/bronze/erp_project").json()
    assert d["columns"] == ["project_id", "project_name", "project_type"]
    assert d["rows"] == [["SP-01", "Residential tower B+G+3P+41", "Residential tower"]] and d["rows_total"] == 95


def test_preview_refuses_unknown_layers_and_odd_names(tmp_path):
    c = client(FakeTrino(), tmp_path)
    assert c.get("/api/prism/tables/platinum/x").status_code == 404
    assert c.get("/api/prism/tables/gold/a;drop").status_code == 404


def test_load_report_is_read_from_the_state_folder(tmp_path):
    c = client(FakeTrino(), tmp_path)
    assert c.get("/api/prism/load-report").json()["tables"] == []
    (tmp_path / "prism_load.json").write_text(json.dumps(dict(tables=[dict(table="t", ok=True)])), encoding="utf-8")
    assert c.get("/api/prism/load-report").json()["tables"][0]["table"] == "t"


def test_project_display_name_rule():
    assert display_project_name(PACK, "Residential tower") == "Residential tower B+G+3P+41"
    assert display_project_name("Saffron Heights", "Residential tower") == "Saffron Heights"
    p = LocalFileRepository().table("project")
    assert p.loc[p.project_id == "SP-01", "project_name"].item() == "Residential tower B+G+3P+41"
    for col in ("project_name", "consultant", "stage"):
        assert not p[col].astype(str).str.contains("sample", case=False).any(), col


def test_dashboards_come_from_the_files_when_trino_is_down(tmp_path):
    d = client(FakeTrino(up=False), tmp_path).get("/api/prism/dashboards").json()
    assert d["live"] is False and d["source"].startswith("Dataset files")
    assert len(d["dashboards"]) == 8 and all(t["rows"] for x in d["dashboards"] for t in x["tables"])


def test_dashboards_from_gold_and_files_have_the_same_shape(tmp_path, monkeypatch):
    from beta_demo import prism_kpis
    files = prism_kpis.dashboards()
    monkeypatch.setattr(prism_kpis, "gold_dashboards", lambda t: files)
    d = client(FakeTrino(), tmp_path).get("/api/prism/dashboards").json()
    assert d["live"] is True and "Trino" in d["source"]
    assert [[t["columns"] for t in x["tables"]] for x in d["dashboards"]] == [[t["columns"] for t in x["tables"]] for x in files]
