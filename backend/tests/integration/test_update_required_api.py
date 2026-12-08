"""A5: public (pre-auth) login-screen update gate. Desktop-only; in server/test mode it reports not-required and refuses install."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_required_is_public_and_false_off_desktop(client: TestClient) -> None:
    r = client.get("/api/updates/required")  # no auth, no session
    assert r.status_code == 200
    assert r.json() == {"required": False, "commit": None, "blocked": None, "desktop": False}


def test_force_install_refused_off_desktop(client: TestClient) -> None:
    r = client.post("/api/updates/force-install")  # no auth
    assert r.status_code == 409 and "desktop app" in r.text
