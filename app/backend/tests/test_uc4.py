"""UC4 partner request triage (synthetic partner-portal dataset, simulated portal)."""
import csv
import time

import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app
from beta_demo.repository import LocalFileRepository

EST = {"X-Demo-User": "demo-estimator"}
GM = {"X-Demo-User": "demo-gm-sales"}
DATA = LocalFileRepository().docs_dir / "Beta_PRISM_Demo_Dataset_1" / "data" / "partner_portal"


def _csv(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with TestClient(create_app(state_dir=tmp_path_factory.mktemp("uc4"))) as c:
        yield c


@pytest.fixture(scope="module")
def raw():
    req = _csv("ptl_request.csv")
    miss = {}
    for m in _csv("ptl_request_missing_field.csv"):
        miss.setdefault(m["request_id"], []).append(m["missing_field"])
    return req, miss


def test_required_fields_are_the_observed_missing_fields_per_scope(client, raw):
    req, miss = raw
    scope = {r["request_id"]: r["scope"] for r in req}
    observed = {}
    for rid, fs in miss.items():
        observed.setdefault(scope[rid], set()).update(fs)
    cfg = client.get("/api/uc4/required-fields").json()
    assert {s: set(f) for s, f in cfg["required"].items()} == observed
    assert cfg["label"] == "Derived by Intertec from the observed missing fields; Beta's list not supplied"
    assert {s: len(f) for s, f in cfg["required"].items()} == {
        "HVAC air outlets": 10, "Mixed": 10, "Fans and ventilation": 9, "Lighting control": 9}


def test_missing_fields_equal_the_dataset_rows_for_all_330(client, raw):
    req, miss = raw
    assert len(req) == 330
    for r in req:
        t = client.get(f"/api/uc4/requests/{r['request_id']}").json()
        assert sorted(t["missing"] + t["missing_not_in_required_list"]) == sorted(miss.get(r["request_id"], [])), r["request_id"]
        assert t["missing_not_in_required_list"] == []
        assert len(t["missing"]) == int(r["fields_missing_count"])


def test_draft_reply_lists_exactly_the_missing_fields_for_all_330(client, raw):
    req, miss = raw
    for r in req:
        t = client.get(f"/api/uc4/requests/{r['request_id']}").json()
        d = t["draft_reply"]
        want = miss.get(r["request_id"], [])
        assert d["needed"] == bool(want)
        assert sorted(d["fields"]) == sorted(want)
        listed = [l[2:] for l in d["text"].splitlines() if l.startswith("- ")]
        assert sorted(listed) == sorted(want), r["request_id"]


def test_completeness_reproduced_except_where_the_derived_list_has_9_fields(client, raw):
    req, _ = raw
    chk = client.get("/api/uc4/completeness-check").json()
    assert chk["requests"] == 330 and chk["missing_set_equals_rows"] == 330 and chk["count_equals_rows"] == 330
    expected_bad = {s: sorted(r["request_id"] for r in req if r["scope"] == s and int(r["fields_missing_count"]) > 0)
                    for s in ("Fans and ventilation", "Lighting control")}
    assert {s: sorted(v["requests"]) for s, v in chk["not_reproduced"].items()} == expected_bad
    assert chk["completeness_reproduced"] == 330 - 21 - 34
    t = client.get(f"/api/uc4/requests/{expected_bad['Lighting control'][0]}").json()
    assert t["reproduction"]["reproduced"] is False and "not padded" in t["reproduction"]["reason"]


def test_triage_of_one_request_takes_under_a_minute(client):
    t0 = time.perf_counter()
    t = client.get("/api/uc4/requests/PRQ00004").json()
    wall = time.perf_counter() - t0
    print(f"\nUC4 triage of PRQ00004: {wall * 1000:.1f} ms wall clock (server {t['triage_ms']} ms)")
    assert wall < 60 and t["missing"]


def test_new_request_from_the_simulated_portal_form(client):
    cfg = client.get("/api/uc4/required-fields").json()["required"]["HVAC air outlets"]
    provided = [f for f in cfg if f not in ("Airflow per outlet", "Required delivery date")]
    t = client.post("/api/uc4/requests", headers=EST, json=dict(partner_id="PT023", country="Kenya", scope="HVAC air outlets",
                                                                channel="Portal", attachments=2, provided=provided)).json()
    assert t["request_id"].startswith("NEW-") and t["origin"] == "simulated portal form"
    assert sorted(t["missing"]) == ["Airflow per outlet", "Required delivery date"]
    assert t["completeness_pct"] == 80.0                 # BRD UC4 story: 80% complete, two items missing
    assert "Not demonstrable" in t["attachments_note"]
    bad = client.post("/api/uc4/requests", headers=EST, json=dict(partner_id="PT023", country="Kenya", scope="Elevators"))
    assert bad.status_code == 422


def test_reply_approval_is_audited_and_sending_simulated(client):
    t = client.post("/api/uc4/requests/PRQ00004/reply/approve", headers=GM).json()
    rep = t["replies"][-1]
    assert rep["approved_by"] == "demo-gm-sales" and rep["approved_role"] == "GM Sales" and rep["approved_at"]
    assert rep["status"] == "Sent (simulated: no email sent)"
    ev = [e for e in client.get("/api/audit").json() if e["action"] == "uc4_approve_reply"]
    assert ev and ev[0]["entity_id"] == "PRQ00004" and ev[0]["role"] == "GM Sales" and ev[0]["ts"]
    assert client.post("/api/uc4/requests/PRQ00001/reply/approve", headers=GM).status_code == 409   # complete
    assert "French" in t["reply_note"] and "not built" in t["reply_note"]


def test_complete_request_routed_by_the_demo_rule(client):
    t = client.post("/api/uc4/requests/PRQ00001/route", headers=EST).json()
    r = t["routes"][-1]
    assert (t["scope"], r["use_case"], r["owner"]) == ("HVAC air outlets", "UC1B", "Sales Rep 07")
    assert t["route_proposal"]["label"] == "demo rule"
    assert client.post("/api/uc4/requests/PRQ00004/route", headers=EST).status_code == 409        # incomplete


def test_required_fields_editor_is_audited_and_changes_triage(client, tmp_path):
    with TestClient(create_app(state_dir=tmp_path)) as c:
        rows = c.get("/api/uc4/required-fields").json()["rows"]
        keep = [dict(scope=r["scope"], field=r["field"]) for r in rows if r["field"] != "Airflow per outlet"]
        v = c.put("/api/uc4/required-fields", headers=EST, json=dict(rows=keep, comment="test")).json()
        assert v["edited"] and all("Airflow per outlet" not in f for f in v["required"].values())
        t = c.get("/api/uc4/requests/PRQ00004").json()
        assert t["missing_not_in_required_list"] == ["Airflow per outlet"]
        ev = [e for e in c.get("/api/audit").json() if e["action"] == "uc4_edit_required_fields"]
        assert ev and ["HVAC air outlets", "Airflow per outlet"] in ev[0]["detail"]["removed"]
        assert c.put("/api/uc4/required-fields", headers=EST, json=dict(rows=[])).status_code == 422


def test_metrics_from_ptl_request_and_labelled(client, raw):
    req, _ = raw
    m = client.get("/api/uc4/metrics").json()
    o = m["overall"]
    assert o["requests"] == 330 and o["incomplete_on_arrival"] == sum(int(r["fields_missing_count"]) > 0 for r in req)
    assert o["incomplete_on_arrival"] == 159 and o["incomplete_share_pct"] == 48.2   # BRD: 48% of 330 arrived incomplete
    print(f"\nUC4 metrics: median first reply {o['median_first_reply_hours']} h, median days to quote {o['median_days_to_quote']}")
    assert round(o["median_first_reply_hours"]) == 21 and o["median_days_to_quote"] == 7.1   # BRD: 21 hours, 7.1 days
    assert "not dashboard D4" in m["label"]
    assert m["most_missing_fields"][0]["field"] == "Required delivery date"


def test_attachment_reading_is_not_built(client):
    r = client.post("/api/uc4/requests/PRQ00001/attachments/extract", headers=EST)
    assert r.status_code == 501
