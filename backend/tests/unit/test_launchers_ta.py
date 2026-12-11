"""D234: the launchers never stop on a TradingAgents install problem."""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def start():
    return _load("paytience_start_t", REPO / "start.py")


_STUB = "def read_track_config(p):\n    return ('0.7.x', '0.7.1')\ndef update(*a, **k):\n    {upd}\n"


def _fake_backend(tmp_path, body):
    d = tmp_path / "backend" / "app" / "bias"
    d.mkdir(parents=True)
    (d / "ta_updater.py").write_text(body)
    return tmp_path / "backend"


def test_start_survives_a_missing_updater_module(start, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(start, "BACKEND", tmp_path / "nope")
    start.install_tradingagents()
    assert "TradingAgents check failed" in capsys.readouterr().out


def test_start_survives_an_updater_that_raises(start, tmp_path, monkeypatch, capsys):
    body = _STUB.format(upd="raise RuntimeError('boom')")
    monkeypatch.setattr(start, "BACKEND", _fake_backend(tmp_path, body))
    start.install_tradingagents()
    assert "boom" in capsys.readouterr().out


def test_start_reports_an_error_status_and_returns(start, tmp_path, monkeypatch, capsys):
    body = _STUB.format(upd="return {'last_error': 'pip failed'}")
    monkeypatch.setattr(start, "BACKEND", _fake_backend(tmp_path, body))
    start.install_tradingagents()
    assert "not updated" in capsys.readouterr().out


def test_start_with_a_failing_runner_returns_error_status(tmp_path):
    from app.bias import ta_updater as ta

    def runner(cmd, env, cwd, timeout):
        return 1, "no network"

    st = ta.update(tmp_path / ".venv-ta", tmp_path / "v", runner=runner, use_git=True, log=lambda *_: None)
    assert st["last_error"] and not (tmp_path / ".venv-ta").exists()


def test_desktop_helper_never_raises(monkeypatch, capsys):
    import sys

    sys.path.insert(0, str(REPO / "desktop"))
    try:
        desk = _load("paytience_app_t", REPO / "desktop" / "paytience_app.py")
    finally:
        sys.path.remove(str(REPO / "desktop"))
    monkeypatch.setattr(desk, "_python_for_venv", lambda: (_ for _ in ()).throw(RuntimeError("no python")))
    desk.update_tradingagents()
    assert "TradingAgents check failed" in capsys.readouterr().out
