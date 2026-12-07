"""Admin CLI: `python -m app.cli keys | create-admin [user] | set-password [user] | rename-user OLD NEW
| license-keypair | license-issue SUBJECT [--tier master|lesser] [--days N] | license-revoke KEY_ID
| license-list | dev-hash`."""

from __future__ import annotations

import getpass
import os
import secrets
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import Engine

from app import audit
from app.auth import create_user, hash_password
from app.clock import SystemClock
from app.crypto import new_master_key
from app.db import Base, make_engine, make_sessionmaker
from app.licensing import LicensePayload, generate_keypair, sign_license
from app.models import License, User
from app.settings import get_settings

DEFAULT_ADMIN = "PayDay"


@contextmanager
def _engine() -> Iterator[Engine]:
    """Engine that is always disposed AFTER every session using it has closed."""
    url = get_settings().database_url
    if url.startswith("sqlite:///"):
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    engine = make_engine(url)
    try:
        Base.metadata.create_all(engine)
        yield engine
    finally:
        engine.dispose()


def _password() -> str:
    pw = os.environ.pop("PAYTIENCE_ADMIN_PASSWORD", "") or getpass.getpass("Dashboard password: ")
    if not os.environ.get("CI") and pw and sys.stdin.isatty() and getpass.getpass("Repeat password: ") != pw:
        raise SystemExit("passwords do not match")
    return pw


def _admin(cmd: str, username: str) -> int:
    pw = _password()
    with _engine() as engine, make_sessionmaker(engine)() as s:
        existing = s.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if cmd == "create-admin":
            if existing:
                print(f"user {username!r} already exists (use set-password)")
                return 1
            create_user(s, username, pw)
        else:
            if not existing:
                print(f"no user {username!r}")
                return 1
            existing.password_hash = hash_password(pw)
        audit.record(s, SystemClock(), "cli", f"auth.{cmd}", username, {})
        s.commit()
    print(f"{cmd}: ok for user {username!r}")
    return 0


def _rename(old: str, new: str) -> int:
    with _engine() as engine, make_sessionmaker(engine)() as s:
        u = s.execute(select(User).where(User.username == old)).scalar_one_or_none()
        if u is None:
            print(f"no user {old!r}")
            return 1
        if s.execute(select(User).where(User.username == new)).scalar_one_or_none():
            print(f"user {new!r} already exists")
            return 1
        u.username = new
        audit.record(s, SystemClock(), "cli", "auth.rename-user", new, {"from": old})
        s.commit()
    print(f"renamed {old!r} → {new!r}")
    return 0


def _license_issue(subject: str, tier: str, days: int | None) -> int:
    priv = os.environ.get("PAYTIENCE_LICENSE_PRIVATE_KEY", "")
    if not priv:
        print("set PAYTIENCE_LICENSE_PRIVATE_KEY first (run `license-keypair`)")
        return 1
    if tier not in ("master", "lesser"):
        print("tier must be 'master' or 'lesser'")
        return 2
    now = SystemClock().now()
    key_id = secrets.token_hex(8)
    expires = now + timedelta(days=days) if days is not None else None
    token = sign_license(priv, LicensePayload(key_id, subject, tier, now, expires))
    with _engine() as engine, make_sessionmaker(engine)() as s:
        s.add(License(key_id=key_id, subject=subject, tier=tier, issued_at=now, expires_at=expires))
        audit.record(s, SystemClock(), "cli", "license.issue", subject, {"key_id": key_id, "tier": tier})
        s.commit()
    print(token)  # the ONLY place the token is ever shown — hand it to the customer
    return 0


def _license_revoke(key_id: str) -> int:
    with _engine() as engine, make_sessionmaker(engine)() as s:
        row = s.execute(select(License).where(License.key_id == key_id)).scalar_one_or_none()
        if row is None:
            print(f"no license {key_id!r}")
            return 1
        row.revoked, row.revoked_at = True, SystemClock().now()
        audit.record(s, SystemClock(), "cli", "license.revoke", key_id, {})
        s.commit()
    print(f"revoked {key_id}")
    return 0


def _license_list() -> int:
    with _engine() as engine, make_sessionmaker(engine)() as s:
        for r in s.execute(select(License).order_by(License.id)).scalars().all():
            exp = r.expires_at.date().isoformat() if r.expires_at else "never"
            print(f"{r.key_id}  {r.subject}  {r.tier}  exp={exp}  revoked={r.revoked}")
    return 0


def _parse_issue_flags(rest: list[str]) -> tuple[str, int | None] | None:
    tier, days = "lesser", None
    i = 0
    while i < len(rest):
        if rest[i] == "--tier" and i + 1 < len(rest):
            tier, i = rest[i + 1], i + 2
        elif rest[i] == "--days" and i + 1 < len(rest):
            if not rest[i + 1].isdigit() or int(rest[i + 1]) < 1:
                return None  # --days must be a positive integer
            days, i = int(rest[i + 1]), i + 2
        else:
            return None
    return tier, days


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd == "keys":
        print(f"PAYTIENCE_MASTER_KEY={new_master_key()}")
        print(f"PAYTIENCE_WEBHOOK_SECRET={secrets.token_urlsafe(32)}")
        return 0
    if cmd in ("create-admin", "set-password"):
        username = (argv[1] if len(argv) > 1 else "") or get_settings().admin_user or DEFAULT_ADMIN
        return _admin(cmd, username)
    if cmd == "rename-user" and len(argv) == 3:
        return _rename(argv[1], argv[2])
    if cmd == "license-keypair":
        priv, pub = generate_keypair()
        print(f"PAYTIENCE_LICENSE_PRIVATE_KEY={priv}")  # server only — NEVER ship or commit this
        print(f"PAYTIENCE_LICENSE_PUBLIC_KEY={pub}")  # safe to ship in the client build
        return 0
    if cmd == "license-issue" and len(argv) >= 2:
        parsed = _parse_issue_flags(argv[2:])
        if parsed is None:
            print(__doc__)
            return 2
        return _license_issue(argv[1], *parsed)
    if cmd == "license-revoke" and len(argv) == 2:
        return _license_revoke(argv[1])
    if cmd == "license-list":
        return _license_list()
    if cmd == "dev-hash":
        print(hash_password(_password()))  # paste into app/api/dev.py DEV_PASSWORD_HASH; the password is never stored
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
