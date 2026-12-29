"""Task 3 (licensing plan): licenses table model + migration."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Base, make_engine, make_sessionmaker
from app.models import License


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    engine = make_engine(f"sqlite:///{tmp_path / 'lic.db'}")
    Base.metadata.create_all(engine)
    with make_sessionmaker(engine)() as s:
        yield s
    engine.dispose()


def test_license_row_persists_with_defaults(session: Session) -> None:
    session.add(
        License(
            key_id="k1", subject="alice", tier="lesser", issued_at=datetime(2026, 1, 1, tzinfo=UTC), expires_at=None
        )
    )
    session.commit()
    row = session.execute(select(License).where(License.key_id == "k1")).scalar_one()
    assert row.revoked is False
    assert row.revoked_at is None
    assert row.active_token_hash is None
    assert row.note == ""


def test_key_id_is_unique(session: Session) -> None:
    for _ in range(2):
        session.add(License(key_id="dup", subject="x", tier="lesser", issued_at=datetime(2026, 1, 1, tzinfo=UTC)))
    with pytest.raises(Exception):  # IntegrityError on the unique key_id
        session.commit()
