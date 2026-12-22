"""Uploaded drawings drive the rest: take-off -> floor schedule -> quotation (optionally for a partner request),
and the ERP assistant can read it all."""
import time

from conftest import as_user


def _takeoff(client, h):
    bid = client.post("/api/uc1a/batches/stand-in", headers=h).json()["id"]
    for _ in range(240):
        b = client.get(f"/api/uc1a/batches/{bid}").json()
        if all(f["status"] not in ("queued", "processing") for f in b["files"]):
            return bid, b
        time.sleep(0.25)
    raise AssertionError("processing did not finish")


def test_floor_schedule_follows_the_drawings(client):
    h = as_user(client, "Estimator")
    bid, b = _takeoff(client, h)
    s = client.get(f"/api/takeoff/batches/{bid}/schedule", headers=h).json()
    assert set(s["drawings"]) == {"SH-EL-LT-L07", "SH-EL-LT-B01"}
    counted = sum(int(r["count"] or 0) for r in b["per_level"] if r["symbol"] == "PD")
    assert s["totals"]["PD"] == counted > 0
    pd = next(l for l in s["lines"] if l["item_code"] == "LC-PD360-8M")
    assert pd["qty"] == s["with_spare"]["PD"] >= s["totals"]["PD"]
    assert "DL" in s["unpriced"]                      # light fittings have no item: listed, never guessed


def test_quote_from_takeoff_for_a_partner_request(client):
    h = as_user(client, "Estimator")
    bid, _ = _takeoff(client, h)
    rid = client.get("/api/uc4/requests", headers=h).json()["rows"][0]["request_id"]
    q = client.post(f"/api/takeoff/batches/{bid}/quote", headers=h, json={"partner_request_id": rid}).json()
    assert q["status"] == "Draft" and rid in q["label"]
    codes = {l["item_code"] for l in q["inputs"]["lines"]}
    assert "LC-PD360-8M" in codes and float(q["view"]["totals"]["total_selling_value"]) > 0
    linked = client.get(f"/api/takeoff/quotes?partner_request_id={rid}", headers=h).json()
    assert [x["id"] for x in linked] == [q["id"]]
    assert client.post(f"/api/takeoff/batches/{bid}/quote", headers=h, json={"partner_request_id": "NOPE"}).status_code == 404


def test_summary_for_the_assistant(client):
    h = as_user(client, "Estimator")
    bid, _ = _takeoff(client, h)
    client.post(f"/api/takeoff/batches/{bid}/quote", headers=h, json={})
    s = client.get("/api/takeoff/summary", headers=h).json()
    assert any(t["batch_id"] == bid and t["building_totals"]["PD"] > 0 for t in s["takeoffs"])
    assert s["takeoff_quotes"] and s["takeoff_quotes"][0]["batch_id"] == bid


def test_assistant_tool_reads_takeoff_records(client):
    h = as_user(client, "Estimator")
    bid, _ = _takeoff(client, h)
    client.post(f"/api/takeoff/batches/{bid}/quote", headers=h, json={})
    chat = client.app.state.uc5_chat
    user = chat.uc5.users[next(iter(chat.uc5.users))] if hasattr(chat.uc5, "users") else None
    sources = []
    r = chat._tool(user or {}, "app_records", {"what": "takeoff_counts"}, sources)
    assert r["row_count"] > 0 and sources[0]["engine"] == "Platform records"
    assert any(row[3] == "PD" and row[4] > 0 for row in sources[0]["rows"])
    r = chat._tool(user or {}, "app_records", {"what": "takeoff_quotes"}, sources)
    assert r["rows"][0][4] == bid
