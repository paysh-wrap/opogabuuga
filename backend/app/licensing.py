"""Per-user license tokens: Ed25519-signed payloads (design 2026-12-07, §8.2).

Pure module: no I/O, no clock, no DB. The owner's server/CLI signs with the PRIVATE key (env
PAYTIENCE_LICENSE_PRIVATE_KEY, never shipped); a CLIENT build verifies with the PUBLIC key only.
Expiry and revocation are NOT checked here — that needs the clock and the DB (see license_service).
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import datetime

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

_ENC = serialization.Encoding.Raw
_PRIV_FMT = serialization.PrivateFormat.Raw
_PUB_FMT = serialization.PublicFormat.Raw
_NO_ENC = serialization.NoEncryption()


class InvalidLicense(Exception):
    """Token is malformed, not authentic, or signed by the wrong key."""


@dataclass(frozen=True)
class LicensePayload:
    key_id: str
    subject: str
    tier: str  # "master" | "lesser"
    issued_at: datetime
    expires_at: datetime | None


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode()


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s.encode())


def generate_keypair() -> tuple[str, str]:
    """Return (private_b64, public_b64) for a fresh Ed25519 key (base64 of the raw 32-byte keys)."""
    priv = ed25519.Ed25519PrivateKey.generate()
    raw_priv = priv.private_bytes(_ENC, _PRIV_FMT, _NO_ENC)
    raw_pub = priv.public_key().public_bytes(_ENC, _PUB_FMT)
    return base64.b64encode(raw_priv).decode(), base64.b64encode(raw_pub).decode()


def _canonical(payload: LicensePayload) -> bytes:
    return json.dumps(
        {
            "key_id": payload.key_id,
            "subject": payload.subject,
            "tier": payload.tier,
            "issued_at": payload.issued_at.isoformat(),
            "expires_at": payload.expires_at.isoformat() if payload.expires_at is not None else None,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def sign_license(private_b64: str, payload: LicensePayload) -> str:
    """Sign a payload; returns "<body_b64url>.<sig_b64url>". The signature covers the exact body bytes."""
    priv = ed25519.Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_b64))
    body = _canonical(payload)
    return f"{_b64e(body)}.{_b64e(priv.sign(body))}"


def verify_license(public_b64: str, token: str) -> LicensePayload:
    """Verify authenticity and parse. Raises InvalidLicense on any malformation or bad signature.

    Does not check expiry or revocation — license_service.check_license does, with the clock and DB.
    """
    parts = token.split(".")
    if len(parts) != 2:
        raise InvalidLicense("token must be '<body>.<sig>'")
    try:
        body, sig = _b64d(parts[0]), _b64d(parts[1])
        pub = ed25519.Ed25519PublicKey.from_public_bytes(base64.b64decode(public_b64))
        pub.verify(sig, body)  # raises InvalidSignature if forged or wrong key
        data = json.loads(body)
        issued = datetime.fromisoformat(data["issued_at"])
        raw_exp = data["expires_at"]
        expires = datetime.fromisoformat(raw_exp) if raw_exp is not None else None
        return LicensePayload(
            key_id=str(data["key_id"]),
            subject=str(data["subject"]),
            tier=str(data["tier"]),
            issued_at=issued,
            expires_at=expires,
        )
    except (InvalidSignature, binascii.Error, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        raise InvalidLicense("license token is not authentic") from e
