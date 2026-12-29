"""Fixes from the Opus overseer review of the speed release (R1, R2, R6)."""

import httpx
import pytest

from app.api.webhook import stale_at_execute


class _Clock:
    def __init__(self, t):
        self.t = t

    def now(self):
        from datetime import UTC, datetime

        return datetime.fromtimestamp(self.t, tz=UTC)


class _Cfg:
    heartbeat_max_age_s = 30
    event_max_age_s = 90


class _Rules:
    class rules:
        webhook = _Cfg


class _St:
    def __init__(self, now):
        self.clock = _Clock(now)
        self.rules = _Rules


def test_stale_at_execute_uses_the_existing_limits():
    st = _St(1000.0)
    assert stale_at_execute(st, 1000_000 - 29_000, "HEARTBEAT") is None  # 29 s old, limit 30
    assert stale_at_execute(st, 1000_000 - 31_000, "HEARTBEAT") == 31  # too old for a heartbeat
    assert stale_at_execute(st, 1000_000 - 31_000, "ORDER_FLOW") is None  # events allow 90 s
    assert stale_at_execute(st, None, "HEARTBEAT") is None  # replay / no bar time: unchanged


def test_db_lock_wait_is_short_for_the_event_loop(tmp_path):
    from sqlalchemy import text

    from app.db import make_engine

    eng = make_engine(f"sqlite:///{tmp_path / 'x.db'}")
    with eng.connect() as c:
        assert c.execute(text("PRAGMA busy_timeout")).scalar() == 3000


async def test_mutation_read_error_is_unconfirmed_but_connect_error_is_known_not_sent():
    from app.execution.adapters.base import BrokerError
    from app.execution.adapters.crosstrade import CrossTradeAdapter, UnconfirmedError

    def handler(req):
        raise httpx.ReadError("reset after send")

    def handler_connect(req):
        raise httpx.ConnectError("no route")

    for h, exc in ((handler, UnconfirmedError), (handler_connect, BrokerError)):
        http = httpx.AsyncClient(transport=httpx.MockTransport(h))
        a = CrossTradeAdapter("k", http, {})
        with pytest.raises(exc):
            await a._req("POST", "/x", {}, mutation=True)
