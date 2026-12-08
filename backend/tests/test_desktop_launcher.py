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


def test_acl_windows_grants_first_then_removes_inheritance(launcher, monkeypatch, tmp_path):
    monkeypatch.setenv("USERNAME", "bob")
    monkeypatch.setenv("USERDOMAIN", "PC")
    env = tmp_path / ".env"
    env.write_text("K=1")
    calls = []

    def run(cmd, **k):
        calls.append(cmd)
        return SimpleNamespace(returncode=0)

    assert launcher.restrict_env_acl(env, run=run, is_windows=True) is True
    assert [c[2:] for c in calls] == [["/grant:r", "PC\\bob:F"], ["/inheritance:r"]]
    assert all(c[:2] == ["icacls", str(env)] for c in calls)


def test_acl_failed_grant_keeps_inheritance(launcher, monkeypatch, tmp_path):
    monkeypatch.setenv("USERNAME", "bob")
    calls = []

    def run(cmd, **k):
        calls.append(cmd)
        return SimpleNamespace(returncode=1332)  # no mapping between account names and security IDs

    assert launcher.restrict_env_acl(tmp_path / ".env", run=run, is_windows=True) is False
    assert len(calls) == 1 and calls[0][2] == "/grant:r"


def test_acl_unreadable_after_restrict_is_reset(launcher, monkeypatch, tmp_path):
    monkeypatch.setenv("USERNAME", "bob")
    calls = []

    def run(cmd, **k):
        calls.append(cmd[2])
        return SimpleNamespace(returncode=0)

    missing = tmp_path / "gone" / ".env"  # read fails like an ACL that locked the user out
    assert launcher.restrict_env_acl(missing, run=run, is_windows=True) is False
    assert calls == ["/grant:r", "/inheritance:r", "/reset"]


def test_acl_failures_never_raise(launcher, monkeypatch):
    monkeypatch.setenv("USERNAME", "bob")
    fail = SimpleNamespace(returncode=5)
    assert launcher.restrict_env_acl(Path("e"), run=lambda *a, **k: fail, is_windows=True) is False

    def boom(*a, **k):
        raise OSError("no icacls")

    assert launcher.restrict_env_acl(Path("e"), run=boom, is_windows=True) is False
    monkeypatch.delenv("USERNAME")
    assert launcher.restrict_env_acl(Path("e"), run=boom, is_windows=True) is False
