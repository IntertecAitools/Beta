"""UC5 chat with the data: the SQL guard and role rules, citations, the figures check, document search and the
Bedrock request. No network: the model and Trino are scripted objects."""
import json

import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app
from beta_demo.bedrock import Bedrock, signed_request
from beta_demo.uc5_chat import ChatRefused, DocIndex, build_corpus, check_sql, gold_views, silver_schema, unsupported_figures

EST = {"X-Demo-User": "demo-estimator"}
SILVER, GOLD = set(silver_schema()), gold_views()
SALES = {"user_id": "U001", "role": "Sales", "can_see_margin": "False", "can_see_all_customers": "False"}
MD = {"user_id": "U020", "role": "Managing Director", "can_see_margin": "True", "can_see_all_customers": "True"}
KEYS = {"AWS_REGION": "us-east-1", "AWS_ACCESS_KEY_ID": "AKIATESTKEY", "AWS_SECRET_ACCESS_KEY": "test-secret-value",
        "AWS_SESSION_TOKEN": "", "BEDROCK_MODEL_ID": "us.anthropic.test-model"}


def chk(sql, user=MD, me="SR01"):
    return check_sql(sql, user, me, SILVER, GOLD)


# ---------- SQL guard ----------

@pytest.mark.parametrize("sql", [
    "DELETE FROM iceberg.beta_silver.erp_invoice",
    "SELECT 1; SELECT 2",
    "SHOW TABLES FROM iceberg.beta_silver",
    "SELECT * FROM system.runtime.queries",
    "SELECT * FROM hive.beta_bronze.erp_invoice",
    "SELECT * FROM beta_silver.erp_invoice",
    "SELECT * FROM iceberg.beta_silver.not_a_table",
])
def test_guard_refuses_anything_but_reading_the_allowed_tables(sql):
    with pytest.raises(ChatRefused):
        chk(sql)


def test_guard_adds_and_caps_the_row_limit():
    assert chk("SELECT i.invoice_id FROM iceberg.beta_silver.erp_invoice i").endswith("LIMIT 200")
    assert chk("SELECT i.invoice_id FROM iceberg.beta_silver.erp_invoice i LIMIT 5000").endswith("LIMIT 200")
    assert chk("SELECT i.invoice_id FROM iceberg.beta_silver.erp_invoice i LIMIT 5").endswith("LIMIT 5")


@pytest.mark.parametrize("sql", [
    "SELECT q.margin_pct FROM iceberg.beta_silver.erp_quotation_header q",
    "SELECT sum(l.line_cost_aed) FROM iceberg.beta_silver.erp_quotation_line l",
    "SELECT * FROM iceberg.beta_silver.erp_item_master m",
    "SELECT m.* FROM iceberg.beta_silver.erp_item_master m",
])
def test_no_cost_or_margin_without_can_see_margin(sql):
    with pytest.raises(ChatRefused, match="cost or margin"):
        chk(sql, SALES)
    chk(sql, MD)                                    # the same query is fine for a role that may see margin


def test_own_customers_only_rewrites_every_customer_table():
    q = chk("SELECT c.customer_name, count(*) AS n FROM iceberg.beta_silver.erp_quotation_header q "
            "JOIN iceberg.beta_silver.erp_customer c ON q.customer_id = c.customer_id GROUP BY 1", SALES, "SR01")
    assert "(SELECT * FROM iceberg.beta_silver.erp_quotation_header WHERE customer_id IN (SELECT customer_id FROM " \
           "iceberg.beta_silver.erp_customer WHERE salesrep_id = 'SR01')) q" in q
    assert "(SELECT * FROM iceberg.beta_silver.erp_customer WHERE salesrep_id = 'SR01') c" in q


def test_own_customers_without_alias_and_without_a_sales_rep():
    q = chk("SELECT count(*) FROM iceberg.beta_silver.erp_invoice WHERE status = 'Open'", SALES, None)
    assert "WHERE customer_id IN (SELECT customer_id FROM iceberg.beta_silver.erp_customer WHERE salesrep_id = NULL)) " \
           "erp_invoice WHERE status = 'Open'" in q


def test_own_customers_refuses_comma_joins_and_gold_views():
    with pytest.raises(ChatRefused, match="FROM or JOIN"):
        chk("SELECT 1 FROM iceberg.beta_silver.erp_salesrep r, iceberg.beta_silver.erp_customer c", SALES)
    with pytest.raises(ChatRefused, match="gold views"):
        chk("SELECT a.bucket FROM iceberg.beta_gold.ar_ageing a", SALES)
    assert "ar_ageing" in chk("SELECT a.bucket FROM iceberg.beta_gold.ar_ageing a", MD)


def test_a_table_name_inside_a_string_is_left_alone():
    q = chk("SELECT c.customer_name FROM iceberg.beta_silver.erp_customer c WHERE c.customer_name <> "
            "'FROM iceberg.beta_silver.erp_customer'", SALES)
    assert q.count("salesrep_id = 'SR01'") == 1


# ---------- figures and documents ----------

def test_figures_must_come_from_a_cited_source():
    src = [{"columns": ["customer", "amount"], "rows": [["A", 14084.62], ["B", 74565.5]], "row_count": 2}]
    assert unsupported_figures("2 invoices [S1]: 14,084.62 and 74,565.50; total 88,650.12 [S1].", src) == []
    assert unsupported_figures("Overdue by more than 90 days: 2 [S1].", src, "over 90 days?") == []
    assert unsupported_figures("The total is 99,999.00 [S1].", src) == ["99,999.00"]


def test_document_search_finds_the_gold_view_definition():
    hits = DocIndex(build_corpus()).search("ar_ageing bucket days overdue")
    assert any(h["section"] == "iceberg.beta_gold.ar_ageing" for h in hits)


# ---------- Bedrock request ----------

def test_bedrock_request_is_signed_and_never_carries_the_secret():
    req = signed_request(KEYS, "POST", "bedrock-runtime.us-east-1.amazonaws.com", "/model/us.anthropic.test-model/converse",
                         b"{}")
    auth = req.get_header("Authorization")
    assert auth.startswith("AWS4-HMAC-SHA256 Credential=AKIATESTKEY/") and "/us-east-1/bedrock/aws4_request" in auth
    assert "test-secret-value" not in json.dumps(dict(req.header_items()))


# ---------- the chat, end to end ----------

class FakeTrino:
    def __init__(self):
        self.sent = []

    def typed(self, sql):
        self.sent.append(sql)
        return ["customer_name", "open_quotes"], ["varchar", "bigint"], [["Falconcrest Electromechanical LLC 35", "2"]]


def scripted(*turns):
    """A Bedrock transport that answers with the given turns in order and keeps what it was sent."""
    sent = []

    def transport(req):
        sent.append(json.loads(req.data))
        return {"output": {"message": {"role": "assistant", "content": turns[len(sent) - 1]}}, "stopReason": "end_turn"}
    return Bedrock(KEYS, transport), sent


@pytest.fixture(scope="module")
def app_client(tmp_path_factory):
    app = create_app(state_dir=tmp_path_factory.mktemp("chat"))
    with TestClient(app) as c:
        yield app, c


def use(app, bedrock, trino):
    chat = app.state.uc5_chat
    chat._bedrock, chat.trino = bedrock, trino


def test_answer_cites_the_query_and_applies_the_role_rules(app_client):
    app, c = app_client
    sql = ("SELECT c.customer_name, count(*) AS open_quotes FROM iceberg.beta_silver.erp_quotation_header q "
           "JOIN iceberg.beta_silver.erp_customer c ON q.customer_id = c.customer_id WHERE q.status = 'Sent' GROUP BY 1")
    br, sent = scripted([{"toolUse": {"toolUseId": "t1", "name": "query_data", "input": {"sql": sql, "purpose": "open quotes"}}}],
                        [{"text": "Falconcrest Electromechanical LLC 35 has the most open quotes: 2 [S1]."}])
    t = FakeTrino()
    use(app, br, t)
    r = c.post("/api/uc5/chat", headers=EST, json={"ast_user_id": "U001", "question": "Which customer has most open quotes?"}).json()
    assert r["cited"] == ["S1"] and r["checked"]["unsupported"] == [] and not r["failed"]
    assert r["sources"][0]["engine"] == "Data platform (Trino)" and r["sources"][0]["filters"] == ["own customers only (role rule)"]
    assert "salesrep_id = 'SR01'" in t.sent[0] and r["sources"][0]["sql"] == t.sent[0]
    # the prompt carries the role, hides cost and margin columns, and offers the three tools
    system = sent[0]["system"][0]["text"]
    assert "role Sales" in system and "margin_pct" not in system and "iceberg.beta_gold" not in system
    assert [x["toolSpec"]["name"] for x in sent[0]["toolConfig"]["tools"]] == ["run_approved_question", "query_data", "app_records", "search_documents"]
    log = c.get("/api/uc5/chat/log", headers=EST).json()
    assert log[0]["question"] == "Which customer has most open quotes?" and log[0]["ast_role"] == "Sales"


def test_a_refused_query_goes_back_to_the_model_and_never_runs(app_client):
    app, c = app_client
    br, sent = scripted(
        [{"toolUse": {"toolUseId": "t1", "name": "query_data",
                      "input": {"sql": "SELECT avg(q.margin_pct) FROM iceberg.beta_silver.erp_quotation_header q", "purpose": "margin"}}}],
        [{"text": "I cannot share margin figures for the Sales role."}])
    t = FakeTrino()
    use(app, br, t)
    r = c.post("/api/uc5/chat", headers=EST, json={"ast_user_id": "U001", "question": "What is our average margin?"}).json()
    assert t.sent == [] and r["steps"][0]["outcome"] == "refused" and "cost or margin" in r["steps"][0]["detail"]
    tool_result = sent[1]["messages"][-1]["content"][0]["toolResult"]["content"][0]["json"]
    assert "refused" in tool_result


def test_bank_question_and_document_sources(app_client):
    app, c = app_client
    br, _ = scripted([{"toolUse": {"toolUseId": "t1", "name": "run_approved_question", "input": {"question_id": "QB06"}}},
                      {"toolUse": {"toolUseId": "t2", "name": "search_documents", "input": {"query": "ar_ageing bucket"}}}],
                     [{"text": "2 invoices are over 90 days overdue [S1]; buckets are defined in the gold view [S2]."}])
    use(app, br, FakeTrino())
    app.state.uc5.prism = None                     # the bank question runs on the dataset files here
    r = c.post("/api/uc5/chat", headers=EST, json={"ast_user_id": "U015", "question": "Overdue invoices over 90 days?"}).json()
    s1 = r["sources"][0]
    assert s1["title"].startswith("QB06") and s1["row_count"] == 2 and s1["kind"] == "data"
    assert r["sources"][1]["kind"] == "document" and r["cited"] == ["S1", "S2"] and r["checked"]["unsupported"] == []


def test_status_names_the_model_and_never_a_key(app_client):
    app, c = app_client
    use(app, Bedrock(KEYS, lambda req: {}), FakeTrino())
    s = c.get("/api/uc5/chat/status", headers=EST).json()
    assert s["configured"] is True and s["model"] == "us.anthropic.test-model" and s["passages"] > 50
    assert "AKIATESTKEY" not in json.dumps(s) and "test-secret-value" not in json.dumps(s)
