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


def test_live_exit_fill_without_commission_gets_the_plan_fee(authed, clock):
    """Code review 2026-12-08 #9: AnkhReflect executions carry no commission, so booked P&L (day profit, DLL room,
    consistency) was overstated. A live exit fill with fee 0 gets the plan's round-trip fee_rt × qty (the simulator's
    convention); entry fills and fills that already carry a fee are unchanged."""
    from datetime import UTC, datetime

    from app.execution.adapters.base import Fill

    aid, _, _ = make_live_row(authed, clock)
    ctl = authed.app.state.controller
    ctl.adapter.set_live(FakeLiveBal(), {"LIVE1"}, lambda: True)
    at = datetime(2026, 12, 8, 15, tzinfo=UTC)
    with authed.app.state.sessionmaker() as s:
        rt = ctl.rules.rules_for(s.get(Account, aid)).instruments["MNQ"].fee_rt
        stop = ctl._with_fee(s, Fill("LIVE1", "S1", "B1", "STOP", "MNQ", "SELL", 3, D(100), at))
        flat = ctl._with_fee(s, Fill("LIVE1", "F1", None, "EXTERNAL", "MNQ", "SELL", 2, D(100), at))
        entry = ctl._with_fee(s, Fill("LIVE1", "E1", "B1", "ENTRY", "MNQ", "BUY", 3, D(100), at))
        paid = ctl._with_fee(s, Fill("LIVE1", "T1", "B1", "TP", "MNQ", "SELL", 3, D(100), at, D("2.22")))
        paper = ctl._with_fee(s, Fill("SIM-X", "S2", "B2", "STOP", "MNQ", "SELL", 3, D(100), at))
    assert rt > 0
    assert stop.fee == rt * 3 and flat.fee == rt * 2 and entry.fee == 0 and paid.fee == D("2.22")
    assert paper.fee == 0  # the simulator books its own fee: never a second one

    seen = []

    async def capture(f):
        seen.append(f)
        return []

    ctl.om.on_fill = capture
    ctl.adapter.push_live_fill(Fill("LIVE1", "S1", "B1", "STOP", "MNQ", "SELL", 1, D(100), at))
    asyncio.run(ctl.process_live_fills())
    assert [f.fee for f in seen] == [rt]
    # a live fill drained by the heartbeat-bar path (not the live pump) gets the same fee
    ctl.adapter.push_live_fill(Fill("LIVE1", "T2", "B1", "TP", "MNQ", "SELL", 2, D(100), at))
    asyncio.run(ctl.on_bar("MNQ", D(100), D(100), D(100), D(100), at))
    assert [f.fee for f in seen if f.account_id == "LIVE1"] == [rt, rt * 2]
