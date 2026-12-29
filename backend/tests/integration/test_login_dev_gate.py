"""A5: when require_dev_login is on, the login screen's developer password is required for EVERY login.

A stolen build is useless without it — no session is issued. The gate is checked before the username so usernames
can't be probed. Default-off in tests (conftest); this module turns it on with a known hash.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api import dev
from app.auth import create_user
from app.clock import FixedClock
from app.crypto import new_master_key
from app.main import create_app
from app.settings import REPO_ROOT, Settings

PASSWORD = "correct-horse-battery"
DEV_PW = "dev-pw-known-for-tests"
RULES_PATH = REPO_ROOT / "config" / "rules" / "lucid_daily_25k.yaml"


@pytest.fixture
def gate_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr(dev, "DEV_PASSWORD_HASH", dev._ph.hash(DEV_PW))
    monkeypatch.setattr(dev, "_limiter", dev.RateLimiter(5, 300))
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'g.db'}",
        master_key=SecretStr(new_master_key()),
        webhook_secret=SecretStr("wh-secret-0123456789abcdef"),
        rules_path=RULES_PATH,
        web_dist=tmp_path / "no-dist",
        ta_python=str(tmp_path / "missing-python"),
        scheduler_enabled=False,
        require_dev_login=True,
    )
    app = create_app(settings, FixedClock(datetime(2026, 11, 5, 15, 0, tzinfo=UTC)))
    with TestClient(app) as c:
        app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})))
        with app.state.sessionmaker() as s:
            create_user(s, "admin", PASSWORD)
            s.commit()
        yield c


def test_no_dev_password_no_entry(gate_client: TestClient) -> None:
    r = gate_client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD})
    assert r.status_code == 403 and "developer password" in r.text
    # even correct credentials do not issue a session cookie without the developer password
    assert "pt_session" not in r.cookies


def test_wrong_dev_password_no_entry(gate_client: TestClient) -> None:
    r = gate_client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD, "dev_password": "nope"})
    assert r.status_code == 403


def test_correct_dev_password_plus_credentials_lets_in(gate_client: TestClient) -> None:
    r = gate_client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD, "dev_password": DEV_PW})
    assert r.status_code == 200, r.text
    assert r.json()["username"] == "admin"


def test_dev_password_checked_before_username(gate_client: TestClient) -> None:
    # wrong username but also wrong dev password -> 403 (dev gate first), so usernames can't be enumerated
    r = gate_client.post("/api/auth/login", json={"username": "ghost", "password": "x", "dev_password": "wrong"})
    assert r.status_code == 403
