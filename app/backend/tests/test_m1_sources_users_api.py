"""M1: source registry with certification classes, demo users from the approval matrix, API shell."""
from beta_demo.sources import source_registry, CERT
from beta_demo.users import roles_from_matrix
from conftest import as_user


def _src(repo, sid):
    return next(s for s in source_registry(repo) if s["id"] == sid)


def test_every_registered_source_resolves(repo):
    for s in source_registry(repo):
        assert s["rows"] is None or s["rows"] > 0, s["id"]
        assert sum(b["rows"] for b in s["breakdown"]) == (s["rows"] or 0), s["id"]
        for b in s["breakdown"]:
            assert b["class"] in CERT, (s["id"], b["class"])


def test_performance_breakdown_certified_derived_standin(repo):
    b = {x["class"]: x["rows"] for x in _src(repo, "performance")["breakdown"]}
    assert b == {"beta_certified": 365, "intertec_derived": 176, "stand_in": 38}


def test_floor_schedule_breakdown(repo):
    b = {x["class"]: x["rows"] for x in _src(repo, "floor_schedule")["breakdown"]}
    assert b == {"beta_data": 16, "illustrative": 4}


def test_item_master_breakdown(repo):
    b = {x["class"]: x["rows"] for x in _src(repo, "item_master")["breakdown"]}
    assert b == {"beta_data": 7, "synthetic": 123}


def test_demo_defaults_breakdown(repo):
    b = {x["class"]: x["rows"] for x in _src(repo, "demo_quantity_defaults")["breakdown"]}
    assert b == {"demo_default": 5}


def test_roles_from_matrix(repo):
    assert roles_from_matrix(repo.table("approval_matrix")) == [
        "Sales manager", "GM Sales", "Managing Director", "Finance manager", "Export sales manager"]


def test_health(client):
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["sources_ok"] is True


def test_one_demo_user_per_role_plus_estimator(client):
    users = client.get("/api/users").json()
    roles = [u["role"] for u in users]
    assert sorted(roles) == sorted(["Estimator", "Sales manager", "GM Sales", "Managing Director",
                                    "Finance manager", "Export sales manager", "Administrator", "Platform admin"])
    assert len(set(u["id"] for u in users)) == len(users)
    est = next(u for u in users if u["role"] == "Estimator")
    assert est["can_approve"] is False
    assert all(u["can_approve"] for u in users if u["role"] not in ("Estimator", "Administrator"))
    # The demo administrator (reset demo data only) is not a Beta role and cannot approve.
    assert next(u for u in users if u["role"] == "Administrator")["can_approve"] is False


def test_switch_user_is_audited(client):
    users = client.get("/api/users").json()
    gm = next(u for u in users if u["role"] == "GM Sales")
    r = client.post("/api/session", json={"user_id": gm["id"]})
    assert r.status_code == 200 and r.json()["role"] == "GM Sales"
    audit = client.get("/api/audit").json()
    assert audit[0]["action"] == "switch_user" and audit[0]["user_id"] == gm["id"]


def test_unknown_user_rejected(client):
    assert client.post("/api/session", json={"user_id": "Bob the approver"}).status_code == 404
    assert client.get("/api/me", headers={"X-Demo-User": "nobody"}).status_code == 401
    assert client.get("/api/me").status_code == 401


def test_me(client):
    r = client.get("/api/me", headers=as_user(client, "Managing Director"))
    assert r.status_code == 200 and r.json()["role"] == "Managing Director"


def test_sources_and_rules_endpoints(client):
    src = client.get("/api/sources").json()
    assert {"performance", "approval_matrix", "floor_schedule", "item_master"} <= {s["id"] for s in src}
    rules = client.get("/api/rules").json()
    ids = {r["id"] for r in rules}
    assert {f"AP-0{i}" for i in range(1, 9)} <= ids
    assert {f"SEL-{i}" for i in range(1, 7)} <= ids
    assert {"INT-01", "INT-03"} <= ids
    # every rule names its source and a certification class
    assert all(r["source"] and r["class"] for r in rules)


def test_steps_follow_the_flow(client):
    steps = client.get("/api/steps").json()
    assert [s["id"] for s in steps] == ["uc1a", "uc1b-single", "uc1b-schedule", "uc2", "uc3-costing", "uc3-approval"]


def test_projects_sp01_first(client):
    projects = client.get("/api/projects").json()
    assert projects[0]["project_id"] == "SP-01"
