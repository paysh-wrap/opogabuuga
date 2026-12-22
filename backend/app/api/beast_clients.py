"""Client mode (paysh-wrap/beast): data for this app's own Clients page (/clients), developer mode only.

beast serves its Clients page on 127.0.0.1:8620 only. This app is the only way in: every request here needs a valid
login (+ CSRF for buttons) AND this tab's developer token, so locking developer mode closes it at once. Requests are
passed on as JSON; beast still asks for its own password. No beast on this PC = 502, and the page shows sample data.
"""

from __future__ import annotations

import os

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from app.api.deps import Principal, current_user
from app.api.dev import ankh_unlocked

router = APIRouter()
PREFIX = "/api/beast"


def beast_url() -> str:
    return os.environ.get("BEAST_CLIENTS_URL", "http://127.0.0.1:8620").rstrip("/")


@router.api_route(PREFIX + "/{path:path}", methods=["GET", "POST"])
async def proxy(path: str, request: Request, _: Principal = Depends(current_user)) -> Response:
    if not ankh_unlocked():
        raise HTTPException(403, "unlock the developer options first")
    headers = {"accept": "application/json"}
    if request.headers.get("content-type"):
        headers["content-type"] = request.headers["content-type"]
    beast_cookie = request.cookies.get("beast_admin")
    if beast_cookie:
        headers["cookie"] = f"beast_admin={beast_cookie}"  # only beast's own login cookie goes to beast
    try:
        async with httpx.AsyncClient(timeout=60, transport=getattr(request.app.state, "beast_transport", None)) as c:
            r = await c.request(
                request.method,
                f"{beast_url()}/{path}",
                params=request.query_params,
                content=await request.body(),
                headers=headers,
            )
    except (httpx.ConnectError, httpx.ConnectTimeout) as e:
        raise HTTPException(502, "the client server is not running on this PC") from e
    except httpx.HTTPError as e:  # it may have worked: never say it did not
        raise HTTPException(504, "the client server did not answer in time — refresh and check before retrying") from e
    if not r.headers.get("content-type", "").startswith("application/json"):
        raise HTTPException(501, "the client server is an older version — update it")
    out = Response(r.content, status_code=r.status_code, media_type="application/json")
    out.headers["cache-control"] = "no-store"
    for ck in r.headers.get_list("set-cookie"):
        out.headers.append("set-cookie", ck.replace("Path=/;", f"Path={PREFIX};").replace("path=/;", f"path={PREFIX};"))
    return out
