"""Client mode (paysh-wrap/beast): the Clients page lives inside this app, developer mode only.

beast serves its Clients page on 127.0.0.1:8620 only. This app is the only way in:

1. In developer mode the Clients link asks POST /api/dev/clients-ticket (login + CSRF + developer token).
2. The ticket (one use, 60 s) opens /beast/enter in a new tab, which sets a cookie for /beast only.
3. Every /beast/... request needs a valid login AND that cookie; it is passed to beast unchanged.

Locking developer mode (or restarting this app) ends it: the cookie works only while that developer token does.
Cookies live in memory: restarting this app locks the Clients page again, like developer mode itself.
The Clients page still asks for its own password.
"""

from __future__ import annotations

import os
import secrets
import time
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response

from app.api.deps import Principal, current_user, get_db
from app.api.dev import DEV_HEADER, ankh_unlocked, dev_tokens
from app.auth import SESSION_COOKIE, resolve_session

router = APIRouter()
PREFIX = "/beast"
COOKIE = "pt_beast"
TICKET_S = 60.0


def beast_url() -> str:
    return os.environ.get("BEAST_CLIENTS_URL", "http://127.0.0.1:8620").rstrip("/")


def _state(request: Request) -> tuple[dict[str, tuple[float, str]], dict[str, str]]:
    """(tickets: ticket -> expiry + developer token, cookies: cookie -> developer token)"""
    st = request.app.state
    if not hasattr(st, "beast_tickets"):
        st.beast_tickets, st.beast_tokens = {}, {}
    return st.beast_tickets, st.beast_tokens


def _logged_in(request: Request) -> bool:
    with request.app.state.sessionmaker() as s:
        return resolve_session(s, request.cookies.get(SESSION_COOKIE), request.app.state.clock) is not None


@router.post("/api/dev/clients-ticket")
def clients_ticket(request: Request, _: Principal = Depends(current_user), db: Any = Depends(get_db)) -> dict[str, str]:
    if not ankh_unlocked(db):
        raise HTTPException(403, "unlock the developer options first")
    tickets, _tokens = _state(request)
    now = time.monotonic()
    for t in [t for t, (exp, _dev) in tickets.items() if exp < now]:
        tickets.pop(t)
    t = secrets.token_urlsafe(32)
    tickets[t] = (now + TICKET_S, request.headers.get(DEV_HEADER, ""))
    return {"url": f"{PREFIX}/enter?ticket={t}"}


@router.get(f"{PREFIX}/enter")
def enter(request: Request, ticket: str = "") -> Response:
    tickets, tokens = _state(request)
    exp, dev = tickets.pop(ticket, (0.0, ""))
    if exp < time.monotonic() or dev not in dev_tokens(request.app) or not _logged_in(request):
        return PlainTextResponse("Open the Clients page from the Clients link in developer mode.", status_code=403)
    tok = secrets.token_urlsafe(32)
    tokens[tok] = dev
    r = RedirectResponse(f"{PREFIX}/clients", status_code=303)
    r.set_cookie(COOKIE, tok, httponly=True, samesite="strict", path=PREFIX)
    return r


HOP = {"cookie", "host", "content-length", "connection", "x-forwarded-prefix", "accept-encoding"}


@router.api_route(PREFIX + "/{path:path}", methods=["GET", "POST"])
async def proxy(path: str, request: Request) -> Response:
    _tickets, tokens = _state(request)
    if tokens.get(request.cookies.get(COOKIE, "")) not in dev_tokens(request.app) or not _logged_in(request):
        return PlainTextResponse("Open the Clients page from the Clients link in developer mode.", status_code=403)
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}
    headers["x-forwarded-prefix"] = PREFIX
    beast_cookie = request.cookies.get("beast_admin")
    if beast_cookie:
        headers["cookie"] = f"beast_admin={beast_cookie}"  # only beast's own login cookie goes to beast
    try:
        async with httpx.AsyncClient(timeout=30, transport=getattr(request.app.state, "beast_transport", None)) as c:
            r = await c.request(
                request.method,
                f"{beast_url()}/{path}",
                params=request.query_params,
                content=await request.body(),
                headers=headers,
            )
    except httpx.HTTPError:
        return PlainTextResponse("The Clients page is not answering (beast-relay service).", status_code=502)
    out = Response(r.content, status_code=r.status_code, media_type=r.headers.get("content-type"))
    loc = r.headers.get("location")
    if loc:
        out.headers["location"] = PREFIX + loc if loc.startswith("/") else loc
    for ck in r.headers.get_list("set-cookie"):
        out.headers.append("set-cookie", ck.replace("Path=/;", f"Path={PREFIX};").replace("path=/;", f"path={PREFIX};"))
    return out
