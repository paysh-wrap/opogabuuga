"""Task 2 (licensing plan): Ed25519 license sign/verify (pure, no I/O, no clock)."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime

import pytest

from app.licensing import InvalidLicense, LicensePayload, generate_keypair, sign_license, verify_license

P = LicensePayload("k1", "alice", "lesser", datetime(2026, 1, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC))


def test_roundtrip_verifies() -> None:
    priv, pub = generate_keypair()
    assert verify_license(pub, sign_license(priv, P)) == P


def test_expires_none_roundtrips() -> None:
    priv, pub = generate_keypair()
    p = LicensePayload("k2", "bob", "master", datetime(2026, 6, 1, tzinfo=UTC), None)
    assert verify_license(pub, sign_license(priv, p)) == p


def test_tampered_payload_rejected() -> None:
    priv, pub = generate_keypair()
    _, sig = sign_license(priv, P).split(".")
    forged = base64.urlsafe_b64encode(
        json.dumps(
            {
                "key_id": "k1",
                "subject": "alice",
                "tier": "master",  # escalated tier
                "issued_at": "2026-01-01T00:00:00+00:00",
                "expires_at": "2027-01-01T00:00:00+00:00",
            }
        ).encode()
    ).decode()
    with pytest.raises(InvalidLicense):
        verify_license(pub, f"{forged}.{sig}")


def test_wrong_key_rejected() -> None:
    priv, _ = generate_keypair()
    _, other_pub = generate_keypair()
    with pytest.raises(InvalidLicense):
        verify_license(other_pub, sign_license(priv, P))


def test_garbage_tokens_rejected() -> None:
    _, pub = generate_keypair()
    for junk in ["", "no-dot", "a.b.c", "!!.!!", ".", "onlybody."]:
        with pytest.raises(InvalidLicense):
            verify_license(pub, junk)


def test_keypair_is_random() -> None:
    assert generate_keypair()[0] != generate_keypair()[0]
