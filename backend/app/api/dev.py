"""D195 (user 2026-12-04): developer password lock for the AnkhReflect option.

The AnkhReflect connection card is hidden, and saving its pairing secret is refused, until the developer password is
entered once. Only an argon2 HASH of the password is stored here, never the password itself. Failed attempts are
rate-limited; unlock and lock are audited. Locking again is one click. The lock gates the OPTION only: an already
saved bridge keeps protecting open positions (never cut a live safety path off by a UI lock).
"""

from __future__ import annotations

import asyncio
import contextvars
import secrets
from decimal import Decimal
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import audit
from app.api.deps import Principal, current_user, get_db
from app.auth import RateLimiter

router = APIRouter(prefix="/api/dev")

DEV_PASSWORD_HASH = "$argon2id$v=19$m=65536,t=3,p=4$q3Y7U4rGh311BRuD60WW9g$InVQxLNnDHjewVL9EVzbsMHS9UQH9pNV0mxKMNPoy5k"  # noqa: S105 — argon2 hash, not the password
UNLOCK_KEY = "dev.ankhreflect_unlocked"
_limiter = RateLimiter(5, 300)
_ph = PasswordHasher()


# D201 (user 2026-12-08): developer mode is per browser tab and per app run. Unlock hands the tab a random token
# (kept in sessionStorage, gone when the tab/window closes); the server keeps tokens in memory only, so every restart
# of Paytience locks again. The request's X-Dev-Token header is checked by DevTokenMiddleware into _dev_ok.
DEV_HEADER = "x-dev-token"
_dev_ok: contextvars.ContextVar[bool] = contextvars.ContextVar("dev_ok", default=False)


def dev_tokens(app: Any) -> set[str]:
    if not hasattr(app.state, "dev_tokens"):
        app.state.dev_tokens = set()
    return app.state.dev_tokens  # type: ignore[no-any-return]


class DevTokenMiddleware:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        tok = dict(scope.get("headers") or []).get(DEV_HEADER.encode(), b"").decode("latin-1")
        ok = bool(tok) and tok in dev_tokens(scope["app"])
        reset = _dev_ok.set(ok)
        try:
            await self.app(scope, receive, send)
        finally:
            _dev_ok.reset(reset)


def ankh_unlocked(db: Session | None = None) -> bool:  # db kept for the old call sites
    return _dev_ok.get()


def check_password(pw: str) -> bool:
    try:
        return bool(_ph.verify(DEV_PASSWORD_HASH, pw))
    except (VerificationError, InvalidHashError):
        return False


class UnlockIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)


@router.get("/ankhreflect")
def status(_: Principal = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"unlocked": ankh_unlocked(db)}


@router.post("/ankhreflect/unlock")
def unlock(
    body: UnlockIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    client = request.client.host if request.client else "?"
    if _limiter.blocked(client):
        raise HTTPException(429, "too many wrong developer passwords — wait 5 minutes")
    if not check_password(body.password):
        _limiter.fail(client)
        audit.record(db, request.app.state.clock, p.user.username, "dev.ankhreflect_unlock_failed")
        db.commit()
        raise HTTPException(403, "wrong developer password")
    tok = secrets.token_urlsafe(32)
    dev_tokens(request.app).add(tok)
    audit.record(db, request.app.state.clock, p.user.username, "dev.ankhreflect_unlocked")
    db.commit()
    return {"unlocked": True, "token": tok}


@router.post("/ankhreflect/lock")
def lock(request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    dev_tokens(request.app).discard(request.headers.get(DEV_HEADER, ""))
    audit.record(db, request.app.state.clock, p.user.username, "dev.ankhreflect_locked")
    db.commit()
    return {"unlocked": False}


# ---------- D197: Paytience-driven bridge test (Sim / Playback accounts only) ----------
class BridgeTestIn(BaseModel):
    account: str = Field(min_length=1, max_length=64)
    ref_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


_bridge_lock = asyncio.Lock()


@router.post("/ankhreflect/bridge-test")
async def bridge_test(
    body: BridgeTestIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    from app.clock import session_date
    from app.contracts import order_contract
    from app.execution.adapters.ankhreflect import AnkhReflectAdapter
    from app.execution.adapters.base import BrokerError
    from app.execution.bridge_test import account_allowed, run_bridge_test

    st = request.app.state
    if not ankh_unlocked(db):
        raise HTTPException(403, "unlock the developer options first")
    if not account_allowed(body.account):
        raise HTTPException(
            422, "the bridge test only runs on a NinjaTrader Sim/Playback account (Sim101, Playback101)"
        )
    link = getattr(st, "ankh_link", None)
    if link is None or not link.connected:
        raise HTTPException(409, "the AnkhReflect add-on is not connected")
    if _bridge_lock.locked():
        raise HTTPException(409, "a bridge test is already running")

    def contract_for(sym: str) -> str:
        inst = st.rules.rules.instruments[sym]
        c = order_contract(sym, inst.contract, session_date(st.clock.now()))
        if c is None:
            raise BrokerError(f"{sym}: no futures contract configured")
        return c

    async with _bridge_lock:
        audit.record(db, st.clock, p.user.username, "dev.bridge_test_started", body.account)
        db.commit()
        ad = AnkhReflectAdapter(link, {"MNQ": "MNQ"}, contract_for=contract_for)
        r = await run_bridge_test(ad, body.account, body.ref_price, stamp=f"BT{st.clock.now():%H%M%S}")
        audit.record(db, st.clock, p.user.username, "dev.bridge_test_done", body.account, {"passed": r.passed})
        db.commit()
    return {"account": r.account, "passed": r.passed, "steps": r.steps}
