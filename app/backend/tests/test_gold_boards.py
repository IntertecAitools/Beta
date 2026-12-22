"""Dashboards D1 to D6 on the PRISM gold views: the queries stay read-only on gold, and each board is built from them."""
import re

from fastapi import FastAPI
from fastapi.testclient import TestClient

from beta_demo import gold_boards, prism


class BoardTrino:
    """Answers each board query with typed rows shaped like Trino's, and counts the queries."""

    def __init__(self, up=True):
        self._up = up
        self.calls = []

    def up(self):
        return self._up

    def typed(self, sql, timeout=60):
        self.calls.append(sql)
        if not self._up:
            raise RuntimeError("Trino is not answering")
        board = next(b for b in gold_boards.BOARDS if sql in board_sql(b))
        if sql == board["tilesSql"]:
            cols = [t["col"] for t in board["tiles"]]
            return cols, ["decimal(18,2)"] * len(cols), [[str(10 + i) for i in range(len(cols))]]
        for c in board["charts"]:
            if sql == c["sql"]:
                series = [s["col"] for s in c.get("series") or [{"col": "value"}]]
                return ["label", *series], ["varchar", *["bigint"] * len(series)], [["2025-01-01", *[5] * len(series)], ["2025-02-01", *[7] * len(series)]]
        cols = [c["col"] for c in board["table"]["columns"]]
        return cols, ["varchar"] * len(cols), [[f"{c}-1" for c in cols]]


def board_sql(b):
    return [b["tilesSql"], b["table"]["sql"], *[c["sql"] for c in b["charts"]]]


def client(trino):
    app = FastAPI()
    app.include_router(prism.router(lambda: {"id": "u"}, trino=trino))
    return TestClient(app)


def test_six_boards_with_every_query_read_only_on_gold():
    assert [b["key"] for b in gold_boards.BOARDS] == ["D1", "D2", "D3", "D4", "D5", "D6"]
    queries = [q for b in gold_boards.BOARDS for q in board_sql(b)]
    assert len(queries) == 32
    for q in queries:
        assert gold_boards.check(q) == q
        assert set(re.findall(r"\b(iceberg|hive)\.(\w+)\.", q)) <= {("iceberg", "beta_gold")}


def test_check_refuses_anything_but_one_select_on_gold():
    for bad in ["DROP TABLE iceberg.beta_gold.ar_ageing", "SELECT 1; SELECT 2", "SELECT * FROM iceberg.beta_silver.erp_invoice",
                "SELECT * FROM hive.beta_bronze.erp_invoice", "INSERT INTO iceberg.beta_gold.ar_ageing SELECT 1", "SELECT * FROM system.runtime.queries"]:
        try:
            gold_boards.check(bad)
        except ValueError:
            continue
        raise AssertionError(f"accepted: {bad}")


def test_dataset_label_columns_never_shown():
    for b in gold_boards.BOARDS:
        shown = [c["col"] for c in b["table"]["columns"]] + [t["col"] for t in b["tiles"]]
        assert not set(shown) & {"scenario", "is_sample_pack", "is_synthetic"}
        assert "sample" not in str(b).lower() and "synthetic" not in str(b).lower()


def test_board_is_built_from_its_queries():
    t = BoardTrino()
    out = gold_boards.build(gold_boards.spec("D1"), t)
    assert out["key"] == "D1" and len(t.calls) == 4
    assert [x["value"] for x in out["tiles"]] == [10.0, 11.0, 12.0, 13.0, 14.0]
    assert out["tiles"][0]["label"] == "Hours saved by AI" and out["tiles"][0]["fmt"] == "hours"
    line = next(c for c in out["charts"] if c["kind"] == "line")
    assert line["labels"] == ["2025-01-01", "2025-02-01"]
    assert [s["label"] for s in line["series"]] == ["Value quoted", "Value won"] and line["series"][0]["values"] == [5, 7]
    assert out["table"]["columns"][0] == {"label": "Use case", "fmt": "text"}
    assert out["table"]["rows"][0][0] == "use_case-1"
    assert out["queried_at"]


def test_routes_list_then_build_and_cache():
    t = BoardTrino()
    c = client(t)
    listed = c.get("/api/prism/boards").json()
    assert [b["key"] for b in listed["boards"]] == ["D1", "D2", "D3", "D4", "D5", "D6"]
    assert "sql" not in str(listed).lower()
    gold_boards.CACHE.clear()
    t.calls.clear()
    first = c.get("/api/prism/boards/D5").json()
    n = len(t.calls)
    assert first["title"].startswith("Receivables") and n == 6
    assert c.get("/api/prism/boards/D5").json() == first and len(t.calls) == n
    assert c.get("/api/prism/boards/D9").status_code == 404


def test_trino_down_is_a_503_not_a_crash():
    gold_boards.CACHE.clear()
    r = client(BoardTrino(up=False)).get("/api/prism/boards/D1")
    assert r.status_code == 503


def test_refresh_reads_every_board_into_the_cache():
    gold_boards.CACHE.clear()
    t = BoardTrino()
    gold_boards.refresh(t)
    assert sorted(gold_boards.CACHE) == ["D1", "D2", "D3", "D4", "D5", "D6"] and len(t.calls) == 32
