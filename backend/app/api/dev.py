"""D195 (user 2026-12-04): developer password lock for the AnkhReflect option.

The AnkhReflect connection card is hidden, and saving its pairing secret is refused, until the developer password is
entered once. Only an argon2 HASH of the password is stored here, never the password itself. Failed attempts are
rate-limited; unlock and lock are audited. Locking again is one click. The lock gates the OPTION only: an already
saved bridge keeps protecting open positions (never cut a live safety path off by a UI lock).
"""

from __future__ import annotations

from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import audit
from app.api.deps import Principal, current_user, get_db
from app.auth import RateLimiter
from app.automation import state as stt

router = APIRouter(prefix="/api/dev")

DEV_PASSWORD_HASH = "$argon2id$v=19$m=65536,t=3,p=4$q3Y7U4rGh311BRuD60WW9g$InVQxLNnDHjewVL9EVzbsMHS9UQH9pNV0mxKMNPoy5k"  # noqa: S105 — argon2 hash, not the password
UNLOCK_KEY = "dev.ankhreflect_unlocked"
_limiter = RateLimiter(5, 300)
_ph = PasswordHasher()


def ankh_unlocked(db: Session) -> bool:
    return bool(stt.get_setting(db, UNLOCK_KEY, False))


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
    stt.set_setting(db, UNLOCK_KEY, True, request.app.state.clock.now())
    audit.record(db, request.app.state.clock, p.user.username, "dev.ankhreflect_unlocked")
    db.commit()
    return {"unlocked": True}


@router.post("/ankhreflect/lock")
def lock(request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    stt.set_setting(db, UNLOCK_KEY, False, request.app.state.clock.now())
    audit.record(db, request.app.state.clock, p.user.username, "dev.ankhreflect_locked")
    db.commit()
    return {"unlocked": False}
