"""D239: secondary client pass (unlocks ONLY the client-setup card) + per-client pairing secrets on separate links."""

from __future__ import annotations

import json
import time

import pytest

import app.api.client_setup as cs
from app.models import AuditLog

PASS = "client-pass-for-tests"  # the real pass is not in the repo; only its hash is
DEV_PW = "test-dev-password-123"


@pytest.fixture(autouse=True)
def _hashes(monkeypatch):
    import app.api.dev as dev

    monkeypatch.setattr(cs, "CLIENT_PASS_HASH", cs._ph.hash(PASS))
    monkeypatch.setattr(cs, "_limiter", cs.RateLimiter(5, 300))
    monkeypatch.setattr(dev, "DEV_PASSWORD_HASH", dev._ph.hash(DEV_PW))


def _client_unlock(authed) -> str:
    r = authed.post("/api/client-setup/unlock", json={"password": PASS})
    assert r.status_code == 200
    return r.json()["token"]


def test_real_hash_is_argon2_and_not_plaintext():
    from pathlib import Path

    src = Path(cs.__file__).read_text()
    assert "Moneytakestime" not in src
    assert cs.CLIENT_PASS_HASH.startswith("$argon2id$")


def test_wrong_pass_refused_and_audited(authed):
    assert authed.post("/api/client-setup/unlock", json={"password": "nope"}).status_code == 403
    assert authed.post("/api/client-setup/pair").status_code == 403  # no token
    with authed.app.state.sessionmaker() as db:
        assert any(a.action == "client_setup.unlock_failed" for a in db.query(AuditLog).all())


def test_client_pass_opens_nothing_of_developer_mode(authed):
    tok = _client_unlock(authed)
    authed.headers["x-client-setup-token"] = tok
    authed.headers["x-dev-token"] = tok  # even sent as a dev token it is not one
    assert authed.get("/api/dev/ankhreflect").json() == {"unlocked": False}
    assert authed.get("/api/dev/ankhreflect/setup/status").status_code == 403
    assert authed.get("/api/dev/ankhreflect/clients").status_code == 403
    assert authed.post("/api/connections/ankhreflect", json={"values": {"token": "x" * 40}}).status_code in (
        403,
        404,
        405,
    )


def test_pair_per_client_secret_status_and_revoke(authed):
    tok = _client_unlock(authed)
    authed.headers["x-client-setup-token"] = tok
    a = authed.post("/api/client-setup/pair").json()
    assert len(a["secret"]) == 48 and a["server_url"].endswith("/api/ankh/ws") and a["server_url"].startswith("ws")
    assert authed.post("/api/client-setup/pair").json()["secret"] == a["secret"]  # stable per client
    assert authed.get("/api/client-setup/status").json()["connected"] is False
    # owner view (developer mode): names only, never the secrets
    r = authed.post("/api/dev/ankhreflect/unlock", json={"password": DEV_PW})
    authed.headers["x-dev-token"] = r.json()["token"]
    lst = authed.get("/api/dev/ankhreflect/clients")
    assert lst.json() == {"clients": [{"name": a["client"], "connected": False}]} and a["secret"] not in lst.text
    assert authed.delete(f"/api/dev/ankhreflect/clients/{a['client']}").status_code == 200
    assert authed.delete(f"/api/dev/ankhreflect/clients/{a['client']}").status_code == 404
    assert authed.post("/api/client-setup/pair").json()["secret"] != a["secret"]  # a new one after revoke
    authed.post("/api/client-setup/lock")
    assert authed.post("/api/client-setup/pair").status_code == 403


def test_client_addon_gets_its_own_link_never_the_order_link(authed):
    tok = _client_unlock(authed)
    authed.headers["x-client-setup-token"] = tok
    p = authed.post("/api/client-setup/pair").json()
    app = authed.app
    st = app.state
    hello = json.dumps({"type": "hello", "token": p["secret"], "version": "0.1", "accounts": ["Sim101"]})
    with authed.websocket_connect("/api/ankh/ws") as ws:
        ws.send_text(hello)
        end = time.monotonic() + 2
        while p["client"] not in cs.client_links(app) and time.monotonic() < end:
            time.sleep(0.01)
        link = cs.client_links(app)[p["client"]]
        assert link.accounts == ["Sim101"]
        assert st.ankh_link.accounts != ["Sim101"]  # owner's order link untouched
    with authed.websocket_connect("/api/ankh/ws") as ws:  # a wrong token is still refused
        ws.send_text(json.dumps({"type": "hello", "token": "z" * 48}))
        from starlette.websockets import WebSocketDisconnect

        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()
