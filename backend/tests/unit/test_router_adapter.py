from datetime import UTC, datetime
from decimal import Decimal as D

import pytest

from app.clock import FixedClock
from app.execution.adapters.base import BracketAck, BracketRequest, BrokerAccount, BrokerError, Fill, PnlUpdate
from app.execution.adapters.router import LiveBlockedError, RoutingAdapter
from app.execution.adapters.sim import SimAdapter, SimInstrument

AT = datetime(2026, 11, 5, 15, 0, tzinfo=UTC)


class FakeLive:
    name = "crosstrade"
    capabilities = SimAdapter.capabilities

    def __init__(self):
        self.placed, self.flattened = [], []

    async def list_accounts(self):
        return [BrokerAccount("LUCID1", "LUCID1", D(25000)), BrokerAccount("OTHER", "OTHER", D(1))]

    async def get_positions(self, a):
        return []

    async def get_balance(self, a):
        return D(25000)

    async def place_bracket(self, a, req):
        self.placed.append(a)
        return BracketAck("1", "1", "3", "2")

    async def flatten(self, a, symbol=None):
        self.flattened.append(a)

    async def cancel_entry(self, a, bracket_id):
        self.cancelled = getattr(self, "cancelled", []) + [(a, bracket_id)]

    async def health(self):
        from app.execution.adapters.base import AdapterHealth

        return AdapterHealth(True, "ct")


def mk():
    sim = SimAdapter(FixedClock(AT), {"MNQ": SimInstrument(D("0.25"), D("0.50"), D(1))})
    sim.add_account("SIM-1", D(25000))
    r = RoutingAdapter(sim)
    live = FakeLive()
    ok = {"v": False}
    r.set_live(live, {"LUCID1"}, lambda: ok["v"])
    return r, live, ok


REQ = BracketRequest("c", "MNQ", "BUY", 1, D(19990), D(20020))


async def test_live_orders_blocked_until_checklist_green():
    r, live, ok = mk()
    with pytest.raises(LiveBlockedError):
        await r.place_bracket("LUCID1", REQ)
    assert live.placed == []
    ok["v"] = True
    await r.place_bracket("LUCID1", REQ)
    assert live.placed == ["LUCID1"]


async def test_protective_actions_never_blocked_and_unknown_rejected():
    r, live, _ = mk()
    await r.flatten("LUCID1")
    assert live.flattened == ["LUCID1"]
    with pytest.raises(BrokerError):
        await r.flatten("NOPE")


async def test_routing_pnl_fills_and_accounts():
    r, _, _ = mk()
    assert r.accounts == {"SIM-1", "LUCID1"} and r.name == "sim+crosstrade"
    assert {a.account_id for a in await r.list_accounts()} == {"SIM-1", "LUCID1"}
    with pytest.raises(BrokerError):
        r.open_pnl("LUCID1")  # no live P&L yet → never assume flat
    r.push_live_pnl(PnlUpdate("LUCID1", D(25010), D(-40), AT))
    assert r.open_pnl("LUCID1") == D(-40) and await r.get_balance("LUCID1") == D(25010)
    assert r.pnl_age("LUCID1", AT) == 0 and r.pnl_age("X", AT) is None
    f = Fill("LUCID1", "3", "1", "STOP", "MNQ", "SELL", 1, D(19990), AT)
    r.push_live_fill(f)
    assert r.drain_live() == [f] and r.drain_fills() == []
    assert (await r.health()).ok


async def test_no_live_is_plain_sim():
    sim = SimAdapter(FixedClock(AT), {})
    r = RoutingAdapter(sim)
    assert r.name == "sim" and r.capabilities == sim.capabilities and r.accounts == set()


async def test_pumps_survive_broker_errors():
    import asyncio

    r, live, _ = mk()
    calls = {"n": 0}

    async def bad_fills():
        calls["n"] += 1
        raise BrokerError("rate_limited")
        yield  # pragma: no cover

    async def pnl():
        yield PnlUpdate("LUCID1", D(25000), D(5), AT)
        raise BrokerError("down")

    live.stream_fills, live.stream_pnl = bad_fills, pnl
    r.retry_s = 0
    r.start()
    await asyncio.sleep(0.01)
    r.stop()
    assert calls["n"] > 1 and r.open_pnl("LUCID1") == D(5) and r.last_error


async def test_on_bar_fills_are_not_left_queued():
    sim = SimAdapter(FixedClock(AT), {"MNQ": SimInstrument(D("0.25"), D("0.50"), D(1))}, slippage_ticks=0)
    sim.add_account("S", D(25000))
    r = RoutingAdapter(sim)
    sim.on_bar("MNQ", D(20000), D(20000), D(20000), D(20000), AT)
    await r.place_bracket("S", REQ)
    entry = r.drain_fills()
    assert [f.role for f in entry] == ["ENTRY"]
    got = r.on_bar("MNQ", D(20000), D(20030), D(20000), D(20025), AT)
    assert [f.role for f in got] == ["TP"]
    assert r.drain_fills() == []  # each fill delivered exactly once


async def test_cancel_entry_is_routed_and_never_blocked():
    r, live, _ = mk()
    await r.cancel_entry("LUCID1", "b1")
    assert live.cancelled == [("LUCID1", "b1")]


async def test_stale_live_pnl_is_no_pnl_so_the_watchdog_blocks_entries():
    """Code review 2026-12-08 #2: the add-on pushes P&L every 5 s; a value older than pnl_max_age_s means the link or
    the broker connection is gone. It must read as 'no live P&L' (controller pauses NO_LIVE_PNL, never silent),
    not as a frozen equity the MLL / DLL / kill-switch monitor keeps trusting."""
    r, _, _ = mk()
    now = [1000.0]
    r._mono = lambda: now[0]
    r.push_live_pnl(PnlUpdate("LUCID1", D(25010), D(-40), AT))
    now[0] += r.pnl_max_age_s - 1
    assert r.open_pnl("LUCID1") == D(-40) and await r.get_balance("LUCID1") == D(25010)
    now[0] += 2
    with pytest.raises(BrokerError, match="old"):
        r.open_pnl("LUCID1")
    assert await r.get_balance("LUCID1") == D(25000)  # stale cache skipped: asks the broker itself
    r.push_live_pnl(PnlUpdate("LUCID1", D(25020), D(5), AT))  # fresh push → normal again
    assert r.open_pnl("LUCID1") == D(5)


async def test_fill_pump_survives_an_unexpected_error_and_reports_it():
    """Code review 2026-12-08 #12: only BrokerError was caught, so any other exception ended the pump task silently and
    live fills stopped being applied. Now it is reported (last_error) and the stream is opened again."""
    import asyncio

    sim = SimAdapter(FixedClock(AT), {"MNQ": SimInstrument(D("0.25"), D("0.50"), D(1))})
    r = RoutingAdapter(sim)
    r.retry_s = 0
    f = Fill("LUCID1", "3", "1", "STOP", "MNQ", "SELL", 1, D(19990), AT)
    calls = {"n": 0}

    class Flaky(FakeLive):
        async def stream_fills(self):
            calls["n"] += 1
            if calls["n"] == 1:
                raise KeyError("orderId")
            yield f
            await asyncio.sleep(3600)

    r.live, r.live_accounts = Flaky(), {"LUCID1"}
    task = asyncio.create_task(r._pump_fills())
    for _ in range(50):
        await asyncio.sleep(0)
        if r._live_fills:
            break
    task.cancel()
    assert r.drain_live() == [f] and "KeyError" in (r.last_error or "")
