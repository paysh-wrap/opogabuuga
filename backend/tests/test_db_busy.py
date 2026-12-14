"""SQLite busy-wait: a second writer waits for the lock instead of failing at once (connection-reliability, D235)."""

import threading
import time

from sqlalchemy import text

from app.db import make_engine


def test_pragmas_and_wait_for_lock(tmp_path):
    eng = make_engine(f"sqlite:///{tmp_path / 't.db'}")
    with eng.connect() as c:
        assert c.execute(text("PRAGMA busy_timeout")).scalar() == 30000
        assert c.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert c.execute(text("PRAGMA foreign_keys")).scalar() == 1
        c.execute(text("CREATE TABLE t (x INTEGER)"))
        c.commit()
    holder = eng.connect()
    holder.execute(text("BEGIN IMMEDIATE"))
    holder.execute(text("INSERT INTO t VALUES (1)"))
    release_after = 1.0
    threading.Timer(release_after, holder.commit).start()
    t0 = time.monotonic()
    with eng.connect() as w:  # would raise "database is locked" after the old 5 s default only if it waited too long
        w.execute(text("INSERT INTO t VALUES (2)"))
        w.commit()
    waited = time.monotonic() - t0
    assert release_after * 0.8 <= waited < 10
    with eng.connect() as c:
        assert c.execute(text("SELECT count(*) FROM t")).scalar() == 2
    holder.close()
    eng.dispose()
