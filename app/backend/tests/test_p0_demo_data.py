"""Part 0.1: one canonical seeded quotation, tests isolated from the demo database, and "Reset demo data".

A fresh demo state holds exactly one quotation: SP-01 at 15% margin, total selling value 348,423.53, labelled as a
regression of the demo's arithmetic, submitted and pending approval on the route the rules give it (GM Sales, AP-02).
"""
import pytest
from fastapi.testclient import TestClient

from beta_demo import config, seed
from beta_demo.api import create_app
from conftest import as_user

DEMO_DB = config.REPO_ROOT / "app" / "state" / "beta_demo.sqlite"


@pytest.fixture()
def seeded(tmp_path, repo):
    with TestClient(create_app(repo=repo, state_dir=tmp_path, seed_demo=True)) as c:
        yield c


def _only_quote(c):
    rows = c.get("/api/uc3/quotes").json()
    assert len(rows) == 1, rows
    return c.get(f"/api/uc3/quotes/{rows[0]['id']}").json()


def test_fresh_state_has_one_canonical_quotation(seeded):
    q = _only_quote(seeded)
    assert q["quote_no"] == "Q-BI-0001" and q["version"] == 1
    assert q["status"] == "Pending approval"
    assert q["submitted_total"] == "348423.53"
    assert q["label"] == seed.CANONICAL_LABEL
    assert "regression of the demo's arithmetic" in q["label"]
    assert "quantities partly demo defaults, source unverified" in q["label"]
    assert q["inputs"]["margin_pct"] == "0.15"
    qty = {l["item_code"]: int(l["qty"]) for l in q["inputs"]["lines"]}
    assert qty == {"LC-PD360-8M": 513, "LC-HB360-10M": 159, "LC-BRT-TMP": 2, "LC-PB4G": 55, "LC-FR1G": 55,
                   "LC-LCP-IP65": 52, "LC-CBL-C1219": 58}
    # Every line keeps its source and label, as the costing screen saves them.
    assert {s["item_code"] for s in q["inputs"]["quantity_sources"]} == set(qty)
    assert q["route"]["fired"] == ["AP-02"]
    assert [s["approver"] for s in q["route"]["route"]] == ["GM Sales"]
    assert q["created_by"] == "demo-estimator"
    assert [e["action"] for e in q["events"]] == ["create", "submit"]


def test_seed_is_audited_and_runs_once(tmp_path, repo):
    with TestClient(create_app(repo=repo, state_dir=tmp_path, seed_demo=True)) as c:
        pass
    with TestClient(create_app(repo=repo, state_dir=tmp_path, seed_demo=True)) as c:   # restart: no second seed
        assert len(c.get("/api/uc3/quotes").json()) == 1
        actions = [e["action"] for e in c.get("/api/audit").json()]
        assert actions.count("seed_demo_data") == 1


def test_seed_is_off_unless_asked(client):
    assert client.get("/api/uc3/quotes").json() == []


def test_canonical_quotation_can_be_approved_by_gm_sales(seeded):
    qid = seeded.get("/api/uc3/quotes").json()[0]["id"]
    r = seeded.post(f"/api/uc3/quotes/{qid}/decision", headers=as_user(seeded, "Managing Director"),
                    json={"decision": "approve", "comment": "x"})
    assert r.status_code == 403
    r = seeded.post(f"/api/uc3/quotes/{qid}/decision", headers=as_user(seeded, "GM Sales"),
                    json={"decision": "approve", "comment": "ok"})
    assert r.status_code == 200 and r.json()["status"] == "Approved"


# ---------------------------------------------------------------- reset

def _dirty(c):
    est = as_user(c, "Estimator")
    q = c.post("/api/uc3/quotes/from-scenario/S3", headers=est).json()
    c.post(f"/api/uc3/quotes/{q['id']}/submit", headers=est)
    c.post("/api/uc1a/batches/stand-in", headers=est)


def test_reset_restores_the_canonical_state_and_is_audited(seeded):
    _dirty(seeded)
    assert len(seeded.get("/api/uc3/quotes").json()) == 2
    r = seeded.post("/api/admin/reset-demo", headers=as_user(seeded, "Administrator"))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["quotations"] == 1 and body["removed"]["quotation"] == 2
    q = _only_quote(seeded)
    assert (q["quote_no"], q["status"], q["submitted_total"]) == ("Q-BI-0001", "Pending approval", "348423.53")
    assert seeded.get("/api/uc1a/batches", headers=as_user(seeded, "Estimator")).json() == []
    audit = seeded.get("/api/audit").json()
    reset = next(e for e in audit if e["action"] == "reset_demo_data")
    assert reset["role"] == "Administrator" and reset["detail"]["removed"]["quotation"] == 2
    # The audit trail itself is kept: the events before the reset are still there.
    assert any(e["action"] == "submit_quotation" and e["entity_id"] != q["id"] for e in audit)


@pytest.mark.parametrize("role", ["Estimator", "GM Sales", "Managing Director"])
def test_reset_is_refused_for_other_roles(seeded, role):
    r = seeded.post("/api/admin/reset-demo", headers=as_user(seeded, role))
    assert r.status_code == 403
    assert "Administrator" in r.json()["detail"]


def test_reset_needs_a_user(seeded):
    assert seeded.post("/api/admin/reset-demo").status_code == 401


def test_reset_is_refused_outside_demo_mode(seeded, monkeypatch):
    monkeypatch.setattr(config, "DEMO_MODE", False)
    r = seeded.post("/api/admin/reset-demo", headers=as_user(seeded, "Administrator"))
    assert r.status_code == 403
    assert "demo mode" in r.json()["detail"]


def test_demo_administrator_cannot_approve_or_prepare(seeded):
    users = seeded.get("/api/users").json()
    admin = next(u for u in users if u["role"] == "Administrator")
    assert admin["can_approve"] is False
    r = seeded.post("/api/uc3/quotes/from-scenario/S1", headers={"X-Demo-User": admin["id"]})
    assert r.status_code == 403


# ---------------------------------------------------------------- isolation

def test_tests_use_their_own_state_folder():
    """conftest points BETA_STATE_DIR at a temporary folder, so even create_app() without state_dir cannot
    write to app/state, the database the demo uses."""
    assert config.STATE_DIR.resolve() != (config.REPO_ROOT / "app" / "state").resolve()
    assert config.SEED_DEMO is False


def test_default_app_in_tests_does_not_touch_the_demo_database(repo):
    before = DEMO_DB.stat().st_mtime_ns if DEMO_DB.exists() else None
    with TestClient(create_app(repo=repo)) as c:
        c.post("/api/uc3/quotes/from-scenario/S1", headers=as_user(c, "Estimator"))
    after = DEMO_DB.stat().st_mtime_ns if DEMO_DB.exists() else None
    assert before == after
    assert (config.STATE_DIR / "beta_demo.sqlite").exists()



# ---------------------------------------------------------------- reset while drawings are being processed

class _SlowCounter:
    """Wraps the real counter and holds each drawing for `delay` seconds while it is being read."""
    def __init__(self, real, delay):
        self.real, self.delay = real, delay

    def count_drawing(self, path):
        import time
        with open(path, "rb"):                     # keep the file open, as reading it does (Windows locks it)
            time.sleep(self.delay)
        return self.real.count_drawing(path)

    def __getattr__(self, name):
        return getattr(self.real, name)


def test_reset_waits_for_drawings_being_processed(seeded, monkeypatch):
    svc = seeded.app.state.uc1a
    monkeypatch.setattr(svc, "counter", _SlowCounter(svc.counter, 1.5))
    seeded.post("/api/uc1a/batches/stand-in", headers=as_user(seeded, "Estimator"))
    r = seeded.post("/api/admin/reset-demo", headers=as_user(seeded, "Administrator"))
    assert r.status_code == 200, r.text
    assert seeded.get("/api/uc1a/batches").json() == []
    assert len(seeded.get("/api/uc3/quotes").json()) == 1


def test_reset_refuses_while_processing_takes_too_long(seeded, monkeypatch):
    svc = seeded.app.state.uc1a
    monkeypatch.setattr(svc, "counter", _SlowCounter(svc.counter, 3))
    monkeypatch.setattr(seed, "RESET_WAIT_S", 0.3)
    _dirty(seeded)
    r = seeded.post("/api/admin/reset-demo", headers=as_user(seeded, "Administrator"))
    assert r.status_code == 409
    assert "still being processed" in r.json()["detail"]
    assert len(seeded.get("/api/uc3/quotes").json()) == 2          # nothing was deleted
    svc.wait_idle(30)
