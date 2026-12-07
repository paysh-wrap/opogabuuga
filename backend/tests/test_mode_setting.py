"""Task 1 (licensing plan): FULL/CLIENT build-mode setting + read-only /api/system/mode."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.clock import FixedClock
from app.main import create_app
from app.settings import Settings


def _client(settings: Settings, clock: FixedClock, **overrides: object) -> TestClient:
    # No context manager: the mode endpoint reads app.state set in create_app, not in lifespan.
    return TestClient(create_app(settings.model_copy(update=overrides), clock))


def test_mode_defaults_to_full() -> None:
    assert Settings.model_fields["mode"].default == "full"
    assert Settings.model_fields["license_public_key"].default == ""


def test_mode_endpoint_reports_full(settings: Settings, clock: FixedClock) -> None:
    r = _client(settings, clock, mode="full").get("/api/system/mode")
    assert r.status_code == 200
    assert r.json()["mode"] == "full"


def test_mode_endpoint_reports_client(settings: Settings, clock: FixedClock) -> None:
    assert _client(settings, clock, mode="client").get("/api/system/mode").json()["mode"] == "client"


def test_mode_endpoint_licensed_flag(settings: Settings, clock: FixedClock) -> None:
    unset = _client(settings, clock, mode="client", license_public_key="")
    assert unset.get("/api/system/mode").json()["licensed"] is False
    setk = _client(settings, clock, mode="client", license_public_key="somepubkeyb64")
    assert setk.get("/api/system/mode").json()["licensed"] is True
