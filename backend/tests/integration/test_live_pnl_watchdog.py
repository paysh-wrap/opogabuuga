"""Missing / stale live P&L (D232, user 2026-12-10). A short blip blocks entries but does not pause; 60 s without P&L
pauses the account (fail closed); when P&L is back AND broker positions match ours, that pause lifts itself. Every other
pause still needs the owner. The outage is announced once, not every 5 s watchdog tick."""

import asyncio
from datetime import timedelta
from decimal import Decimal as D

import pytest

from app.execution.adapters.base import BrokerError, PnlUpdate, Position
from app.models import Account
from tests.integration.test_restart_recovery import FakeLive, make_live_row


class FakeLiveBal(FakeLive):
    async def get_balance(self, acct):
        if self.fail:
            raise BrokerError("ankhreflect: timeout on snapshot")
        return D(25000)


def _tick(ctl) -> None:
    async def go() -> None:
        async with ctl.lock:
            with ctl.sessionmaker() as s:
                await ctl._monitor(s)
                ctl._commit(s)

    asyncio.run(go())


@pytest.fixture
def live(authed, clock):
    """An armed LIVE account, flat at the broker."""
    aid, _, _ = make_live_row(authed, clock)
    with authed.app.state.sessionmaker() as s:
        a = s.get(Account, aid)
        a.armed, a.paused_reason = True, None
        s.commit()
    ctl = authed.app.state.controller
    fake = FakeLiveBal()
    ctl.adapter.set_live(fake, {"LIVE1"}, lambda: True)

    class Live:
        def down(self, seconds=0):
            fake.fail = True
            ctl.adapter._live_pnl.clear()
            _tick(ctl)
            if seconds:
                clock.advance(timedelta(seconds=seconds))
                _tick(ctl)

        def up(self):
            fake.fail = False
            ctl.adapter.push_live_pnl(PnlUpdate("LIVE1", D(25000), D(0), clock.now()))
            _tick(ctl)

        def state(self):
            with authed.app.state.sessionmaker() as s:
                a = s.get(Account, aid)
                return a.paused_reason, a.armed

        def titles(self):
            return [n["title"] for n in ctl.notices]

    h = Live()
    h.ctl, h.fake, h.aid, h.api = ctl, fake, aid, authed
    return h


def test_short_blip_does_not_pause(live):
    live.down(seconds=59)
    assert live.state() == (None, True)
    live.up()
    assert live.state() == (None, True)
    assert live.titles().count("No live P&L") == 1
    assert "Account paused" not in live.titles()


def test_two_short_blips_do_not_add_up(live):
    live.down(seconds=40)
    live.up()
    live.down(seconds=40)
    assert live.state() == (None, True)


def test_sixty_seconds_without_pnl_pauses_and_notifies_once(live):
    live.down(seconds=60)
    _tick(live.ctl)
    assert live.state() == ("NO_LIVE_PNL", False)
    assert live.titles().count("No live P&L") == 1
    assert live.titles().count("Account paused") == 1


def test_pnl_back_with_matching_positions_resumes_by_itself(live):
    live.down(seconds=60)
    live.up()
    assert live.state() == (None, True)
    assert live.titles().count("Account resumed") == 1


def test_no_resume_while_positions_do_not_match(live):
    live.down(seconds=60)
    live.fake.positions = [Position("LIVE1", "MNQ", 2, D(20000))]  # the broker holds something we do not manage
    live.up()
    assert live.state() == ("NO_LIVE_PNL", False)
    assert "Account resumed" not in live.titles()
    live.fake.positions = []
    live.up()
    assert live.state() == (None, True)


def test_account_that_was_not_armed_is_not_armed_by_the_resume(live):
    with live.api.app.state.sessionmaker() as s:
        s.get(Account, live.aid).armed = False
        s.commit()
    live.down(seconds=60)
    live.up()
    assert live.state() == (None, False)


@pytest.mark.parametrize("reason", ["KILL_SWITCH", "MLL_BREACH", "POSITION_MISMATCH", "FLATTEN_FAILED"])
def test_a_stronger_pause_never_lifts_itself(live, reason):
    live.down(seconds=60)
    with live.api.app.state.sessionmaker() as s:
        s.get(Account, live.aid).paused_reason = reason
        s.commit()
    live.up()
    assert live.state() == (reason, False)


def test_owner_disarming_during_the_outage_stays_disarmed(live):
    live.down(seconds=60)
    r = live.api.patch(f"/api/accounts/{live.aid}", json={"armed": False})
    assert r.status_code == 200, r.text
    live.up()
    assert live.state() == ("NO_LIVE_PNL", False)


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
