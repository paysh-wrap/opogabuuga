"""The Clients page's data (beast) is reachable only through this app: login + CSRF + developer mode."""

from __future__ import annotations

import httpx


def _beast(c, handler) -> list[httpx.Request]:
    seen: list[httpx.Request] = []

    def h(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return handler(req)

    c.app.state.beast_transport = httpx.MockTransport(h)
    return seen


def test_needs_login(client):
    assert client.get("/api/beast/clients").status_code == 401


def test_needs_developer_mode(authed):
    seen = _beast(authed, lambda r: httpx.Response(200, json={}))
    assert authed.get("/api/beast/clients").status_code == 403
    assert authed.post("/api/beast/pause_all").status_code == 403
    assert seen == []


def test_buttons_need_the_csrf_token(dev_unlocked):
    seen = _beast(dev_unlocked, lambda r: httpx.Response(200, json={}))
    r = dev_unlocked.post("/api/beast/pause_all", data={"paused": "1"}, headers={"x-csrf-token": "bad"})
    assert r.status_code == 403 and seen == []


def test_passes_the_request_on(dev_unlocked):
    seen = _beast(
        dev_unlocked,
        lambda r: httpx.Response(
            200, json={"message": ""}, headers=[("set-cookie", "beast_admin=x; Path=/; HttpOnly")]
        ),
    )
    r = dev_unlocked.post("/api/beast/keys/3/pause?q=a", data={"paused": "1"})
    assert r.status_code == 200 and r.json() == {"message": ""}
    assert "Path=/api/beast;" in r.headers["set-cookie"] and r.headers["cache-control"] == "no-store"
    req = seen[0]
    assert str(req.url) == "http://127.0.0.1:8620/keys/3/pause?q=a" and req.content == b"paused=1"
    assert req.headers["accept"] == "application/json" and "pt_session" not in req.headers.get("cookie", "")


def test_locking_developer_mode_closes_it(dev_unlocked):
    _beast(dev_unlocked, lambda r: httpx.Response(200, json={}))
    assert dev_unlocked.get("/api/beast/clients").status_code == 200
    assert dev_unlocked.post("/api/dev/ankhreflect/lock").status_code == 200
    assert dev_unlocked.get("/api/beast/clients").status_code == 403


def test_server_off_slow_or_old(dev_unlocked):
    def boom(e):
        def h(r):
            raise e

        return h

    for handler, code in (
        (boom(httpx.ConnectError("x")), 502),
        (boom(httpx.ReadTimeout("x")), 504),
        (lambda r: httpx.Response(200, text="<html>"), 501),
    ):
        _beast(dev_unlocked, handler)
        assert dev_unlocked.get("/api/beast/clients").status_code == code
