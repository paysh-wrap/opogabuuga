"""Plan 2 Task A2: the client PyInstaller spec must bundle no engine/backend/UI."""

from __future__ import annotations

from app.settings import REPO_ROOT

SPEC = REPO_ROOT / "desktop" / "paytience_client.spec"


def test_client_spec_bundles_no_engine_or_backend() -> None:
    src = SPEC.read_text()
    for forbidden in ("backend/app", 'collect_submodules("app")', "frontend/dist", "engine", "/config"):
        assert forbidden not in src, f"client spec must not bundle {forbidden!r}"


def test_client_spec_targets_the_launcher() -> None:
    assert "paytience_client.py" in SPEC.read_text()
    assert "paytience_app.py" not in SPEC.read_text()  # that is the full build's entry
