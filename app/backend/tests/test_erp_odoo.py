"""Step 7: an approved quotation is posted to Odoo (FR-3-08), with a stand-in for Odoo's XML-RPC API."""
import pytest

from beta_demo import erp_odoo
from conftest import as_user

ENV = dict(ODOO_URL="http://odoo.test:8069", ODOO_DB="beta", ODOO_USER="integration@beta.test", ODOO_API_KEY="k-test")


class FakeOdoo:
    """Holds records per model and answers the execute_kw calls the client makes."""

    def __init__(self, fail_create=False, refuse_login=False):
        self.data: dict[str, list[dict]] = {}
        self.fail_create, self.refuse_login = fail_create, refuse_login
        self.calls: list[tuple] = []

    def transport(self, kind):
        fake = self

        class Common:
            def authenticate(self, db, user, key, ctx):
                return False if fake.refuse_login else 7

        class Obj:
            def execute_kw(self, db, uid, key, model, method, args, kw):
                fake.calls.append((model, method))
                rows = fake.data.setdefault(model, [])
                if method in ("search", "search_read"):
                    (field, _, value), = args[0]
                    hits = [r for r in rows if r.get(field) == value][: kw.get("limit") or None]
                    return [r["id"] for r in hits] if method == "search" else [dict(id=r["id"], name=r.get("name")) for r in hits]
                if method == "create":
                    if fake.fail_create and model == "sale.order":
                        raise OSError("connection reset")
                    rec = dict(args[0], id=len(rows) + 1)
                    if model == "sale.order":
                        rec["name"] = f"S{rec['id']:05d}"
                    rows.append(rec)
                    return rec["id"]
                if method == "read":
                    return [dict(name=r["name"]) for r in rows if r["id"] in args[0]]
                raise AssertionError(method)
        return Common() if kind == "common" else Obj()


@pytest.fixture()
def odoo(client, monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    fake = FakeOdoo()
    client.app.state.erp.client_factory = lambda s: erp_odoo.OdooClient(s, transport=fake.transport)
    return fake


def _approved(client):
    from test_m6_approval import _new_sp01
    q = _new_sp01(client)
    client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=as_user(client, "Estimator"))
    r = client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=as_user(client, "GM Sales"), json={"decision": "approve"})
    assert r.status_code == 200 and r.json()["status"] == "Approved", r.text
    return q


def test_approval_posts_the_customer_view_to_odoo(client, odoo):
    q = _approved(client)
    s = client.get(f"/api/uc3/quotes/{q['id']}/erp-status").json()
    assert s["status"] == "Posted" and s["erp_ref"] == "S00001", s
    order = odoo.data["sale.order"][0]
    assert order["client_order_ref"] == f"{q['quote_no']} v1"
    lines = [l for _, _, l in order["order_line"]]
    assert sum(l["product_uom_qty"] * l["price_unit"] for l in lines) == pytest.approx(348423.53, abs=0.05)
    assert any(l["name"].lower().startswith("t&c") or "allowance" in l["name"].lower() for l in lines)
    sent = repr(odoo.data)
    assert "cost" not in sent.lower() and "margin" not in sent.lower()
    assert "erp_post" in [a["action"] for a in client.get("/api/audit").json()]


def test_retry_does_not_post_twice(client, odoo):
    q = _approved(client)
    gm = as_user(client, "GM Sales")
    r = client.post(f"/api/uc3/quotes/{q['id']}/erp-retry", headers=gm).json()
    assert r["status"] == "Posted" and len(odoo.data["sale.order"]) == 1
    # A lost answer: the local record says Failed, but Odoo already has the order. The retry finds it.
    client.app.state.erp.db.execute("UPDATE erp_posting SET status = 'Failed'")
    r = client.post(f"/api/uc3/quotes/{q['id']}/erp-retry", headers=gm).json()
    assert r["status"] == "Posted" and "not posted twice" in r["message"] and len(odoo.data["sale.order"]) == 1


def test_failure_keeps_the_approval_and_can_be_retried(client, odoo):
    odoo.fail_create = True
    q = _approved(client)
    assert client.get(f"/api/uc3/quotes/{q['id']}").json()["status"] == "Approved"
    s = client.get(f"/api/uc3/quotes/{q['id']}/erp-status").json()
    assert s["status"] == "Failed" and "OSError" in s["message"]
    odoo.fail_create = False
    r = client.post(f"/api/uc3/quotes/{q['id']}/erp-retry", headers=as_user(client, "GM Sales")).json()
    assert r["status"] == "Posted"


def test_without_odoo_settings_it_waits_and_says_why(client, monkeypatch):
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    q = _approved(client)
    s = client.get(f"/api/uc3/quotes/{q['id']}/erp-status").json()
    assert s["status"] == "Not posted" and ".env" in s["message"]
    c = client.get("/api/admin/integrations/erp", headers=as_user(client, "Administrator")).json()
    assert c["connected"] is False and c["system"] == "Odoo"


def test_only_approved_quotations_and_only_allowed_roles(client, odoo):
    from test_m6_approval import _new_sp01
    q = _new_sp01(client)
    assert client.get(f"/api/uc3/quotes/{q['id']}/erp-status").json()["status"] == "Not posted"
    assert client.post(f"/api/uc3/quotes/{q['id']}/erp-retry", headers=as_user(client, "GM Sales")).status_code == 409
    q2 = _approved(client)
    assert client.post(f"/api/uc3/quotes/{q2['id']}/erp-retry", headers=as_user(client, "Estimator")).status_code == 403


def test_connection_status_never_shows_the_key(client, odoo):
    c = client.get("/api/admin/integrations/erp", headers=as_user(client, "Administrator")).json()
    assert c["connected"] is True and c["host"] == "odoo.test:8069"
    assert ENV["ODOO_API_KEY"] not in repr(c)
    odoo.refuse_login = True
    c = client.get("/api/admin/integrations/erp", headers=as_user(client, "Administrator")).json()
    assert c["connected"] is False and ENV["ODOO_API_KEY"] not in repr(c)
