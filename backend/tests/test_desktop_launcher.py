"""Launcher helpers (audit #4, #6, #7): proxy-header trust, .env ACL, opt-in loopback bind."""

from __future__ import annotations

import importlib.util
import os
import sys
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


# ---- opt-in DPAPI key store (audit #6) ----
class FakeKs:
    """Reversible fake of DPAPI."""

    def __init__(self, bad_roundtrip=False, fail_unprotect=False):
        self.bad, self.fail = bad_roundtrip, fail_unprotect

    def protect(self, b):
        return b"ENC:" + b[::-1]

    def unprotect(self, b):
        if self.fail:
            raise OSError("wrong user")
        out = b[4:][::-1]
        return out + b"x" if self.bad else out


@pytest.fixture
def ks_env(launcher, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "DATA", tmp_path)
    monkeypatch.delenv("PAYTIENCE_KEYSTORE", raising=False)
    monkeypatch.delenv("PAYTIENCE_MASTER_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text("PAYTIENCE_MASTER_KEY=K123\nOTHER=1\nPAYTIENCE_KEYSTORE=dpapi\n", encoding="utf-8")
    yield env
    os.environ.pop("PAYTIENCE_MASTER_KEY", None)


def test_ks_migrates(launcher, ks_env, tmp_path):
    launcher.apply_keystore(ks_env, ks=FakeKs(), is_windows=True)
    assert ks_env.read_text() == "OTHER=1\nPAYTIENCE_KEYSTORE=dpapi\n"
    assert (tmp_path / "master.key.dpapi").read_bytes() == FakeKs().protect(b"K123")
    assert os.environ["PAYTIENCE_MASTER_KEY"] == "K123"


def test_ks_setting_from_environment_is_added(launcher, ks_env, monkeypatch):
    ks_env.write_text("PAYTIENCE_MASTER_KEY=K123\nOTHER=1\n", encoding="utf-8")
    monkeypatch.setenv("PAYTIENCE_KEYSTORE", "dpapi")
    launcher.apply_keystore(ks_env, ks=FakeKs(), is_windows=True)
    assert ks_env.read_text() == "OTHER=1\nPAYTIENCE_KEYSTORE=dpapi\n"


def test_ks_verify_mismatch_aborts(launcher, ks_env, tmp_path):
    before = ks_env.read_text()
    launcher.apply_keystore(ks_env, ks=FakeKs(bad_roundtrip=True), is_windows=True)
    assert ks_env.read_text() == before
    assert not (tmp_path / "master.key.dpapi").exists()


def test_ks_later_start_loads_blob(launcher, ks_env, tmp_path):
    ks_env.write_text("OTHER=1\nPAYTIENCE_KEYSTORE=dpapi\n", encoding="utf-8")
    (tmp_path / "master.key.dpapi").write_bytes(FakeKs().protect(b"K123"))
    launcher.apply_keystore(ks_env, ks=FakeKs(), is_windows=True)
    assert os.environ["PAYTIENCE_MASTER_KEY"] == "K123"
    assert ks_env.read_text() == "OTHER=1\nPAYTIENCE_KEYSTORE=dpapi\n"


def test_ks_unprotect_failure_stops_without_new_key(launcher, ks_env, tmp_path):
    ks_env.write_text("OTHER=1\nPAYTIENCE_KEYSTORE=dpapi\n", encoding="utf-8")
    (tmp_path / "master.key.dpapi").write_bytes(b"ENC:zzz")
    with pytest.raises(SystemExit):
        launcher.apply_keystore(ks_env, ks=FakeKs(fail_unprotect=True), is_windows=True)
    assert "PAYTIENCE_MASTER_KEY" not in os.environ
    assert "MASTER_KEY" not in ks_env.read_text()


def test_ks_interrupted_migration_finishes(launcher, ks_env, tmp_path):
    (tmp_path / "master.key.dpapi").write_bytes(b"ENC:stale")  # blob exists AND plaintext exists
    launcher.apply_keystore(ks_env, ks=FakeKs(), is_windows=True)
    assert "MASTER_KEY" not in ks_env.read_text()
    assert (tmp_path / "master.key.dpapi").read_bytes() == FakeKs().protect(b"K123")


def test_ks_unset_touches_nothing(launcher, ks_env, tmp_path):
    ks_env.write_text("PAYTIENCE_MASTER_KEY=K123\n", encoding="utf-8")
    launcher.apply_keystore(ks_env, ks=FakeKs(), is_windows=True)
    assert ks_env.read_text() == "PAYTIENCE_MASTER_KEY=K123\n"
    assert not (tmp_path / "master.key.dpapi").exists()


def test_ks_non_windows_noop(launcher, ks_env, tmp_path):
    before = ks_env.read_text()
    launcher.apply_keystore(ks_env, ks=FakeKs(), is_windows=False)
    assert ks_env.read_text() == before and not (tmp_path / "master.key.dpapi").exists()


def test_keystore_module_unavailable_off_windows():
    sys.path.insert(0, str(_P.parent))
    import keystore

    if os.name != "nt":
        with pytest.raises(keystore.KeystoreUnavailable):
            keystore.protect(b"x")


def test_fresh_env_gets_a_random_webhook_secret_and_a_master_key(launcher, monkeypatch, tmp_path):
    """Regression: the DPAPI change once dropped the f-prefix and wrote the literal "{secrets...}" as the secret."""
    monkeypatch.setattr(launcher, "DATA", tmp_path)
    monkeypatch.delenv("PAYTIENCE_KEYSTORE", raising=False)
    monkeypatch.setattr(launcher, "restrict_env_acl", lambda *a, **k: False)
    launcher.ensure_env()
    lines = dict(x.split("=", 1) for x in (tmp_path / ".env").read_text(encoding="utf-8").splitlines())
    assert "{" not in lines["PAYTIENCE_WEBHOOK_SECRET"] and len(lines["PAYTIENCE_WEBHOOK_SECRET"]) >= 40
    assert lines["PAYTIENCE_MASTER_KEY"] and lines["PAYTIENCE_COOKIE_SECURE"] == "false"


def test_supervise_restarts_crash_with_backoff_then_clean_exit(launcher, monkeypatch):
    monkeypatch.setattr(launcher, "publish_shutdown_token", lambda: None)
    runs, sleeps = [], []

    def run():
        runs.append(1)
        if len(runs) < 3:
            raise RuntimeError("crash")

    assert launcher.supervise(run, sleep=sleeps.append, monotonic=lambda: 0.0) == 2
    assert sleeps == [2, 5] and "after RuntimeError" in os.environ.pop(launcher.RESTART_NOTE_ENV)


def test_supervise_never_restarts_clean_or_systemexit(launcher):
    with pytest.raises(SystemExit):
        launcher.supervise(lambda: (_ for _ in ()).throw(SystemExit(1)), sleep=lambda s: None)
    assert launcher.supervise(lambda: None, sleep=lambda s: None) == 0


def test_supervise_gives_up_after_cap(launcher, monkeypatch):
    monkeypatch.setattr(launcher, "publish_shutdown_token", lambda: None)
    n = []

    def run():
        n.append(1)
        raise RuntimeError("x")

    with pytest.raises(RuntimeError):
        launcher.supervise(run, max_restarts=2, sleep=lambda s: None, monotonic=lambda: 0.0)
    assert len(n) == 3
    os.environ.pop(launcher.RESTART_NOTE_ENV, None)
