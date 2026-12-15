"""D238: one-tap AnkhReflect install + self-test (fake installer speaking the STEP/RESULT contract)."""

from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

import pytest

import app.api.ankh_setup as ankh_setup
from app.crypto import Vault
from app.models import ApiCredential, AuditLog

DEV_PW = "test-dev-password-123"
FAKE = Path(__file__).resolve().parents[1] / "fixtures" / "fake_ankh_install.py"


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    import app.api.dev as dev

    monkeypatch.setattr(dev, "DEV_PASSWORD_HASH", dev._ph.hash(DEV_PW))
    monkeypatch.setattr(dev, "_limiter", dev.RateLimiter(5, 300))
    d = tmp_path / "addon" / "AnkhReflect"
    (d / "setup").mkdir(parents=True)
    shutil.copy(FAKE, d / "setup" / ankh_setup.SCRIPT_NAME)
    monkeypatch.setattr(ankh_setup, "addon_dir", lambda: d)
    monkeypatch.setattr(ankh_setup, "is_windows", lambda: True)
    monkeypatch.setenv("PAYTIENCE_MASTER_KEY", "must-not-leak")


def _mode(monkeypatch, mode: str) -> None:
    monkeypatch.setattr(ankh_setup, "INTERPRETER", [sys.executable, str(FAKE), mode])


def _unlock(authed) -> None:
    r = authed.post("/api/dev/ankhreflect/unlock", json={"password": DEV_PW})
    authed.headers["x-dev-token"] = r.json()["token"]


def _finish(authed, timeout: float = 15.0) -> dict:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        s = authed.get("/api/dev/ankhreflect/setup/status").json()
        if s["state"] != "running":
            return s
        time.sleep(0.05)
    raise AssertionError("setup did not finish")


def _secret(authed) -> str:
    st = authed.app.state
    with st.sessionmaker() as s:
        row = s.query(ApiCredential).filter_by(provider="ankhreflect").one()
        return Vault(st.settings.master_key.get_secret_value()).open(row.ciphertext)["token"]


def test_pass_generates_secret_and_audits(authed, monkeypatch):
    _mode(monkeypatch, "pass")
    _unlock(authed)
    assert authed.get("/api/dev/ankhreflect/setup/status").json()["state"] == "idle"
    assert authed.post("/api/dev/ankhreflect/setup").json() == {"started": True}
    s = _finish(authed)
    assert s["state"] == "pass" and s["result"] == "all good"
    assert [(x["n"], x["state"]) for x in s["steps"]] == [("1", "INFO"), ("2", "PASS")]
    assert len(_secret(authed)) == 48
    with authed.app.state.sessionmaker() as db:
        acts = {a.action for a in db.query(AuditLog).all()}
    assert {"dev.ankh_setup_started", "dev.ankh_setup_done"} <= acts


def test_existing_secret_kept_and_redacted(authed, monkeypatch):
    _mode(monkeypatch, "leak")
    _unlock(authed)
    st = authed.app.state
    with st.sessionmaker() as s:
        blob = Vault(st.settings.master_key.get_secret_value()).seal({"token": "k" * 40})
        s.add(ApiCredential(provider="ankhreflect", ciphertext=blob, status="saved", updated_at=st.clock.now()))
        s.commit()
    r = authed.post("/api/dev/ankhreflect/setup")
    assert "k" * 40 not in r.text
    s = _finish(authed)
    assert s["state"] == "pass"
    text = str(s)
    assert "k" * 40 not in text and "token=••••" in text
    assert _secret(authed) == "k" * 40


def test_fail_and_exit2(authed, monkeypatch):
    _unlock(authed)
    _mode(monkeypatch, "fail")
    authed.post("/api/dev/ankhreflect/setup")
    s = _finish(authed)
    assert s["state"] == "fail" and s["result"] == "self-test failed" and s["steps"][-1]["state"] == "FAIL"
    _mode(monkeypatch, "exit2")
    authed.post("/api/dev/ankhreflect/setup")
    s = _finish(authed)
    assert s["state"] == "fail" and "NinjaTrader 8 not found" in s["result"]


def test_double_start_409_and_timeout(authed, monkeypatch):
    _mode(monkeypatch, "sleep")
    monkeypatch.setattr(ankh_setup, "TIME_LIMIT_S", 1)
    _unlock(authed)
    assert authed.post("/api/dev/ankhreflect/setup").status_code == 200
    assert authed.post("/api/dev/ankhreflect/setup").status_code == 409
    s = _finish(authed)
    assert s["state"] == "fail" and "longer than" in s["result"]


def test_refusals(authed, monkeypatch):
    _mode(monkeypatch, "pass")
    assert authed.post("/api/dev/ankhreflect/setup").status_code == 403  # developer mode locked
    assert authed.get("/api/dev/ankhreflect/setup/status").status_code == 403
    _unlock(authed)
    monkeypatch.setattr(ankh_setup, "is_windows", lambda: False)
    r = authed.post("/api/dev/ankhreflect/setup")
    assert r.status_code == 400 and "Windows" in r.json()["detail"]
    monkeypatch.setattr(ankh_setup, "is_windows", lambda: True)
    monkeypatch.setattr(ankh_setup, "addon_dir", lambda: None)
    assert authed.post("/api/dev/ankhreflect/setup").status_code == 400
    del authed.headers["x-csrf-token"]
    assert authed.post("/api/dev/ankhreflect/setup").status_code == 403


def test_crosstrade_saved_refused(authed, monkeypatch):
    _mode(monkeypatch, "pass")
    _unlock(authed)
    st = authed.app.state
    with st.sessionmaker() as s:
        blob = Vault(st.settings.master_key.get_secret_value()).seal({"token": "c" * 40})
        s.add(ApiCredential(provider="crosstrade", ciphertext=blob, status="saved", updated_at=st.clock.now()))
        s.commit()
    r = authed.post("/api/dev/ankhreflect/setup")
    assert r.status_code == 400 and "CrossTrade" in r.json()["detail"]


def test_addon_dir_resolver(tmp_path, monkeypatch):
    monkeypatch.undo()
    (tmp_path / "addon" / "AnkhReflect" / "setup" / ankh_setup.SCRIPT_NAME).write_text("x")
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert ankh_setup.addon_dir() == tmp_path / "addon" / "AnkhReflect"
    assert ankh_setup.is_windows() is (sys.platform == "win32")


def test_copy_secret_only_after_finish(authed, monkeypatch):
    _mode(monkeypatch, "pass")
    assert authed.post("/api/dev/ankhreflect/setup/secret").status_code == 403
    _unlock(authed)
    assert authed.post("/api/dev/ankhreflect/setup/secret").status_code == 409
    authed.post("/api/dev/ankhreflect/setup")
    _finish(authed)
    r = authed.post("/api/dev/ankhreflect/setup/secret")
    assert r.status_code == 200 and r.json()["secret"] == _secret(authed)
    with authed.app.state.sessionmaker() as db:
        assert any(a.action == "dev.ankh_secret_copied" for a in db.query(AuditLog).all())


def test_cancel_stops_run_and_allows_restart(authed, monkeypatch):
    _mode(monkeypatch, "sleep")
    assert authed.post("/api/dev/ankhreflect/setup/cancel").status_code == 403  # developer mode locked
    _unlock(authed)
    assert authed.post("/api/dev/ankhreflect/setup/cancel").json() == {"cancelled": False}  # nothing running
    assert authed.post("/api/dev/ankhreflect/setup").status_code == 200
    assert authed.post("/api/dev/ankhreflect/setup/cancel").json() == {"cancelled": True}
    s = _finish(authed, timeout=5.0)  # the fake installer sleeps 30 s: finishing in time proves it was stopped
    assert s["state"] == "fail" and "cancelled" in s["result"]
    with authed.app.state.sessionmaker() as db:
        assert any(a.action == "dev.ankh_setup_cancelled" for a in db.query(AuditLog).all())
    _mode(monkeypatch, "pass")
    assert authed.post("/api/dev/ankhreflect/setup").status_code == 200  # can start again without a restart
    assert _finish(authed)["state"] == "pass"


def test_setup_runs_outside_the_app_folder(authed, monkeypatch):
    """2026-12-15: the script (and NinjaTrader it starts) must not inherit the app's cwd inside _internal, or the
    folder stays locked and every app update rolls back."""
    import tempfile

    _mode(monkeypatch, "pass")
    seen: list[object] = []
    real = ankh_setup.subprocess.Popen

    def spy(*a, **k):
        seen.append(k.get("cwd"))
        return real(*a, **k)

    monkeypatch.setattr(ankh_setup.subprocess, "Popen", spy)
    _unlock(authed)
    assert authed.post("/api/dev/ankhreflect/setup").json() == {"started": True}
    assert _finish(authed)["state"] == "pass"
    assert seen == [tempfile.gettempdir()]
