"""Plan 2 Task A1: engine-free client launcher (desktop/paytience_client.py)."""

from __future__ import annotations

import importlib.util
import re
from types import ModuleType

import pytest

from app.settings import REPO_ROOT

LAUNCHER = REPO_ROOT / "desktop" / "paytience_client.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("paytience_client", LAUNCHER)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_resolve_prefers_env() -> None:
    mod = _load()
    assert (
        mod.resolve_server_url({"server_url": "https://cfg"}, {"PAYTIENCE_SERVER_URL": "https://env"}) == "https://env"
    )


def test_resolve_falls_back_to_config() -> None:
    mod = _load()
    assert mod.resolve_server_url({"server_url": "https://cfg"}, {}) == "https://cfg"


def test_resolve_errors_when_unset() -> None:
    mod = _load()
    with pytest.raises(SystemExit):
        mod.resolve_server_url({}, {})


def test_launcher_ships_no_engine() -> None:
    """The client build must not import the engine or start a backend — the whole point of the split."""
    src = LAUNCHER.read_text()
    forbidden = r"\b(app\.engine|app\.risk|app\.management|app\.phases|app\.bias|app\.backtest|uvicorn|fastapi)\b"
    assert not re.search(forbidden, src), "client launcher must not reference engine/backend modules"
    assert "import app" not in src and "from app" not in src
