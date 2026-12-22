"""Part 2.2: measured checks for three BRD demo acceptance lines.

(a) UC3: a margin change recalculates in under 1 s (20 runs through POST /api/uc3/price, the call the
    Costing screen makes when the margin changes; median and worst printed).
(b) UC1B: one schedule level in under a minute (the largest level of specimen 3, and the demo's level).
(c) The approved quotation reaches the home summary after approval. The home summary is built from
    GET /api/uc3/quotes; it is the app's own summary, not PRISM dashboard D3 (label tested in part2.test.tsx).

Run with -s to see the timings.
"""
import statistics
import time

import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app

EST = {"X-Demo-User": "demo-estimator"}
GM = {"X-Demo-User": "demo-gm-sales"}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with TestClient(create_app(state_dir=tmp_path_factory.mktemp("p2"), seed_demo=True)) as c:
        yield c


def test_margin_change_recalculates_in_under_one_second(client):
    lines = [dict(item_code=x["item_code"], qty=x["qty"]) for x in client.get("/api/uc3/sp01").json()["lines"]]
    times, totals = [], set()
    for i in range(20):
        margin = f"{0.10 + i * 0.005:.3f}"          # 10.0% to 19.5%: a different margin each run
        t = time.perf_counter()
        r = client.post("/api/uc3/price", headers=EST,
                        json=dict(lines=lines, margin_pct=margin, tc_allowance="40000", vat_enabled=False))
        times.append(time.perf_counter() - t)
        assert r.status_code == 200, r.text
        totals.add(r.json()["totals"]["total_selling_value"])
    med, worst = statistics.median(times), max(times)
    print(f"\n(a) margin change, 20 runs through POST /api/uc3/price: median {med * 1000:.1f} ms, worst {worst * 1000:.1f} ms")
    assert len(totals) == 20, "each margin must give its own total"
    assert worst < 1.0


@pytest.mark.parametrize("level", ["2nd", "5th"])   # 2nd is the largest level (258 lines); 5th is the demo's level
def test_one_schedule_level_in_under_a_minute(client, level):
    t = time.perf_counter()
    r = client.post(f"/api/uc1b/schedules/specimen/specimen3?level={level}", headers=EST)
    wall = time.perf_counter() - t
    assert r.status_code == 200, r.text
    s = r.json()
    print(f"\n(b) specimen 3 level {level}: {len(s['lines'])} lines, {wall:.2f} s wall clock (compute {s['compute_seconds']} s)")
    assert len(s["lines"]) > 0
    assert all(l["level"] == level for l in s["lines"])
    assert wall < 60


def test_approved_quotation_reaches_the_home_summary(client):
    rows = client.get("/api/uc3/quotes", headers=EST).json()
    q = next(r for r in rows if r["quote_no"] == "Q-BI-0001")
    assert q["status"] == "Pending approval" and q["submitted_total"] == "348423.53"
    r = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=GM, json=dict(decision="approve", comment="demo"))
    assert r.status_code == 200, r.text
    after = {x["id"]: x for x in client.get("/api/uc3/quotes", headers=EST).json()}[q["id"]]
    print(f"\n(c) after approval the home summary source shows {after['quote_no']} {after['status']} {after['submitted_total']}")
    assert after["status"] == "Approved"
    assert after["submitted_total"] == "348423.53"
    assert after["approved_by"] == "demo-gm-sales"
