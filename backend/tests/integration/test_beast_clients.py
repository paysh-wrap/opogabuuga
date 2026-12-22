"""The Clients page (beast) is reachable only through this app: login + developer mode + one-use ticket."""

from __future__ import annotations

import httpx


def _ticket(c) -> str:
    r = c.post("/api/dev/clients-ticket")
    assert r.status_code == 200, r.text
    return r.json()["url"]


def test_ticket_needs_developer_mode(authed):
    assert authed.post("/api/dev/clients-ticket").status_code == 403


def test_ticket_needs_login(client):
    assert client.post("/api/dev/clients-ticket").status_code in (401, 403)


def test_enter_refuses_bad_or_used_ticket(dev_unlocked):
    assert dev_unlocked.get("/beast/enter?ticket=nope", follow_redirects=False).status_code == 403
    url = _ticket(dev_unlocked)
    assert dev_unlocked.get(url, follow_redirects=False).status_code == 303
    assert dev_unlocked.get(url, follow_redirects=False).status_code == 403  # one use


def test_proxy_needs_cookie(dev_unlocked):
    assert dev_unlocked.get("/beast/clients").status_code == 403


def test_proxy_forwards_with_prefix(dev_unlocked):
    seen: list[httpx.Request] = []

    def beast(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(303, headers=[("location", "/login"), ("set-cookie", "beast_admin=x; Path=/; HttpOnly")])

    dev_unlocked.app.state.beast_transport = httpx.MockTransport(beast)
    dev_unlocked.get(_ticket(dev_unlocked), follow_redirects=False)
    r = dev_unlocked.get("/beast/clients?q=a", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/beast/login"
    assert "Path=/beast;" in r.headers["set-cookie"]
    req = seen[0]
    assert str(req.url) == "http://127.0.0.1:8620/clients?q=a"
    assert req.headers["x-forwarded-prefix"] == "/beast"
    assert "pt_session" not in req.headers.get("cookie", "")


def test_proxy_needs_login_too(dev_unlocked):
    dev_unlocked.get(_ticket(dev_unlocked), follow_redirects=False)
    dev_unlocked.cookies.delete("pt_session")
    assert dev_unlocked.get("/beast/clients").status_code == 403


def test_beast_down_is_502(dev_unlocked):
    def down(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    dev_unlocked.app.state.beast_transport = httpx.MockTransport(down)
    dev_unlocked.get(_ticket(dev_unlocked), follow_redirects=False)
    assert dev_unlocked.get("/beast/clients").status_code == 502


def test_locking_developer_mode_closes_the_clients_page(dev_unlocked):
    dev_unlocked.app.state.beast_transport = httpx.MockTransport(lambda req: httpx.Response(200, text="ok"))
    spare = _ticket(dev_unlocked)
    dev_unlocked.get(_ticket(dev_unlocked), follow_redirects=False)
    assert dev_unlocked.get("/beast/clients").status_code == 200
    assert dev_unlocked.post("/api/dev/ankhreflect/lock").status_code == 200
    assert dev_unlocked.get("/beast/clients").status_code == 403
    assert dev_unlocked.get(spare, follow_redirects=False).status_code == 403
