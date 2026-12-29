"""Shared request dependencies: DB session, auth, CSRF."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.auth import CSRF_HEADER, SESSION_COOKIE, csrf_ok, resolve_session
from app.models import AuthSession, User


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.sessionmaker() as s:
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise


@dataclass
class Principal:
    user: User
    session: AuthSession


def current_user(request: Request, db: Session = Depends(get_db)) -> Principal:
    res = resolve_session(db, request.cookies.get(SESSION_COOKIE), request.app.state.clock)
    if res is None:
        raise HTTPException(401, "login required")
    user, sess = res
    if request.method not in ("GET", "HEAD", "OPTIONS") and not csrf_ok(sess, request.headers.get(CSRF_HEADER)):
        raise HTTPException(403, "CSRF token missing or invalid")
    return Principal(user, sess)


def require_dev(request: Request) -> None:
    """Gate a route behind the developer password (design 2026-12-07; reuses the AnkhReflect lock in app.api.dev).

    The client sends the password in the X-Dev-Password header. Lazy import avoids a deps<->api.dev import cycle.
    """
    from app.api.dev import check_password  # lazy import avoids the deps<->api.dev cycle

    if not check_password(request.headers.get("x-dev-password", "")):
        raise HTTPException(403, "developer password required")
