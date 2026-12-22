"""F1 (FR-2-01): editable floor-grouping rules applied to the SCH roll-up, on Beta's demo SCH (dsg_floor_schedule.csv).
The defaults are derived by Intertec from the SCH tab; Beta's grouping rules were not supplied."""
import math

import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app

EST = {"X-Demo-User": "demo-estimator"}
GM = {"X-Demo-User": "demo-gm-sales"}
URL = "/api/uc2/floor-rules?project=SP-01"


@pytest.fixture()
def client(tmp_path):
    with TestClient(create_app(state_dir=tmp_path)) as c:
        yield c


def test_defaults_cover_every_real_sch_row_and_are_labelled(client):
    d = client.get(URL, headers=EST).json()
    assert d["version"] == 0 and d["updated_by"] is None
    assert "derived by Intertec" in d["source_label"]
    floors = [r["floors"] for r in d["rules"]]
    assert len(floors) == 16 and floors[0] == "4TH-6TH" and floors[-1] == "LANDSCAPE"
    kinds = {r["floors"]: r["kind"] for r in d["rules"]}
    assert kinds["ROOF"] == "roof" and kinds["LANDSCAPE"] == "landscape"
    assert kinds["7TH-9TH"] == "typical" and kinds["22ND-23RD"] == "typical"     # 16/4/2 over 2 floors = 8/2/1 per floor
    assert kinds["4TH-6TH"] == "amenity"                                         # the only row with gym/toilet detectors
    assert kinds["24TH-26TH"] == "differing"                                     # 6/2/1 per floor, not 8/2/1
    # The illustrative basement/podium rows are not Beta data and get no rule.
    assert not {"BASEMENT", "PODIUM 1"} & set(floors)


def test_default_rollup_keeps_every_existing_number(client):
    d = client.get(URL, headers=EST).json()
    sch = client.get("/api/uc2/sch?project=SP-01").json()
    ru = d["rollup"]
    for c, t in sch["totals"].items():
        assert ru["totals"][c]["base"] == t["base"] and ru["totals"][c]["with_spare"] == t["with_spare"]
    assert ru["presence"]["with_spare"] == 462 and ru["costing_sheet_pc"] == 513 and ru["pc_gap"] == 51
    assert ru["costing_sheet_hb"] == 159 and ru["hb_gap"] == 159
    assert sum(g["floors"] for g in ru["groups"]) == sum(g["floors_in_group"] for g in sch["groups"])


def test_spare_is_five_percent_rounded_up_per_column(client):
    ru = client.get(URL, headers=EST).json()["rollup"]
    for c, t in ru["totals"].items():
        assert t["with_spare"] == math.ceil(t["base"] * 1.05 - 1e-9)


def _rules(client):
    return client.get(URL, headers=EST).json()["rules"]


def test_edit_is_role_limited_audited_and_recalculates(client):
    rules = _rules(client)
    roof = next(r for r in rules if r["floors"] == "ROOF")
    roof["kind"], roof["note"] = "excluded", "test: roof not counted"
    assert client.put(URL, json={"rules": rules}, headers=GM).status_code == 403
    r = client.put(URL, json={"rules": rules}, headers=EST)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["version"] == 1 and d["updated_by"] == "Estimator"
    ru = d["rollup"]
    # Roof holds 4 P and 2 C. Bases 312 -> 308 and 84 -> 82; spare per column: ceil(308 x 1.05) = 324, ceil(82 x 1.05) = 87.
    assert ru["totals"]["corridor_lobby_P"]["base"] == 308 and ru["totals"]["stair_C"]["base"] == 82
    assert ru["totals"]["corridor_lobby_P"]["with_spare"] == 324 and ru["totals"]["stair_C"]["with_spare"] == 87
    assert ru["presence"]["with_spare"] == 324 + 87 + 42 + 3 == 456 and ru["pc_gap"] == 513 - 456
    ev = next(e for e in client.get("/api/audit").json() if e["action"] == "save_floor_rules")
    assert ev["role"] == "Estimator" and ev["entity_id"] == "SP-01"
    assert ev["detail"]["version"] == 1
    before = {x["floors"]: x["kind"] for x in ev["detail"]["before"]}
    after = {x["floors"]: x["kind"] for x in ev["detail"]["after"]}
    assert before["ROOF"] == "roof" and after["ROOF"] == "excluded"
    # Beta's SCH itself is unchanged: the roll-up is the only thing the rules change.
    assert client.get("/api/uc2/sch?project=SP-01").json()["presence"]["with_spare"] == 462
    assert client.get(URL, headers=EST).json()["version"] == 1


def test_regrouping_moves_counts_between_groups_without_changing_totals(client):
    rules = _rules(client)
    for r in rules:
        if r["floors"] == "24TH-26TH":
            r["kind"], r["group"] = "typical", "Typical floors"
    d = client.put(URL, json={"rules": rules}, headers=EST).json()
    groups = {g["group"]: g for g in d["rollup"]["groups"]}
    assert "Differing floors" not in groups
    assert d["rollup"]["presence"]["with_spare"] == 462


@pytest.mark.parametrize("bad, msg", [
    (lambda rs: rs.append(dict(rs[1])), "more than one rule"),
    (lambda rs: rs.__setitem__(1, dict(rs[1], floors="99TH")), "not an SCH floor group"),
    (lambda rs: rs.__setitem__(1, dict(rs[1], kind="penthouse")), "kind"),
    (lambda rs: rs.__setitem__(1, dict(rs[1], group="  ")), "group"),
])
def test_invalid_rules_are_refused_and_not_saved(client, bad, msg):
    rules = _rules(client)
    bad(rules)
    r = client.put(URL, json={"rules": rules}, headers=EST)
    assert r.status_code == 422 and msg in r.json()["detail"]
    assert client.get(URL, headers=EST).json()["version"] == 0


def test_a_missing_row_is_reported_not_counted(client):
    rules = [r for r in _rules(client) if r["floors"] != "ROOF"]
    d = client.put(URL, json={"rules": rules}, headers=EST).json()
    assert d["rollup"]["unassigned"] == ["ROOF"] and d["rollup"]["presence"]["with_spare"] == 456


def test_reset_restores_the_defaults(client):
    rules = _rules(client)
    rules[0]["kind"] = "excluded"
    client.put(URL, json={"rules": rules}, headers=EST)
    assert client.post("/api/admin/reset-demo", headers={"X-Demo-User": "demo-admin"}).status_code == 200
    assert client.get(URL, headers=EST).json()["version"] == 0
