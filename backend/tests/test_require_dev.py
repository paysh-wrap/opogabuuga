"""Task 5 (licensing plan): require_dev guard — reuses the existing developer-password lock (app/api/dev.py)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import app.api.dev as dev
from app.api.deps import require_dev

DEV_PW = "the-developer-password-123"


def _req(**headers: str) -> object:
    return SimpleNamespace(headers=headers)


@pytest.fixture(autouse=True)
def _known_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    # The real DEV_PASSWORD_HASH's plaintext is a secret we don't know; pin a known one for the test.
    monkeypatch.setattr(dev, "DEV_PASSWORD_HASH", dev._ph.hash(DEV_PW))


def test_accepts_correct_password() -> None:
    assert require_dev(_req(**{"x-dev-password": DEV_PW})) is None  # type: ignore[arg-type]


def test_rejects_wrong_password() -> None:
    with pytest.raises(HTTPException) as e:
        require_dev(_req(**{"x-dev-password": "nope"}))  # type: ignore[arg-type]
    assert e.value.status_code == 403


def test_rejects_missing_header() -> None:
    with pytest.raises(HTTPException) as e:
        require_dev(_req())  # type: ignore[arg-type]
    assert e.value.status_code == 403
