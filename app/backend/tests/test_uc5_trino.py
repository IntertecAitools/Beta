"""UC5 through PRISM (step 11): the SQLite-to-Trino rewrite, the read-only guard and the fallback to the files.
No network: Trino is replaced by small objects."""
import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app
from beta_demo.uc5 import QUERIES
from beta_demo.uc5_trino import Uc5Trino, to_trino

EST = {"X-Demo-User": "demo-estimator"}


def test_rewrite_dates_functions_and_schema():
    q = to_trino("SELECT c.name, julianday(:today) - julianday(i.due_date) AS d FROM erp_invoice i "
                 "JOIN erp_customer c ON c.customer_id = i.customer_id WHERE i.due_date < date(:today, '-90 days')",
                 {"today": "2026-11-30"})
    assert "FROM iceberg.beta_silver.erp_invoice i" in q and "JOIN iceberg.beta_silver.erp_customer c" in q
    assert "date_diff('day', CAST(i.due_date AS DATE), CAST(DATE '2026-11-30' AS DATE))" in q
    assert "date_add('day', -90, CAST(DATE '2026-11-30' AS DATE))" in q
    assert ":today" not in q and "julianday" not in q


def test_rewrite_aggregates():
    q = to_trino("SELECT group_concat(x.a, '; '), SUM(x.s = 'Won'), substr(x.d, 1, 7) FROM erp_quote x "
                 "WHERE x.meets_acoustic_limit = 0", {})
    assert "array_join(array_agg(x.a), '; ')" in q
    assert "SUM(CASE WHEN x.s = 'Won' THEN 1 ELSE 0 END)" in q
    assert "substr(CAST(x.d AS VARCHAR), 1, 7)" in q and "x.meets_acoustic_limit = false" in q


@pytest.mark.parametrize("name,value", [("today", "2026-11-30'; DROP"), ("rep", "R1' OR '1'='1")])
def test_parameters_are_checked_before_they_are_written(name, value):
    with pytest.raises(ValueError):
        to_trino(f"SELECT 1 FROM erp_invoice WHERE x = :{name}", {name: value})


def test_every_bank_query_rewrites_to_one_select():
    for qid, d in QUERIES.items():
        q = to_trino(d["sql"].replace("{own}", ""), {})
        assert q.lstrip().upper().startswith("SELECT"), qid


class FakeTrino:
    def __init__(self):
        self.sent = []

    def typed(self, sql):
        self.sent.append(sql)
        return ["n", "amount", "at"], ["bigint", "decimal(12,2)", "timestamp(6)"], [["3", "10.50", "2026-11-30 09:15:00.000000"]]


def test_run_sends_one_select_and_converts_types():
    t = FakeTrino()
    sql, cols, rows = Uc5Trino(t).run("SELECT n FROM erp_invoice WHERE d < :today", {"today": "2026-11-30"})
    assert cols == ["n", "amount", "at"] and rows == [(3, 10.5, "2026-11-30T09:15")]
    assert t.sent == [sql] and "iceberg.beta_silver.erp_invoice" in sql


@pytest.mark.parametrize("sql", ["DELETE FROM erp_invoice", "SELECT 1; DROP TABLE erp_invoice"])
def test_run_refuses_anything_but_one_select(sql):
    t = FakeTrino()
    with pytest.raises(ValueError):
        Uc5Trino(t).run(sql, {})
    assert t.sent == []


def test_semicolon_inside_a_string_is_allowed():
    t = FakeTrino()
    Uc5Trino(t).run("SELECT group_concat(a.b, '; ') FROM erp_customer a", {})
    assert len(t.sent) == 1


@pytest.fixture(scope="module")
def app_client(tmp_path_factory):
    app = create_app(state_dir=tmp_path_factory.mktemp("uc5t"))
    with TestClient(app) as c:
        yield app, c


def ask(c, qid):
    return c.post("/api/uc5/ask", headers=EST, json=dict(ast_user_id="U015", question_id=qid)).json()


def test_answer_comes_from_prism_when_trino_answers(app_client):
    app, c = app_client
    files = ask(c, "QB06")
    assert files["source"] == "files" and files.get("prism_sql") is None

    class Rows:
        def run(self, sql, params):
            return to_trino(sql, params), list(files["columns"]), [tuple(r[k] for k in files["columns"]) for r in files["rows"]]

    app.state.uc5.prism = Rows()
    try:
        a = ask(c, "QB06")
    finally:
        app.state.uc5.prism = None
    assert a["source"] == "prism" and "iceberg.beta_silver.erp_invoice" in a["prism_sql"]
    assert a["rows"] == files["rows"] and "Data platform" in a["read_only"]


def test_answer_falls_back_to_the_files_when_trino_does_not_answer(app_client):
    app, c = app_client
    files = ask(c, "QB06")

    class Down:
        def run(self, sql, params):
            raise OSError("connection refused")

    app.state.uc5.prism = Down()
    try:
        a = ask(c, "QB06")
    finally:
        app.state.uc5.prism = None
    assert a["status"] == "answered" and a["source"].startswith("files") and a["rows"] == files["rows"]
