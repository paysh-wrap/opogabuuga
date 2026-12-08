"""A5: public (pre-auth) login-screen update gate.

Desktop-only; in server/test mode it reports not-required and refuses install."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_required_is_public_and_false_off_desktop(client: TestClient) -> None:
    r = client.get("/api/updates/required")  # no auth, no session
    assert r.status_code == 200
    assert r.json() == {"required": False, "commit": None, "blocked": None, "desktop": False}


def test_force_install_refused_off_desktop(client: TestClient) -> None:
    r = client.post("/api/updates/force-install")  # no auth
    assert r.status_code == 409 and "desktop app" in r.text


def _desktop_env(monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("PAYTIENCE_APP_DIR", str(tmp_path / "app"))
    monkeypatch.setenv("PAYTIENCE_UPDATES_DIR", str(tmp_path / "updates"))
    monkeypatch.delenv("PAYTIENCE_UPDATE_DRY_RUN", raising=False)


def test_force_install_refuses_cross_site_post_without_app_header(client: TestClient, monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Security audit 2026-12-08 #8: a web page cannot fire this pre-auth POST (it cannot add the app header
    without a CORS preflight, and the server allows none)."""
    _desktop_env(monkeypatch, tmp_path)
    r = client.post("/api/updates/force-install")
    assert r.status_code == 403


def test_force_install_refuses_foreign_origin(client: TestClient, monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    _desktop_env(monkeypatch, tmp_path)
    r = client.post("/api/updates/force-install", headers={"x-csrf-token": "", "origin": "https://evil.example"})
    assert r.status_code == 403


def test_force_install_same_origin_app_request_passes_guard(client: TestClient, monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    _desktop_env(monkeypatch, tmp_path)
    r = client.post("/api/updates/force-install", headers={"x-csrf-token": "", "origin": "http://testserver"})
    assert r.status_code == 409  # guard passed; the Windows-only install path refuses on Linux
