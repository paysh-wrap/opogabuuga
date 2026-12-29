"""Task 6 (licensing plan): license CLI — keypair / issue / revoke / list / dev-hash."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.cli import main
from app.clock import SystemClock
from app.db import Base, make_engine, make_sessionmaker
from app.license_service import check_license
from app.licensing import generate_keypair
from app.settings import get_settings


@pytest.fixture
def tmp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    url = f"sqlite:///{tmp_path / 'cli.db'}"
    monkeypatch.setenv("PAYTIENCE_DATABASE_URL", url)
    get_settings.cache_clear()
    yield url
    get_settings.cache_clear()


def _open(url: str):  # type: ignore[no-untyped-def]
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    return make_sessionmaker(engine)()


def _last_line(capsys: pytest.CaptureFixture[str]) -> str:
    return capsys.readouterr().out.strip().splitlines()[-1]


def test_keypair_prints_both(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["license-keypair"]) == 0
    out = capsys.readouterr().out
    assert "PAYTIENCE_LICENSE_PRIVATE_KEY=" in out
    assert "PAYTIENCE_LICENSE_PUBLIC_KEY=" in out


def test_issue_records_and_verifies(
    tmp_db: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    priv, pub = generate_keypair()
    monkeypatch.setenv("PAYTIENCE_LICENSE_PRIVATE_KEY", priv)
    assert main(["license-issue", "alice", "--tier", "lesser", "--days", "30"]) == 0
    token = _last_line(capsys)
    with _open(tmp_db) as s:
        res = check_license(s, pub, token, SystemClock())
        assert res.ok is True and res.tier == "lesser"


def test_issue_requires_private_key(tmp_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PAYTIENCE_LICENSE_PRIVATE_KEY", raising=False)
    assert main(["license-issue", "bob"]) == 1


def test_issue_then_revoke(tmp_db: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    priv, pub = generate_keypair()
    monkeypatch.setenv("PAYTIENCE_LICENSE_PRIVATE_KEY", priv)
    main(["license-issue", "carol", "--tier", "lesser"])
    token = _last_line(capsys)
    main(["license-list"])
    key_id = capsys.readouterr().out.strip().split()[0]
    assert main(["license-revoke", key_id]) == 0
    with _open(tmp_db) as s:
        assert check_license(s, pub, token, SystemClock()).reason == "REVOKED"


def test_revoke_unknown_key(tmp_db: str) -> None:
    assert main(["license-revoke", "deadbeef"]) == 1


def test_dev_hash_prints_argon2(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAYTIENCE_ADMIN_PASSWORD", "a-developer-password-123")
    assert main(["dev-hash"]) == 0
    assert _last_line(capsys).startswith("$argon2id$")


def test_issue_rejects_bad_days(tmp_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    priv, _ = generate_keypair()
    monkeypatch.setenv("PAYTIENCE_LICENSE_PRIVATE_KEY", priv)
    assert main(["license-issue", "alice", "--days", "0"]) == 2
    assert main(["license-issue", "alice", "--days", "notanumber"]) == 2
