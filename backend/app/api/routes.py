"""REST routes for Phase 1 (+ D3 connections). Trading routes arrive in later phases."""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import audit
from app.api.deps import Principal, current_user, get_db
from app.api.dev import ankh_unlocked
from app.auth import CSRF_COOKIE, SESSION_COOKIE, authenticate, close_session, open_session
from app.bias.ta_updater import app_status
from app.buildinfo import build_info
from app.connections import service as conn
from app.connections.registry import LLM_PROVIDERS, get_provider
from app.crypto import MasterKeyMissing, Vault

router = APIRouter(prefix="/api")
# D198/D199: developer mode only — broker bridges, owner research/data feeds, server tunnel setup
DEV_ONLY = frozenset({
    "ankhreflect", "crosstrade", "tradovate",  # D209: direct Tradovate API card hidden (AnkhReflect is the route)
    "databento", "alpha_vantage", "fred", "openbb", "fincept", "tradingagents", "vibetrading", "tradingr1",
    "ngrok", "tunnel",
})  # fmt: skip


# D249 (user 2026-12-15, "13/16 … what's not connected?"): one route is enough. When one card of a pair is working,
# its alternatives are not counted as missing.
_ALTERNATIVES: dict[str, tuple[str, ...]] = {
    "ankhreflect": ("crosstrade", "tradovate"),
    "crosstrade": ("ankhreflect", "tradovate"),
    "ngrok": ("tunnel",),
    "tunnel": ("ngrok",),
}


def _counted(views: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cards the header badge counts: required ones, plus optional ones that were set up (an optional card never set up
    is a choice, not a missing connection), minus alternatives of a card that already works."""
    ok = {v["id"] for v in views if v["status"] in ("connected", "saved")}
    covered = {alt for cid in ok for alt in _ALTERNATIVES.get(cid, ())}
    return [
        v
        for v in views
        if v["status"] != "link"
        and (v["required"] or v["status"] != "not_set")
        and (v["id"] in ok or v["id"] not in covered)
    ]


@router.get("/health")
def health(request: Request) -> dict[str, Any]:
    st = request.app.state
    return {
        "app": "paytience",
        "status": "ok",
        "time": st.clock.now().isoformat(),
        "mode": "LIVE" if st.live_flag["ok"] else "PAPER",  # D186: from the live gate loop
        "ws_clients": st.hub.count,
        **build_info(request),  # D97: build commit, start time, executable (pid/path only for local requests)
    }


# ---------- auth ----------
class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    dev_password: str = Field(
        "", max_length=256
    )  # A5: developer password gate at login (see Settings.require_dev_login)


@router.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    st = request.app.state
    client = request.client.host if request.client else "?"
    if st.login_limiter.blocked(client):
        raise HTTPException(429, "too many failed attempts, wait a minute")
    if (
        st.settings.require_dev_login
    ):  # A5: no developer password, no entry — checked first so usernames can't be probed
        from app.api.dev import check_password

        if not check_password(body.dev_password):
            st.login_limiter.fail(client)
            audit.record(db, st.clock, body.username[:64], "auth.login_dev_failed", "", {"ip": client})
            db.commit()
            raise HTTPException(403, "developer password required")
    user = authenticate(db, body.username, body.password)
    if user is None:
        st.login_limiter.fail(client)
        audit.record(db, st.clock, body.username[:64], "auth.login_failed", "", {"ip": client})
        db.commit()
        raise HTTPException(401, "invalid username or password")
    token, csrf = open_session(db, user, st.clock, st.settings.session_hours)
    audit.record(db, st.clock, user.username, "auth.login", "", {"ip": client})
    max_age = st.settings.session_hours * 3600
    secure = st.settings.cookie_secure
    response.set_cookie(SESSION_COOKIE, token, max_age=max_age, httponly=True, samesite="strict", secure=secure)
    response.set_cookie(CSRF_COOKIE, csrf, max_age=max_age, httponly=False, samesite="strict", secure=secure)
    return {"username": user.username, "csrf": csrf}


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    p: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    close_session(db, request.cookies.get(SESSION_COOKIE, ""))
    audit.record(db, request.app.state.clock, p.user.username, "auth.logout")
    response.delete_cookie(SESSION_COOKIE)
    response.delete_cookie(CSRF_COOKIE)
    return {"ok": True}


@router.get("/auth/me")
def me(p: Principal = Depends(current_user)) -> dict[str, Any]:
    return {"username": p.user.username, "csrf": p.session.csrf_token}


# ---------- rules ----------
@router.get("/rules")
def rules(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    h = request.app.state.rules
    return {
        "rules": h.rules.model_dump(mode="json"),
        "verify_paths": h.verify_paths,
        "verified_paths": h.verified_paths,
        "firm_version": h.firm_version,
        "standard_version": h.standard_version,
        "error": h.error,
    }


# ---------- connections (D3) ----------
def _vault(request: Request) -> Vault:
    try:
        return Vault(request.app.state.settings.master_key.get_secret_value())
    except MasterKeyMissing as e:
        raise HTTPException(503, str(e)) from e


def _poke_tunnel(pid: str) -> None:
    if pid == "ngrok":
        from app import tunnel

        if tunnel.ACTIVE is not None:
            tunnel.ACTIVE.poke()


async def _extras(request: Request) -> dict[str, dict[str, Any]]:
    st = request.app.state
    ta = st.ta
    ver = await ta.version() if ta.installed() else None
    branch = st.rules.rules.bias.track_branch
    latest = await conn.latest_ta_commit(st.http, branch)
    update = app_status(ta.python_bin)
    from app import tunnel

    return {
        "ngrok": {"tunnel": tunnel_view(tunnel.ACTIVE, st.settings.public_url)},
        "tradingagents": {
            "installed_version": ver.data.get("version") if ver and ver.ok else None,
            "install_error": None if (ver and ver.ok) else (ver.data.get("error") if ver else "not installed"),
            "pinned_version": ta.pinned_version,
            "pinned_commit": st.rules.rules.bias.pinned_commit,
            "track_branch": branch,
            "latest_commit": latest,  # tip of the tracked branch; v1.x is a different product (no Python API)
            "installed_commit": update["installed_commit"],
            "update": update,  # D234: launch auto-install status (installed / latest seen / last attempt / last error)
            "llm_key_urls": {k: v["keys_url"] for k, v in LLM_PROVIDERS.items()},
        },
    }


def tunnel_view(tm: Any, server_url: str) -> dict[str, Any]:
    """The public HTTPS address TradingView posts to: a running tunnel (ngrok / Cloudflare) wins; else a web server's
    own domain (PAYTIENCE_PUBLIC_URL, docker-compose.prod.yml) as mode "server"; else none."""
    if tm is not None:
        return dict(tm.state.as_dict())
    url = server_url.strip().rstrip("/")
    if url.startswith("https://"):
        return {"mode": "server", "public_url": url, "permanent": True, "error": ""}
    return {"mode": "none", "public_url": "", "permanent": False, "error": ""}


@router.get("/monitor/latency")
def latency_view(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    """D235: rolling latency windows (last 300 samples per metric, ms). In-memory, resets on restart."""
    from app.monitor import latency

    return {"warn_ms": request.app.state.rules.rules.monitor.latency_warn_ms, "metrics": latency.BOARD.snapshot()}


@router.get("/connections")
async def list_connections(
    request: Request,
    _: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    st = request.app.state
    views = [_ankh_live(v, st) for v in conn.list_views(db, st.clock, await _extras(request))]
    # D203: the broker-route status stays visible on the checklist even while the bridge cards are hidden (no secrets)
    bridges = {
        v["id"]: {"status": v["status"], "detail": v.get("detail", "")}
        for v in views
        if v["id"] in ("ankhreflect", "crosstrade")
    }
    if not ankh_unlocked(db):  # D195/D198: broker bridge options hidden until the developer password is entered
        views = [v for v in views if v["id"] not in DEV_ONLY]
    required = [v for v in views if v["required"]]
    counted = _counted(views)
    return {
        "connections": views,
        "bridges": bridges,
        "indicators": conn.indicator_views(db, st.clock) if ankh_unlocked(db) else [],  # D199: Pine sources = dev only
        "summary": {
            "connected": sum(v["status"] in ("connected", "saved") for v in counted),
            "total": len(counted),
            "missing": [v["name"] for v in counted if v["status"] not in ("connected", "saved")],
            "required_ready": all(v["status"] == "connected" for v in required),
        },
        "webhook_path": "/api/webhook/tradingview",
        "master_key_set": bool(st.settings.master_key.get_secret_value()),
    }


def _ankh_live(v: dict[str, Any], st: Any) -> dict[str, Any]:
    """D197: the AnkhReflect card shows the add-on's LIVE connection, not just "Saved" (no secrets)."""
    if v["id"] != "ankhreflect" or v["status"] not in ("saved", "connected"):
        return v
    link = getattr(st, "ankh_link", None)
    if link is not None and link.connected:
        accts = ", ".join(link.accounts) or "none reported"
        return {**v, "status": "connected", "detail": f"Add-on connected (v{link.version}) · accounts: {accts}"}
    detail = "Saved · add-on NOT connected: start NinjaTrader, tick Enabled, Save and apply"
    return {**v, "status": "saved", "detail": detail}


class SaveIn(BaseModel):
    values: dict[str, str]


async def _view_after(request: Request, db: Session, pid: str) -> dict[str, Any]:
    st = request.app.state
    views = conn.list_views(db, st.clock, await _extras(request))
    view = next(v for v in views if v["id"] == pid)
    await st.hub.broadcast("connection.updated", {"id": pid, "status": view["status"], "detail": view["detail"]})
    return view


@router.put("/connections/{pid}")
async def save_connection(
    pid: str,
    body: SaveIn,
    request: Request,
    p: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    st = request.app.state
    try:
        get_provider(pid)
    except KeyError as e:
        raise HTTPException(404, "unknown connection") from e
    if pid in DEV_ONLY and not ankh_unlocked(db):
        raise HTTPException(403, "this connection is locked — enter the developer password first")
    try:
        await conn.save_and_test(db, _vault(request), st.clock, st.http, st.ta, pid, body.values, p.user.username)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    db.commit()
    _poke_tunnel(pid)
    return await _view_after(request, db, pid)


@router.post("/connections/{pid}/test")
async def test_connection(
    pid: str,
    request: Request,
    p: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    st = request.app.state
    try:
        await conn.retest(db, _vault(request), st.clock, st.http, st.ta, pid, p.user.username)
    except KeyError as e:
        raise HTTPException(404, "unknown connection") from e
    except LookupError as e:
        raise HTTPException(409, str(e)) from e
    db.commit()
    return await _view_after(request, db, pid)


@router.delete("/connections/{pid}")
async def delete_connection(
    pid: str,
    request: Request,
    p: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        conn.remove(db, request.app.state.clock, pid, p.user.username)
    except KeyError as e:
        raise HTTPException(404, "unknown connection") from e
    db.commit()
    _poke_tunnel(pid)
    return await _view_after(request, db, pid)


class IndicatorIn(BaseModel):
    source: str = Field(min_length=10)


@router.put("/indicators/{iid}")
async def save_indicator(
    iid: str,
    body: IndicatorIn,
    request: Request,
    p: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    st = request.app.state
    if not ankh_unlocked(db):  # D199: indicator sources = developer mode only
        raise HTTPException(403, "indicator scripts are changed in developer mode only")
    try:
        conn.save_indicator(db, st.clock, iid, body.source, p.user.username)
    except KeyError as e:
        raise HTTPException(404, "unknown indicator") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    db.commit()
    await st.hub.broadcast("connection.updated", {"id": iid})
    return {"indicators": conn.indicator_views(db, st.clock)}


@router.get("/connections/tradingagents/models")
async def ta_models(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    res = await request.app.state.ta.catalog()
    if not res.ok:
        raise HTTPException(503, f"TradingAgents not available: {res.data.get('error')}")
    return {"catalog": res.data.get("catalog", {})}


def http_client(timeout: float) -> httpx.AsyncClient:
    """ONE long-lived client (keep-alive pool) shared by the broker adapter, testers, updater, calendar, clock sync.
    D235: explicit connect timeout 5 s (read/write/pool = `timeout`) and a bounded keep-alive pool. No transport-level
    retries here: the broker adapter shares this client and an order call must never be re-sent automatically."""
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
        limits=httpx.Limits(max_connections=50, max_keepalive_connections=20, keepalive_expiry=30.0),
        follow_redirects=False,
        headers={"User-Agent": "Paytience/0.1"},
    )
