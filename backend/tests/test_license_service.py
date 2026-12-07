"""Task 4 (licensing plan): check_license service — authenticity + revocation + expiry, fail-closed."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.clock import FixedClock
from app.db import Base, make_engine, make_sessionmaker
from app.license_service import LicenseCheck, check_license
from app.licensing import LicensePayload, generate_keypair, sign_license
from app.models import License

NOW = datetime(2026, 6, 1, tzinfo=UTC)
ISSUED = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    engine = make_engine(f"sqlite:///{tmp_path / 'svc.db'}")
    Base.metadata.create_all(engine)
    with make_sessionmaker(engine)() as s:
        yield s
    engine.dispose()


def _issue(session: Session, *, tier: str, expires: datetime | None, token_tier: str | None = None) -> tuple[str, str]:
    """Mint a signed token and store its License row. token_tier lets the signed token claim a different tier
    than the stored row (to prove the DB row is authoritative). Returns (public_b64, token)."""
    priv, pub = generate_keypair()
    token = sign_license(priv, LicensePayload("k1", "alice", token_tier or tier, ISSUED, expires))
    session.add(License(key_id="k1", subject="alice", tier=tier, issued_at=ISSUED, expires_at=expires))
    session.commit()
    return pub, token


def test_ok_for_valid_unrevoked_unexpired(session: Session) -> None:
    pub, token = _issue(session, tier="lesser", expires=datetime(2027, 1, 1, tzinfo=UTC))
    assert check_license(session, pub, token, FixedClock(NOW)) == LicenseCheck(True, "lesser", "k1", "OK")


def test_revoked_rejected(session: Session) -> None:
    pub, token = _issue(session, tier="lesser", expires=None)
    session.execute(update(License).where(License.key_id == "k1").values(revoked=True))
    session.commit()
    assert check_license(session, pub, token, FixedClock(NOW)).reason == "REVOKED"


def test_expired_rejected(session: Session) -> None:
    pub, token = _issue(session, tier="lesser", expires=datetime(2026, 2, 1, tzinfo=UTC))
    assert check_license(session, pub, token, FixedClock(NOW)).reason == "EXPIRED"


def test_unknown_key_rejected(session: Session) -> None:
    priv, pub = generate_keypair()
    token = sign_license(priv, LicensePayload("never-stored", "x", "lesser", ISSUED, None))
    res = check_license(session, pub, token, FixedClock(NOW))
    assert res.reason == "UNKNOWN" and res.ok is False


def test_empty_public_key_fails_closed(session: Session) -> None:
    assert check_license(session, "", "anything.at.all", FixedClock(NOW)) == LicenseCheck(
        False, None, None, "NO_PUBLIC_KEY"
    )


def test_bad_signature_fails_closed(session: Session) -> None:
    _, token = _issue(session, tier="lesser", expires=None)
    _, wrong_pub = generate_keypair()
    res = check_license(session, wrong_pub, token, FixedClock(NOW))
    assert res.ok is False and res.reason == "BAD_SIGNATURE"


def test_malformed_token_rejected(session: Session) -> None:
    _, pub = generate_keypair()
    assert check_license(session, pub, "no-dot-here", FixedClock(NOW)).reason == "MALFORMED"


def test_db_tier_is_authoritative_over_token(session: Session) -> None:
    # Token claims "master" but the stored row is "lesser": the row wins.
    pub, token = _issue(session, tier="lesser", expires=None, token_tier="master")
    res = check_license(session, pub, token, FixedClock(NOW))
    assert res.ok is True and res.tier == "lesser"
