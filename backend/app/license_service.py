"""License check against the server's records (design 2026-12-07, §8.2).

Combines the pure signature check (app.licensing) with revocation and expiry, which need the DB and the
injected clock. Fail-closed: anything not provably valid returns ok=False with a reason code. The tier is
taken from the stored row, not the token, so a re-issued or re-tiered key is authoritative.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import Clock
from app.licensing import InvalidLicense, verify_license
from app.models import License


@dataclass(frozen=True)
class LicenseCheck:
    ok: bool
    tier: str | None
    key_id: str | None
    reason: str  # OK | NO_PUBLIC_KEY | MALFORMED | BAD_SIGNATURE | UNKNOWN | REVOKED | EXPIRED


def check_license(s: Session, public_b64: str, token: str, clock: Clock) -> LicenseCheck:
    if not public_b64:
        return LicenseCheck(False, None, None, "NO_PUBLIC_KEY")
    if "." not in token:
        return LicenseCheck(False, None, None, "MALFORMED")
    try:
        payload = verify_license(public_b64, token)
    except InvalidLicense:
        return LicenseCheck(False, None, None, "BAD_SIGNATURE")
    row = s.execute(select(License).where(License.key_id == payload.key_id)).scalar_one_or_none()
    if row is None:
        return LicenseCheck(False, None, payload.key_id, "UNKNOWN")
    if row.revoked:
        return LicenseCheck(False, row.tier, row.key_id, "REVOKED")
    if row.expires_at is not None and row.expires_at <= clock.now():
        return LicenseCheck(False, row.tier, row.key_id, "EXPIRED")
    return LicenseCheck(True, row.tier, row.key_id, "OK")
