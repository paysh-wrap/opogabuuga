"""D239: the client app's 127.0.0.1-only add-on setup helper (desktop/ankh_helper.py)."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import ModuleType

import pytest

from app.settings import REPO_ROOT

FAKE = Path(__file__).resolve().parent / "fixtures" / "fake_ankh_install.py"
ORIGIN = "https://paytience.example.com"
WS = "wss://paytience.example.com/api/ankh/ws"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ankh_helper", REPO_ROOT / "desktop" / "ankh_helper.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def helper(tmp_path, monkeypatch):
    mod = _load()
    (tmp_path / "addon" / "AnkhReflect" / "setup").mkdir(parents=True)
    shutil.copy(FAKE, tmp_path / "addon" / "AnkhReflect" / "setup" / mod.SCRIPT_NAME)
    monkeypatch.setattr(mod, "is_windows", lambda: True)
    h = mod.Helper(ORIGIN, tmp_path)
    port = h.start()
    yield mod, h, port
    assert h.httpd is not None
    h.httpd.shutdown()


def _req(port, path, token, body=None, origin=ORIGIN):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method="POST" if data else "GET")
    r.add_header("Origin", origin)
    r.add_header("X-Helper-Token", token)
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, json.loads(resp.read()), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read()), dict(e.headers)


def _done(port, token):
    end = time.monotonic() + 10
    while time.monotonic() < end:
        _, s, _ = _req(port, "/status", token)
        if s["state"] != "running":
            return s
        time.sleep(0.05)
    raise AssertionError("not finished")


def test_pass_redacts_and_cors_pinned(helper, monkeypatch):
    mod, h, port = helper
    secret = "q" * 48
    monkeypatch.setattr(mod, "INTERPRETER", [sys.executable, str(FAKE), "leak"])
    code, _body, headers = _req(port, "/setup", h.token, {"secret": secret, "server_url": WS})
    assert code == 200 and headers.get("Access-Control-Allow-Origin") == ORIGIN
    s = _done(port, h.token)
    assert s["state"] == "pass" and secret not in json.dumps(s) and "token=••••" in json.dumps(s, ensure_ascii=False)


def test_fail_exit2_and_refusals(helper, monkeypatch):
    mod, h, port = helper
    assert _req(port, "/status", "wrong")[0] == 403
    assert _req(port, "/status", h.token, origin="https://evil.example")[0] == 403
    assert _req(port, "/setup", h.token, {"secret": "q" * 48, "server_url": "wss://evil.example/api/ankh/ws"})[0] == 400
    assert _req(port, "/setup", h.token, {"secret": "short", "server_url": WS})[0] == 400
    monkeypatch.setattr(mod, "INTERPRETER", [sys.executable, str(FAKE), "exit2"])
    _req(port, "/setup", h.token, {"secret": "q" * 48, "server_url": WS})
    assert "NinjaTrader 8 not found" in _done(port, h.token)["result"]
    monkeypatch.setattr(mod, "INTERPRETER", [sys.executable, str(FAKE), "sleep"])
    monkeypatch.setattr(mod, "TIME_LIMIT_S", 1)
    assert _req(port, "/setup", h.token, {"secret": "q" * 48, "server_url": WS})[0] == 200
    assert _req(port, "/setup", h.token, {"secret": "q" * 48, "server_url": WS})[0] == 409
    assert "longer than" in _done(port, h.token)["result"]
    monkeypatch.setattr(mod, "is_windows", lambda: False)
    assert _req(port, "/setup", h.token, {"secret": "q" * 48, "server_url": WS})[0] == 400


def test_open_url_fragment():
    spec = importlib.util.spec_from_file_location("pc", REPO_ROOT / "desktop" / "paytience_client.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.open_url("https://x.example/", 5123, "tok") == "https://x.example/#ankh=5123.tok"
