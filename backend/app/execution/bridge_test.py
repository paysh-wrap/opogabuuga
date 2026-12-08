"""D197 (user 2026-12-07): Paytience-driven AnkhReflect bridge test.

Drives the REAL AnkhReflectAdapter over the REAL relay to the NinjaTrader add-on, on a NinjaTrader SIM / Playback
account only (never a Lucid account: refused before anything is sent). It proves the server → add-on → NinjaTrader
path that the add-on's own self-test cannot: contract mapping, command frames, replies, snapshot read-back, the
D196 add-on flag. Any failed step flattens the test account. Developer-only (dev password unlock).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from decimal import Decimal

from app.execution.adapters.base import BracketRequest, BrokerError, Order, Position

TEST_SYMBOL = "MNQ"


def account_allowed(name: str) -> bool:
    """NinjaTrader simulation accounts only: Sim101, Sim102, ... or Playback101. Never anything else."""
    return bool(name) and (name.lower().startswith("sim") or name.lower() == "playback101")


@dataclass
class BridgeTestResult:
    account: str
    passed: bool = False
    steps: list[str] = field(default_factory=list)


class _Fail(Exception):
    pass


async def run_bridge_test(
    adapter: object,
    account: str,
    ref_price: Decimal,
    tick: Decimal = Decimal("0.25"),
    wait_s: float = 10.0,
    poll_s: float = 0.25,
    stamp: str = "BT",
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> BridgeTestResult:
    """adapter: an AnkhReflectAdapter (or a fake with the same methods). Returns PASS/FAIL per step."""
    r = BridgeTestResult(account)
    ad = adapter  # BrokerAdapter-shaped
    n = 0

    def ok(what: str) -> None:
        nonlocal n
        n += 1
        r.steps.append(f"PASS {n}. {what}")

    def rnd(p: Decimal) -> Decimal:
        return (p / tick).to_integral_value() * tick

    async def snap() -> tuple[list[Position], list[Order]]:
        return await ad.get_positions(account), await ad.get_orders(account)  # type: ignore[attr-defined]

    def net(pos: list[Position]) -> int:
        return sum(p.qty for p in pos if p.symbol == TEST_SYMBOL)

    async def wait_for(cond: Callable[[list[Position], list[Order]], bool]) -> tuple[list[Position], list[Order]]:
        t = 0.0
        while True:
            pos, ords = await snap()
            if cond(pos, ords) or t >= wait_s:
                return pos, ords
            await sleep(poll_s)
            t += poll_s

    def need(c: bool, what: str, detail: str) -> None:
        if not c:
            raise _Fail(f"FAIL {n + 1}. {what} - {detail}")
        ok(what)

    def desc(pos: list[Position], ords: list[Order]) -> str:
        return f"net {net(pos)}, orders {[(o.kind, o.side, o.qty, str(o.price)) for o in ords]}"

    async def open_bracket(side: str, cid: str, add_on: bool = False) -> None:
        buy = side == "BUY"
        stop = rnd(ref_price - 40 if buy else ref_price + 40)
        tp = rnd(ref_price + 80 if buy else ref_price - 80)
        req = BracketRequest(cid, TEST_SYMBOL, side, 1, stop=stop, take_profit=tp, add_on=add_on)  # type: ignore[arg-type]
        ack = await ad.place_bracket(account, req)  # type: ignore[attr-defined]
        ok(f"{cid}: bracket accepted ({ack.entry_order_id} / {ack.stop_order_id} / {ack.tp_order_id})")

    async def flatten_check(label: str) -> None:
        await ad.flatten(account)  # type: ignore[attr-defined]
        pos, ords = await wait_for(lambda p, o: net(p) == 0 and not o)
        need(net(pos) == 0 and not ords, f"{label}: flat and no working orders", desc(pos, ords))

    if not account_allowed(account):
        r.steps.append(f"REFUSED {account} is not a NinjaTrader Sim/Playback account. Nothing was sent.")
        return r
    try:
        names = [a.account_id for a in await ad.list_accounts()]  # type: ignore[attr-defined]
        need(account in names, "account visible through the bridge", f"accounts {names}")
        pos, ords = await snap()
        need(not pos and not ords, "account starts flat with no working orders", desc(pos, ords))

        await open_bracket("BUY", f"{stamp}-L1")
        pos, ords = await wait_for(lambda p, o: net(p) == 1 and len(o) >= 2)
        need(net(pos) == 1, "long entry filled, position +1", desc(pos, ords))
        entry = next((p.avg_price for p in pos if p.symbol == TEST_SYMBOL), Decimal(0))
        need(abs(entry - ref_price) <= 200, "fill price near the reference price", f"fill {entry}, ref {ref_price}")
        stop = next((o for o in ords if o.kind == "STOP"), None)
        need(stop is not None and len(ords) == 2, "stop and target working", desc(pos, ords))
        assert stop is not None
        new_stop = rnd((stop.price or ref_price) + 10)
        need(await ad.modify_stop(account, stop.order_id, new_stop), f"stop moved to {new_stop} (read back)", "")  # type: ignore[attr-defined]

        await open_bracket("BUY", f"{stamp}-L2", add_on=True)  # D196 end to end
        pos, ords = await wait_for(lambda p, o: net(p) == 2)
        need(net(pos) == 2, "same-direction add-on accepted, position +2", desc(pos, ords))
        try:
            await open_bracket("SELL", f"{stamp}-H1", add_on=True)
            raise _Fail(f"FAIL {n + 1}. opposite add-on must be refused - it was accepted (hedge!)")
        except BrokerError as e:
            ok(f"opposite add-on refused (no hedging): {str(e)[:80]}")

        await ad.cancel_all(account)  # type: ignore[attr-defined]
        pos, ords = await snap()
        need(
            net(pos) == 2 and sum(1 for o in ords if o.kind == "STOP") >= 1,
            "cancel_all kept the protective stops",
            desc(pos, ords),
        )
        await flatten_check("flatten long")

        await open_bracket("SELL", f"{stamp}-S1")
        pos, ords = await wait_for(lambda p, o: net(p) == -1 and len(o) >= 2)
        need(net(pos) == -1, "short entry filled, position -1", desc(pos, ords))
        await flatten_check("flatten short")
        r.passed = True
        r.steps.append(f"ALL {n} STEPS PASSED")
    except (_Fail, BrokerError, AssertionError) as e:
        r.steps.append(str(e) if isinstance(e, _Fail) else f"FAIL {n + 1}. {type(e).__name__}: {e}")
        try:
            await ad.flatten(account)  # type: ignore[attr-defined]
            r.steps.append(f"Flattened {account} after the failure.")
        except BrokerError as fe:
            r.steps.append(f"COULD NOT FLATTEN {account}: {fe} - close it by hand in NinjaTrader")
    return r
