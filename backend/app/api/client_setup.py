"""D239 (owner 2026-12-14): "secondary client pass" + per-client AnkhReflect pairing secrets.

The secondary client pass unlocks ONE thing: the add-on install card used when the owner sets up a client's PC in
person. Its token is valid only on /api/client-setup/* — it never sets developer mode (no other developer option,
route or tab opens). Only an argon2 HASH of the pass is stored here.

Each client (= logged-in Paytience user) gets their own 48-char pairing secret, stored encrypted (provider row
"ankhreflect_clients"), revocable one at a time by the owner in developer mode. SAFETY: an add-on that pairs with a
client secret attaches to its OWN link (app.state.ankh_client_links) that no order adapter reads, so it can never
receive the owner's orders; the owner's single order link (D194) is unchanged.
"""

from __future__ import annotations

import contextlib
import hmac
import secrets
import string
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.api.deps import Principal, current_user, get_db
from app.api.dev import ankh_unlocked
from app.auth import RateLimiter

router = APIRouter()

CLIENT_PASS_HASH = "$argon2id$v=19$m=65536,t=3,p=4$k1t2SPjEKK29trtPIgq3HA$qZa14P/vzixLyFEmU/PAodVN6zyt3j2r75EXsoaWLDc"  # noqa: S105 — argon2 hash, not the pass
CLIENT_HEADER = "x-client-setup-token"
PROVIDER = "ankhreflect_clients"
_limiter = RateLimiter(5, 300)
_ph = PasswordHasher()


def check_client_pass(pw: str) -> bool:
    try:
        return bool(_ph.verify(CLIENT_PASS_HASH, pw))
    except (VerificationError, InvalidHashError):
        return False


def setup_tokens(app: Any) -> set[str]:
    if not hasattr(app.state, "client_setup_tokens"):
        app.state.client_setup_tokens = set()
    return app.state.client_setup_tokens  # type: ignore[no-any-return]


def client_links(app: Any) -> dict[str, Any]:
    if not hasattr(app.state, "ankh_client_links"):
        app.state.ankh_client_links = {}
    return app.state.ankh_client_links  # type: ignore[no-any-return]


def client_sockets(app: Any) -> dict[str, Any]:
    if not hasattr(app.state, "ankh_client_ws"):
        app.state.ankh_client_ws = {}
    return app.state.ankh_client_ws  # type: ignore[no-any-return]


def _vault(app: Any) -> Any:
    from app.crypto import MasterKeyMissing, Vault

    try:
        return Vault(app.state.settings.master_key.get_secret_value())
    except MasterKeyMissing as e:
        raise HTTPException(400, "master key missing") from e


def _load(db: Session, app: Any) -> tuple[Any, dict[str, str]]:
    from app.models import ApiCredential

    row = db.execute(select(ApiCredential).where(ApiCredential.provider == PROVIDER)).scalar_one_or_none()
    return row, (_vault(app).open(row.ciphertext) if row is not None else {})


def _store(db: Session, app: Any, row: Any, data: dict[str, str]) -> None:
    from app.models import ApiCredential

    if row is None:
        row = ApiCredential(provider=PROVIDER, ciphertext="", hints={}, status="saved")
        db.add(row)
    row.ciphertext = _vault(app).seal(data)
    row.hints = {}
    row.updated_at = app.state.clock.now()


def client_for_token(app: Any, token: str) -> str | None:
    """Which client a pairing token belongs to (None = not a client secret). Used by the relay."""
    from app.crypto import Vault
    from app.models import ApiCredential

    if not token:
        return None
    with app.state.sessionmaker() as s:
        row = s.execute(select(ApiCredential).where(ApiCredential.provider == PROVIDER)).scalar_one_or_none()
    if row is None:
        return None
    data = Vault(app.state.settings.master_key.get_secret_value()).open(row.ciphertext)
    for name, sec in data.items():
        if hmac.compare_digest(token.encode(), sec.encode()):
            return name
    return None


def _ws_url(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{'wss' if proto == 'https' else 'ws'}://{host}/api/ankh/ws"


def _require_setup_token(request: Request) -> None:
    tok = request.headers.get(CLIENT_HEADER, "")
    if not tok or tok not in setup_tokens(request.app):
        raise HTTPException(403, "enter the client setup pass first")


class PassIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)


@router.post("/api/client-setup/unlock")
def unlock(
    body: PassIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    client = request.client.host if request.client else "?"
    if _limiter.blocked(client):
        raise HTTPException(429, "too many wrong passes — wait 5 minutes")
    if not check_client_pass(body.password):
        _limiter.fail(client)
        audit.record(db, request.app.state.clock, p.user.username, "client_setup.unlock_failed")
        db.commit()
        raise HTTPException(403, "wrong client setup pass")
    tok = secrets.token_urlsafe(32)
    setup_tokens(request.app).add(tok)
    audit.record(db, request.app.state.clock, p.user.username, "client_setup.unlocked")
    db.commit()
    return {"token": tok}


@router.post("/api/client-setup/lock")
def lock(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    setup_tokens(request.app).discard(request.headers.get(CLIENT_HEADER, ""))
    return {"locked": True}


@router.post("/api/client-setup/pair")
def pair(request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    """This client's own pairing secret (created on first use) + the server address for the add-on."""
    _require_setup_token(request)
    name = p.user.username
    row, data = _load(db, request.app)
    created = name not in data
    if created:
        alphabet = string.ascii_letters + string.digits
        data[name] = "".join(secrets.choice(alphabet) for _ in range(48))
        _store(db, request.app, row, data)
    audit.record(db, request.app.state.clock, name, "client_setup.paired", name, {"created": created})
    db.commit()
    return {"client": name, "secret": data[name], "server_url": _ws_url(request)}


@router.get("/api/client-setup/status")
def status(request: Request, p: Principal = Depends(current_user)) -> dict[str, Any]:
    _require_setup_token(request)
    link = client_links(request.app).get(p.user.username)
    return {"server_url": _ws_url(request), "connected": bool(link and link.connected)}


# ---------- owner (developer mode): list / revoke client secrets ----------
@router.get("/api/dev/ankhreflect/clients")
def list_clients(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if not ankh_unlocked(db):
        raise HTTPException(403, "unlock the developer options first")
    _, data = _load(db, request.app)
    links = client_links(request.app)
    return {"clients": [{"name": n, "connected": bool(links.get(n) and links[n].connected)} for n in sorted(data)]}


@router.delete("/api/dev/ankhreflect/clients/{name}")
async def revoke_client(
    name: str, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if not ankh_unlocked(db):
        raise HTTPException(403, "unlock the developer options first")
    row, data = _load(db, request.app)
    if name not in data:
        raise HTTPException(404, "no such client")
    del data[name]
    _store(db, request.app, row, data)
    audit.record(db, request.app.state.clock, p.user.username, "client_setup.revoked", name)
    db.commit()
    client_links(request.app).pop(name, None)
    ws = client_sockets(request.app).pop(name, None)
    if ws is not None:
        with contextlib.suppress(Exception):  # already gone is fine
            await ws.close(4401)
    return {"revoked": name}
