"""Connection review speed-ups: event-driven live fills, one snapshot per open_positions call, polled stop check."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from decimal import Decimal as D
from types import SimpleNamespace
from typing import Any

from app.automation.controller import Controller
from app.clock import FixedClock
from app.execution.adapters.ankhreflect import AnkhLink, AnkhReflectAdapter
from app.execution.adapters.base import Fill
from app.execution.adapters.router import RoutingAdapter
from app.execution.adapters.sim import SimAdapter

TV = {"MNQ": "MNQ1!"}
AT = datetime(2026, 11, 5, 15, 0, tzinfo=UTC)
ACCTS = [f"SIM{i}" for i in range(5)]


class Addon:
    """Fake add-on: counts snapshot calls; `positions` maps account → netPos; `stop` is S1's stop price."""

    def __init__(self, link: AnkhLink) -> None:
        self.link, self.snaps, self.positions, self.stop = link, 0, {a: 0 for a in ACCTS}, "19900"
        self.on_snapshot: Any = None

    def snapshot(self) -> dict[str, Any]:
        self.snaps += 1
        if self.on_snapshot:
            self.on_snapshot(self)
        return {
            "accounts": [
                {
                    "name": a,
                    "netLiq": "25000",
                    "openPnl": "0",
                    "positions": [{"symbol": "MNQ", "netPos": n, "netPrice": "20000"}],
                    "workingOrders": [
                        {
                            "orderId": "S1",
                            "symbol": "MNQ",
                            "action": "Sell",
                            "qty": 1,
                            "orderType": "Stop",
                            "stopPrice": self.stop,
                        }
                    ],
                }
                for a, n in self.positions.items()
            ]
        }

    async def send(self, text: str) -> None:
        msg = json.loads(text)
        res = self.snapshot() if msg["op"] == "snapshot" else {}
        frame = json.dumps({"type": "reply", "id": msg["id"], "ok": True, "result": res})
        asyncio.get_running_loop().call_soon(self.link.on_frame, frame)


def _rig(**kw: Any) -> tuple[RoutingAdapter, AnkhReflectAdapter, Addon]:
    link = AnkhLink(call_timeout_s=1)
    addon = Addon(link)
    assert link.attach(addon.send, "0.1", ACCTS)
    ad = AnkhReflectAdapter(link, TV, contract_for=lambda s: f"{s}Z6", **kw)
    router = RoutingAdapter(SimAdapter(FixedClock(AT), {}))
    router.set_live(ad, set(ACCTS), lambda: True)
    return router, ad, addon


class _S:
    def execute(self, _q: Any) -> Any:
        rows = [SimpleNamespace(broker_account_id=a) for a in ACCTS]
        return SimpleNamespace(scalars=lambda: rows)


def test_one_snapshot_per_open_positions_call_5_not_25():
    router, _, addon = _rig()
    ctl = SimpleNamespace(adapter=router)

    async def go() -> None:
        for _ in ACCTS:  # one hedge-lock pass per account, as _one() does
            await Controller.open_positions(ctl, _S())  # type: ignore[arg-type]

    asyncio.run(go())
    assert addon.snaps == 5


def test_hedge_lock_still_sees_a_position_that_appears_between_accounts():
    router, _, addon = _rig()
    ctl = SimpleNamespace(adapter=router)

    async def go() -> list[list[Any]]:
        seen = [await Controller.open_positions(ctl, _S())]  # type: ignore[arg-type]
        addon.positions["SIM3"] = -1  # an opposite position appears before the next account's check
        seen.append(await Controller.open_positions(ctl, _S()))  # type: ignore[arg-type]
        return seen

    first, second = asyncio.run(go())
    assert first == []
    assert [(p.account, p.direction) for p in second] == [("SIM3", "SHORT")]


def test_without_a_memo_block_every_read_is_fresh():
    _, ad, addon = _rig()

    async def go() -> None:
        await ad.get_positions("SIM0")
        await ad.get_positions("SIM1")

    asyncio.run(go())
    assert addon.snaps == 2


def test_modify_stop_accepts_as_soon_as_the_read_back_shows_it():
    _, ad, addon = _rig(verify_delay_s=1.0, verify_poll_s=0.05)
    addon.on_snapshot = lambda a: setattr(a, "stop", "19950") if a.snaps >= 2 else None

    t0 = time.monotonic()
    assert asyncio.run(ad.modify_stop("SIM0", "S1", D("19950"))) is True
    assert time.monotonic() - t0 < 0.5


def test_modify_stop_fails_after_the_limit_if_never_shown():
    _, ad, addon = _rig(verify_delay_s=0.3, verify_poll_s=0.05)
    t0 = time.monotonic()
    assert asyncio.run(ad.modify_stop("SIM0", "S1", D("19950"))) is False
    assert 0.25 <= time.monotonic() - t0 < 1.0
    assert addon.snaps >= 3  # polled, not one fixed sleep


def test_pushed_fill_wakes_the_fill_loop_well_under_the_2s_poll():
    router = RoutingAdapter(SimAdapter(FixedClock(AT), {}))
    f = Fill("SIM0", "X1", None, "ENTRY", "MNQ", "BUY", 1, D("20000"), AT)

    async def go() -> tuple[bool, float, list[Fill]]:
        asyncio.get_running_loop().call_later(0.05, router.push_live_fill, f)
        t0 = time.monotonic()
        woke = await router.wait_fill(2)
        return woke, time.monotonic() - t0, router.drain_live()

    woke, dt, fills = asyncio.run(go())
    assert woke and dt < 0.5 and fills == [f]


def test_early_fill_is_not_lost_and_backstop_times_out():
    router = RoutingAdapter(SimAdapter(FixedClock(AT), {}))
    f = Fill("SIM0", "X1", None, "ENTRY", "MNQ", "BUY", 1, D("20000"), AT)
    router.push_live_fill(f)  # arrives before anyone waits

    async def go() -> tuple[bool, bool]:
        first = await router.wait_fill(2)  # event already set → returns at once
        second = await router.wait_fill(0.05)  # nothing new → backstop timeout
        return first, second

    assert asyncio.run(go()) == (True, False)
    assert router.drain_live() == [f]
