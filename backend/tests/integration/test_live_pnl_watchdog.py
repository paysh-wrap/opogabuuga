"""Code review 2026-12-08 #2 + noise audit: missing / stale live P&L pauses the account (fail closed) and says so ONCE
per outage, not every 5 s watchdog tick; recovery is announced (the pause itself stays until the owner resumes)."""

import asyncio
from decimal import Decimal as D

from app.execution.adapters.base import PnlUpdate
from app.models import Account
from tests.integration.test_restart_recovery import FakeLive, make_live_row


class FakeLiveBal(FakeLive):
    async def get_balance(self, acct):
        return D(25000)


def _tick(ctl) -> None:
    async def go() -> None:
        async with ctl.lock:
            with ctl.sessionmaker() as s:
                await ctl._monitor(s)
                ctl._commit(s)

    asyncio.run(go())


def test_no_live_pnl_pauses_and_notifies_once_then_announces_recovery(authed, clock):
    aid, _, _ = make_live_row(authed, clock)
    ctl = authed.app.state.controller
    ctl.adapter.set_live(FakeLiveBal(), {"LIVE1"}, lambda: True)
    for _ in range(3):
        _tick(ctl)
    titles = [n["title"] for n in ctl.notices]
    assert titles.count("No live P&L") == 1
    with authed.app.state.sessionmaker() as s:
        assert s.get(Account, aid).paused_reason == "NO_LIVE_PNL"  # unchanged: blocked, never silent
    ctl.adapter.push_live_pnl(PnlUpdate("LIVE1", D(25000), D(0), clock.now()))
    _tick(ctl)
    assert [n["title"] for n in ctl.notices].count("Live P&L back") == 1
    with authed.app.state.sessionmaker() as s:
        assert s.get(Account, aid).paused_reason == "NO_LIVE_PNL"  # a pause never auto-resumes
