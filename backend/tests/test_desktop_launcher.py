"""Launcher helpers (audit #4, #6, #7): proxy-header trust, .env ACL, opt-in loopback bind."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

_P = Path(__file__).resolve().parents[2] / "desktop" / "paytience_app.py"


@pytest.fixture(scope="module")
def launcher():
    spec = importlib.util.spec_from_file_location("paytience_app_under_test", _P)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_uvicorn_trusts_proxy_headers_only_from_loopback(launcher):
    kw = launcher.uvicorn_kwargs("0.0.0.0")
    assert kw["proxy_headers"] is True
    assert kw["forwarded_allow_ips"] == "127.0.0.1"
    assert kw["host"] == "0.0.0.0" and kw["port"] == 8000


def test_bind_default_and_opt_in(launcher, monkeypatch):
    monkeypatch.delenv("PAYTIENCE_BIND", raising=False)
    assert launcher.bind_host() == "0.0.0.0"
    monkeypatch.setenv("PAYTIENCE_BIND", "local")
    assert launcher.bind_host() == "127.0.0.1"
    monkeypatch.setenv("PAYTIENCE_BIND", " LOCAL ")
    assert launcher.bind_host() == "127.0.0.1"
    monkeypatch.setenv("PAYTIENCE_BIND", "lan")
    assert launcher.bind_host() == "0.0.0.0"


def test_acl_noop_off_windows(launcher):
    calls = []
    assert launcher.restrict_env_acl(Path("x"), run=lambda *a, **k: calls.append(a), is_windows=False) is False
    assert calls == []


def test_acl_windows_calls_icacls(launcher, monkeypatch):
    monkeypatch.setenv("USERNAME", "bob")
    calls = []

    def run(cmd, **k):
        calls.append(cmd)
        return SimpleNamespace(returncode=0)

    assert launcher.restrict_env_acl(Path("a/.env"), run=run, is_windows=True) is True
    assert calls[0][0] == "icacls" and "bob:F" in calls[0]


def test_acl_failures_never_raise(launcher, monkeypatch):
    monkeypatch.setenv("USERNAME", "bob")
    assert launcher.restrict_env_acl(Path("e"), run=lambda *a, **k: SimpleNamespace(returncode=5), is_windows=True) is False

    def boom(*a, **k):
        raise OSError("no icacls")

    assert launcher.restrict_env_acl(Path("e"), run=boom, is_windows=True) is False
    monkeypatch.delenv("USERNAME")
    assert launcher.restrict_env_acl(Path("e"), run=boom, is_windows=True) is False
