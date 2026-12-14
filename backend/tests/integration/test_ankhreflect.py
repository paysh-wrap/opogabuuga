"""D194 AnkhReflect: pairing over the relay socket, refusals, live wiring and the live checklist."""

from __future__ import annotations

import asyncio
import json
import time

import httpx
import pytest
from starlette.websockets import WebSocketDisconnect

from app.crypto import Vault
from app.main import _start_live
from app.models import ApiCredential

SECRET = "s" * 40
DEV_PW = "test-dev-password-123"  # the real developer password is NOT in the repo; only its hash is


def _unlock(authed) -> None:
    r = authed.post("/api/dev/ankhreflect/unlock", json={"password": DEV_PW})
    assert r.status_code == 200 and r.json()["unlocked"] is True
    authed.headers["x-dev-token"] = r.json()["token"]


@pytest.fixture(autouse=True)
def _test_dev_hash(monkeypatch):
    import app.api.dev as dev

    monkeypatch.setattr(dev, "DEV_PASSWORD_HASH", dev._ph.hash(DEV_PW))
    monkeypatch.setattr(dev, "_limiter", dev.RateLimiter(5, 300))


def _save(st, provider: str, token: str, status: str = "saved") -> None:
    with st.sessionmaker() as s:
        blob = Vault(st.settings.master_key.get_secret_value()).seal({"token": token})
        s.add(ApiCredential(provider=provider, ciphertext=blob, status=status, updated_at=st.clock.now()))
        s.commit()


def _hello(token: str = SECRET) -> str:
    return json.dumps({"type": "hello", "token": token, "version": "0.1", "accounts": ["LTP100K1"]})


def _closed_with(ws) -> int:
    with pytest.raises(WebSocketDisconnect) as e:
        ws.receive_text()
    return e.value.code


def _wait(cond, timeout: float = 2.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


def test_pairing_secret_must_be_long_and_is_saved_never_tested(authed, mock_http):
    mock_http["https://api.github.com/"] = lambda r: httpx.Response(404)
    _unlock(authed)
    r = authed.put("/api/connections/ankhreflect", json={"values": {"token": "short"}})
    assert r.status_code == 422 and "32" in r.text
    r = authed.put("/api/connections/ankhreflect", json={"values": {"token": SECRET}})
    assert r.status_code == 200, r.text
    view = r.json()
    assert SECRET not in json.dumps(view)  # write-only (D3)


def test_relay_refuses_without_secret_bad_token_bad_hello(client):
    with client.websocket_connect("/api/ankh/ws") as ws:
        ws.send_text(_hello())
        assert _closed_with(ws) == 4403  # nothing saved yet
    _save(client.app.state, "ankhreflect", SECRET)
    with client.websocket_connect("/api/ankh/ws") as ws:
        ws.send_text(_hello("x" * 40))
        assert _closed_with(ws) == 4401
    with client.websocket_connect("/api/ankh/ws") as ws:
        ws.send_text(json.dumps({"type": "cmd"}))
        assert _closed_with(ws) == 4400
    with client.websocket_connect("/api/ankh/ws") as ws:
        ws.send_text("garbage")
        assert _closed_with(ws) == 4400
    assert client.app.state.ankh_link.connected is False


def test_relay_pairs_one_addon_carries_commands_and_detaches_on_close(client):
    st = client.app.state
    _save(st, "ankhreflect", SECRET)
    link = st.ankh_link
    with client.websocket_connect("/api/ankh/ws") as ws:
        ws.send_text(_hello())
        assert _wait(lambda: link.connected)
        assert link.version == "0.1" and link.accounts == ["LTP100K1"]
        with client.websocket_connect("/api/ankh/ws") as ws2:  # a second add-on is refused
            ws2.send_text(_hello())
            assert _closed_with(ws2) == 4409
        ws.send_text("not json")  # a bad frame is logged, never kills the link
        ws.send_text(json.dumps({"type": "ping"}))
        assert link.connected
    assert _wait(lambda: not link.connected)
    assert any(n["title"] == "AnkhReflect disconnected" for n in st.controller.notices)


def test_app_pings_addon_and_pong_records_rtt(client):
    st = client.app.state
    _save(st, "ankhreflect", SECRET)
    link = st.ankh_link
    with client.websocket_connect("/api/ankh/ws") as ws:
        ws.send_text(_hello())
        ping = json.loads(ws.receive_text())  # the first ping goes out right after pairing
        assert ping["type"] == "ping" and isinstance(ping["t"], int)
        ws.send_text(json.dumps({"type": "pong", "t": ping["t"]}))
        assert _wait(lambda: link.addon_rtt_ms is not None)
        assert link.pings_sent >= 1


def test_start_live_attaches_ankhreflect_and_refuses_two_bridges(authed):
    st = authed.app.state
    _save(st, "ankhreflect", SECRET)
    seen: dict = {}
    st.controller.adapter.set_live = lambda ad, accts, ok: seen.update(ad=ad, ok=ok)
    st.controller.adapter.start = lambda: None

    async def go():
        tasks = _start_live(authed.app)
        for t in tasks:
            t.cancel()
        return tasks

    assert len(asyncio.run(go())) == 2 and seen["ad"].name == "ankhreflect"
    assert seen["ok"]() is False  # PAPER until the whole checklist passes
    seen.clear()
    _save(st, "crosstrade", "t", status="connected")
    assert asyncio.run(go()) == [] and "ad" not in seen
    assert any(n["title"] == "Two broker bridges saved" for n in st.controller.notices)


def test_live_checklist_counts_ankhreflect_only_while_the_addon_is_connected(authed):
    st = authed.app.state

    def broker_ok() -> bool:
        return {c["check"]: c["ok"] for c in authed.get("/api/live").json()["checklist"]}["broker_connected"]

    assert broker_ok() is False
    assert authed.get("/api/live").json()["ankhreflect"] is None
    _save(st, "ankhreflect", SECRET)
    assert broker_ok() is False  # secret saved, add-on not running
    assert authed.get("/api/live").json()["ankhreflect"]["connected"] is False

    async def noop(_t: str) -> None:
        return None

    assert st.ankh_link.attach(noop, "0.1", [])
    assert broker_ok() is True
    view = authed.get("/api/live").json()["ankhreflect"]
    assert view["connected"] is True and view["version"] == "0.1" and SECRET not in str(view)
    _save(st, "crosstrade", "t", status="connected")
    assert broker_ok() is False  # two bridges = ambiguous = not connected
    st.ankh_link.detach()


def test_d195_developer_password_gates_the_ankhreflect_option(authed, mock_http):
    mock_http["https://api.github.com/"] = lambda r: httpx.Response(404)

    def ids() -> set[str]:
        return {c["id"] for c in authed.get("/api/connections").json()["connections"]}

    assert authed.get("/api/dev/ankhreflect").json() == {"unlocked": False}
    assert "ankhreflect" not in ids()
    r = authed.put("/api/connections/ankhreflect", json={"values": {"token": SECRET}})
    assert r.status_code == 403 and "developer password" in r.text
    assert authed.post("/api/dev/ankhreflect/unlock", json={"password": "wrong-password"}).status_code == 403
    _unlock(authed)
    assert "ankhreflect" in ids()
    assert authed.put("/api/connections/ankhreflect", json={"values": {"token": SECRET}}).status_code == 200
    assert authed.post("/api/dev/ankhreflect/lock").json() == {"unlocked": False}  # one click
    assert "ankhreflect" not in ids()
    # D201: the old tab token is dead after lock; a restart (new app) forgets every token
    assert authed.get("/api/dev/ankhreflect").json() == {"unlocked": False}
    _unlock(authed)
    authed.app.state.dev_tokens.clear()  # what a restart does (tokens live in memory only)
    assert authed.get("/api/dev/ankhreflect").json() == {"unlocked": False}
    del authed.headers["x-dev-token"]  # a closed tab (sessionStorage gone) sends no token
    assert authed.get("/api/dev/ankhreflect").json() == {"unlocked": False}


def test_d195_wrong_passwords_are_rate_limited_and_only_a_hash_is_stored(authed):
    from pathlib import Path

    import app.api.dev as dev

    codes = [authed.post("/api/dev/ankhreflect/unlock", json={"password": f"bad{i}"}).status_code for i in range(6)]
    assert codes[:5] == [403] * 5 and codes[5] == 429
    assert authed.post("/api/dev/ankhreflect/unlock", json={"password": DEV_PW}).status_code == 429  # still blocked
    assert "$argon2id$" in Path(dev.__file__).read_text() and "password" not in dev.DEV_PASSWORD_HASH
    assert authed.post("/api/dev/ankhreflect/unlock", json={}).status_code == 422


def test_d195_needs_login(client):
    assert client.get("/api/dev/ankhreflect").status_code == 401
    assert client.post("/api/dev/ankhreflect/unlock", json={"password": DEV_PW}).status_code in (401, 403)


def test_d197_bridge_test_endpoint_is_gated(authed):
    url, body = "/api/dev/ankhreflect/bridge-test", {"account": "Playback101", "ref_price": "27000"}
    assert authed.post(url, json=body).status_code == 403  # developer options locked
    _unlock(authed)
    assert authed.post(url, json={**body, "account": "LTP100K1"}).status_code == 422  # never a Lucid account
    assert authed.post(url, json=body).status_code == 409  # add-on not connected


def test_d197_card_shows_the_live_addon_state(authed, mock_http):
    mock_http["https://api.github.com/"] = lambda r: httpx.Response(404)
    _unlock(authed)
    _save(authed.app.state, "ankhreflect", SECRET)
    card = next(c for c in authed.get("/api/connections").json()["connections"] if c["id"] == "ankhreflect")
    assert card["status"] == "saved" and "NOT connected" in card["detail"]

    async def send(_: str) -> None:
        return None

    assert authed.app.state.ankh_link.attach(send, "1.2", ["Playback101", "Sim101"])
    card = next(c for c in authed.get("/api/connections").json()["connections"] if c["id"] == "ankhreflect")
    assert card["status"] == "connected" and "Playback101, Sim101" in card["detail"]
