"""UC5 ERP assistant, constrained to the approved question bank (synthetic ERP)."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app
from beta_demo.uc5 import OUTSIDE, QUERIES

EST = {"X-Demo-User": "demo-estimator"}


@pytest.fixture(scope="module")
def app_client(tmp_path_factory):
    app = create_app(state_dir=tmp_path_factory.mktemp("uc5"))
    with TestClient(app) as c:
        yield app, c


@pytest.fixture(scope="module")
def client(app_client):
    return app_client[1]


def ask(c, user, qid=None, text=None):
    return c.post("/api/uc5/ask", headers=EST, json=dict(ast_user_id=user, question_id=qid, text=text)).json()


def test_every_bank_question_has_an_approved_query(client):
    b = client.get("/api/uc5/bank").json()
    assert [q["question_id"] for q in b["questions"]] == [f"QB{i:02d}" for i in range(1, 21)]
    assert set(QUERIES) == {q["question_id"] for q in b["questions"]}
    assert b["as_of"] == "2026-11-30"
    derived = {q["question_id"]: q["derived"] for q in b["questions"] if q["derived"]}
    assert set(derived) == {"QB04", "QB07"}                   # the two gold.* tables not in the dataset


def test_answer_shows_tables_filters_and_the_query_that_ran(app_client):
    app, c = app_client
    a = ask(c, "U015", "QB06")                                 # Finance: overdue invoices (BRD story)
    assert a["status"] == "answered" and a["tables"] == ["erp_customer", "erp_invoice"]
    assert "i.due_date < date(:today, '-90 days')" in a["sql"] and a["params"] == {"today": "2026-11-30"}
    rows = app.state.uc5.conn.execute(a["sql"], a["params"]).fetchall()
    assert len(rows) == a["row_count"] == 2
    assert "Synthetic" in a["label"]


def test_queries_are_read_only(app_client):
    app, _ = app_client
    with pytest.raises(sqlite3.OperationalError):
        app.state.uc5.conn.execute("DELETE FROM erp_invoice")


OUT_OF_ROLE = {"Sales": ("U001", "QB08"), "Partner desk": ("U025", "QB06"), "Store": ("U022", "QB04"),
               "Procurement": ("U027", "QB08"), "Design": ("U029", "QB04")}


@pytest.mark.parametrize("role", sorted(OUT_OF_ROLE))
def test_each_restricted_role_is_refused_an_out_of_role_question_and_it_is_logged(client, role):
    user, qid = OUT_OF_ROLE[role]
    a = ask(client, user, qid)
    assert a["status"] == "refused" and "before the query ran" in a["message"]
    assert a["rule"].startswith(("can_see_margin is False", "can_see_all_customers is False"))
    ref = client.get("/api/uc5/log").json()["refusals"]
    assert any(r["ast_user"] == user and r["question_id"] == qid and r["ast_role"] == role and r["rule"] and r["at"]
               for r in ref)


def test_margin_question_refused_without_can_see_margin_and_answered_with_it(client):
    for user in ("U001", "U022", "U025", "U027", "U029"):
        assert ask(client, user, "QB08")["status"] == "refused"
    for user in ("U010", "U015", "U019"):
        a = ask(client, user, "QB08")
        assert a["status"] == "answered" and a["rows"][0]["margin_pct"] > 0


def test_roles_with_both_permissions_have_no_out_of_role_question(client):
    # Estimation, Finance and Management have can_see_margin and can_see_all_customers: nothing in the bank is refused.
    for user in ("U010", "U015", "U019"):
        assert all(ask(client, user, f"QB{i:02d}")["status"] == "answered" for i in range(1, 21))


def test_own_customers_only_for_sales(client):
    mine = ask(client, "U001", "QB03")
    allc = ask(client, "U019", "QB03")
    assert any("own customers only" in f for f in mine["filters"]) and ":me" in mine["sql"]
    assert allc["filters"] == [] and ":me" not in allc["sql"]
    assert mine["row_count"] < allc["row_count"]
    cust = {r["customer_id"] for r in allc["rows"]}
    import csv
    from beta_demo.repository import LocalFileRepository
    reps = {r["customer_id"]: r["salesrep_id"] for r in LocalFileRepository().rows("customer")}
    assert all(reps[r["customer_id"]] == "SR01" for r in mine["rows"])
    assert any(reps[c] != "SR01" for c in cust)
    none = ask(client, "U009", "QB03")                         # Sales user 9: no linked sales rep
    assert none["row_count"] == 0 and any("no linked sales rep" in f for f in none["filters"])


def test_free_text_matched_and_confirmed_or_refused(client):
    m = ask(client, "U022", text="how many KNX presence detectors are in stock")
    assert m["status"] == "confirm" and m["match"]["match"] == "QB09"
    out = ask(client, "U022", text="what is the weather in Dubai tomorrow")
    assert out["status"] == "outside_bank" and out["message"] == OUTSIDE


def test_feedback_is_stored_and_audited(client):
    a = ask(client, "U022", "QB09")
    f = client.post(f"/api/uc5/answers/{a['ask_id']}/feedback", headers=EST, json=dict(vote="up")).json()
    assert f["vote"] == "up"
    assert any(e["action"] == "uc5_feedback" for e in client.get("/api/audit").json())
    assert client.post(f"/api/uc5/answers/{a['ask_id']}/feedback", headers=EST, json=dict(vote="maybe")).status_code == 422


def test_benchmark_20_of_20_against_the_independent_reference_and_latency(client):
    b = client.post("/api/uc5/benchmark", headers=EST).json()
    print(f"\nUC5 benchmark: {b['passed']}/{b['total']} equal to the reference; median {b['median_ms']} ms, worst {b['worst_ms']} ms; "
          f"empty answers: {b['empty']}")
    assert b["passed"] == 20 and b["total"] == 20
    assert b["label"] == "Reference computed by Intertec, not Beta's expected answers (BRD Q6 open)"
    assert b["median_ms"] < 5000
    assert set(b["empty"]) == {"QB01", "QB11", "QB19"}      # empty at the as-of date: they agree trivially


def test_simulated_history_is_labelled_and_not_accuracy(client):
    h = client.get("/api/uc5/history").json()
    assert h["rows"] == 1150 and h["scenarios"] == ["pov_simulated"]
    assert "not measured accuracy" in h["label"]


# ---------------------------------------------------------------- as-of date (OQ-UC5-1) and empty answers

DIFFERS_ON_7_DEC = ["QB04", "QB05", "QB06", "QB07", "QB11", "QB13", "QB16", "QB17"]


def test_date_dependent_answers_show_7_december_where_they_differ(client):
    a = ask(client, "U015", "QB07")
    assert a["as_of"] == "2026-11-30" and a["alt"]["as_of"] == "2026-12-07"
    assert "OQ-UC5-1" in a["alt_note"] and "reference date for ageing 7 December 2026" in a["alt_note"]
    nov = {r["bucket"]: r["invoices"] for r in a["rows"]}
    dec = {r["bucket"]: r["invoices"] for r in a["alt"]["rows"]}
    assert (nov["0 not yet due"], nov["1 1-30 days"]) == (41, 4) and (dec["0 not yet due"], dec["1 1-30 days"]) == (38, 7)
    same = ask(client, "U001", "QB03")                       # last quarter is Q3 2026 on both dates
    assert same["alt"] is None and same["alt_note"].startswith("Same answer on 2026-12-07")
    nodate = ask(client, "U022", "QB09")                     # stock snapshot: no date parameter
    assert nodate["alt"] is None and nodate["alt_note"] is None


def test_benchmark_agrees_with_the_reference_on_both_dates(client):
    b = client.post("/api/uc5/benchmark", headers=EST).json()
    print(f"\nUC5 benchmark: {b['passed']}/20 on {b['as_of']}, {b['alt_passed']}/20 on {b['alt_as_of']}; differ: {b['alt_differs']}")
    assert b["passed"] == 20 and b["alt_passed"] == 20
    assert b["alt_differs"] == DIFFERS_ON_7_DEC


@pytest.mark.parametrize("user,qid,kind,text", [
    ("U001", "QB01", "Filter, not data", "4 quotations above AED 100,000 are pending approval"),
    ("U027", "QB11", "Data", "earliest ETA of a purchase order still in transit is 2026-12-04"),
    ("U001", "QB19", "Data", "oldest quotation still 'Sent' was sent on 2026-09-24"),
])
def test_empty_answers_say_no_rows_with_the_filters_and_why(client, user, qid, kind, text):
    a = ask(client, user, qid)
    assert a["row_count"] == 0
    e = a["empty"]
    assert e["message"] == "No rows at this date (2026-11-30)." and e["where"] and e["reason"].startswith(kind) and text in e["reason"]


def test_qb04_and_qb07_notes_name_the_dataset_gold_views(client):
    q = {x["question_id"]: x for x in client.get("/api/uc5/bank").json()["questions"]}
    assert "sql/prism_gold_views.sql" in q["QB04"]["derived"] and "OQ-UC5-2" in q["QB04"]["derived"]
    assert "sql/prism_gold_views.sql" in q["QB07"]["derived"] and "2026-12-07" in q["QB07"]["derived"]
