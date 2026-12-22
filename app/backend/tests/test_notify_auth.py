"""Notifications for decisions, the platform admin, and the admin sign-in."""
import pytest
from fastapi.testclient import TestClient

from beta_demo.api import create_app
from beta_demo.auth import check_password, hash_password
from conftest import as_user

ADMIN = {"X-Demo-User": "platform-admin"}


@pytest.fixture()
def seeded(tmp_path, repo):
    with TestClient(create_app(repo=repo, state_dir=tmp_path, seed_demo=True)) as c:
        yield c


def notes(c, headers):
    return c.get("/api/notifications", headers=headers).json()


def test_seed_asks_gm_sales_to_review_the_quotation_and_the_partner_reply(seeded):
    gm = notes(seeded, as_user(seeded, "GM Sales"))
    assert gm["unread"] == 2
    kinds = {(n["kind"], n["link"]) for n in gm["rows"]}
    assert kinds == {("approval_request", "uc3-approval"), ("reply_review", "uc4-triage")}
    assert all(n["from_role"] == "Estimator" for n in gm["rows"])
    assert notes(seeded, as_user(seeded, "Estimator"))["unread"] == 0
    assert notes(seeded, ADMIN)["unread"] == 2           # the platform admin sees every role's notifications


def test_approval_tells_the_submitter_who_reviewed_it(seeded):
    gm = as_user(seeded, "GM Sales")
    q = seeded.get("/api/uc3/quotes").json()[0]
    r = seeded.post(f"/api/uc3/quotes/{q['id']}/decision", json={"decision": "approve"}, headers=gm)
    assert r.status_code == 200, r.text
    est = notes(seeded, as_user(seeded, "Estimator"))
    assert est["unread"] == 1
    n = est["rows"][0]
    assert n["kind"] == "approved" and n["from_role"] == "GM Sales" and "approved by GM Sales" in n["title"]
    after = seeded.post(f"/api/notifications/{n['id']}/read", headers=as_user(seeded, "Estimator")).json()
    assert after["unread"] == 0


def test_rejection_carries_the_reason(seeded):
    q = seeded.get("/api/uc3/quotes").json()[0]
    r = seeded.post(f"/api/uc3/quotes/{q['id']}/decision", json={"decision": "reject", "comment": "Check the high-bay count"},
                    headers=as_user(seeded, "GM Sales"))
    assert r.status_code == 200
    n = notes(seeded, as_user(seeded, "Estimator"))["rows"][0]
    assert n["kind"] == "rejected" and "Check the high-bay count" in n["body"]


def test_partner_reply_approve_and_decline_tell_the_desk(seeded):
    gm = as_user(seeded, "GM Sales")
    assert seeded.post("/api/uc4/requests/PRQ00282/reply/decline", json={"comment": ""}, headers=gm).status_code == 422
    t = seeded.post("/api/uc4/requests/PRQ00282/reply/decline", json={"comment": "Ask for the drawings too"}, headers=gm).json()
    assert t["replies"][-1]["status"] == "Declined"
    seeded.post("/api/uc4/requests/PRQ00282/reply/approve", headers=gm)
    rows = notes(seeded, as_user(seeded, "Estimator"))["rows"]
    assert [n["kind"] for n in rows] == ["approved", "rejected"]
    assert all(n["ref"] == "PRQ00282" for n in rows)


def test_platform_admin_acts_for_every_role_but_not_on_its_own_submission(seeded):
    users = seeded.get("/api/users").json()
    assert any(u["id"] == "platform-admin" and u["role"] == "Platform admin" for u in users)
    q = seeded.get("/api/uc3/quotes").json()[0]
    r = seeded.post(f"/api/uc3/quotes/{q['id']}/decision", json={"decision": "approve"}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["status"] == "Approved"
    assert seeded.post("/api/admin/reset-demo", headers=ADMIN).status_code == 200
    q2 = seeded.get("/api/uc3/quotes").json()[0]
    assert q2["status"] == "Pending approval"
    assert notes(seeded, ADMIN)["unread"] == 2             # reset clears and asks again


def test_password_hash_round_trip():
    h = hash_password("correct horse", iterations=1000)
    assert h.startswith("pbkdf2_sha256$1000$") and "correct horse" not in h
    assert check_password("correct horse", h) and not check_password("wrong", h)
    assert not check_password("x", "garbage")


def test_login(client, monkeypatch):
    assert client.post("/api/login", json={"username": "admin", "password": "x"}).status_code == 503
    monkeypatch.setenv("BETA_ADMIN_PASSWORD_HASH", hash_password("s3cret!", iterations=1000))
    assert client.post("/api/login", json={"username": "admin", "password": "nope"}).status_code == 401
    assert client.post("/api/login", json={"username": "estimator", "password": "s3cret!"}).status_code == 401
    r = client.post("/api/login", json={"username": " Admin ", "password": "s3cret!"})
    assert r.status_code == 200 and r.json()["role"] == "Platform admin"
