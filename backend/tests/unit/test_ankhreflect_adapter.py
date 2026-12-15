"""D194 AnkhReflect adapter against a fake NinjaTrader add-on (docs/ANKHREFLECT_SPEC.md)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from decimal import Decimal as D
from typing import Any

import pytest

from app.execution.adapters.ankhreflect import AnkhLink, AnkhReflectAdapter
from app.execution.adapters.base import BracketRequest, BrokerError
from app.execution.adapters.crosstrade import UnconfirmedError

TV = {"MNQ": "MNQ1!", "MGC": "MGC1!"}
ACCT = "LTP100K1"


def _snap(stop: str = "19900", pos: int = 0) -> dict[str, Any]:
    return {
        "accounts": [
            {
                "name": ACCT,
                "netLiq": "100050",
                "openPnl": "50",
                "positions": [{"symbol": "MNQ", "contract": "MNQZ6", "netPos": pos, "netPrice": "20000"}],
                "workingOrders": [
                    {
                        "orderId": "S1",
                        "symbol": "MNQ",
                        "action": "Sell",
                        "qty": 1,
                        "orderType": "Stop",
                        "stopPrice": stop,
                    },
                    {
                        "orderId": "T1",
                        "symbol": "MNQ",
                        "action": "Sell",
                        "qty": 1,
                        "orderType": "Limit",
                        "price": "20100",
                    },
                ],
            }
        ]
    }


class FakeAddon:
    """Plays the add-on: answers each command via `handler(op, args)` → reply dict (or None = never answer)."""

    def __init__(self, link: AnkhLink, handler: Callable[[str, dict[str, Any]], dict[str, Any] | None]) -> None:
        self.link, self.handler, self.sent = link, handler, []

    async def send(self, text: str) -> None:
        msg = json.loads(text)
        self.sent.append(msg)
        reply = self.handler(msg["op"], msg["args"])
        if reply is not None:
            frame = json.dumps({"type": "reply", "id": msg["id"], **reply})
            asyncio.get_running_loop().call_soon(self.link.on_frame, frame)


def _ok(result: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"ok": True, "result": result or {}}


def _setup(handler, timeout: float = 0.2) -> tuple[AnkhLink, AnkhReflectAdapter, FakeAddon]:
    link = AnkhLink(call_timeout_s=timeout)
    addon = FakeAddon(link, handler)
    assert link.attach(addon.send, "0.1", [ACCT])
    return link, AnkhReflectAdapter(link, TV, contract_for=lambda s: f"{s}Z6", verify_delay_s=0), addon


REQ = BracketRequest("cid-1", "MNQ", "BUY", 2, stop=D("19900"), take_profit=D("20100"))


def test_not_connected_reads_and_mutations_fail_closed_and_nothing_is_sent():
    link = AnkhLink()
    ad = AnkhReflectAdapter(link, TV)

    async def go():
        with pytest.raises(BrokerError) as e1:
            await ad.get_positions(ACCT)
        with pytest.raises(BrokerError) as e2:
            await ad.place_bracket(ACCT, REQ)
        return e1.value, e2.value

    e1, e2 = asyncio.run(go())
    assert "not connected" in str(e1)
    assert not isinstance(e2, UnconfirmedError)  # nothing left the app → known not done


def test_place_bracket_sends_contract_and_maps_fill_roles():
    def h(op, args):
        return _ok({"orderId": "E1", "stopId": "S1", "tpId": "T1"}) if op == "place_bracket" else _ok()

    link, ad, addon = _setup(h)

    async def go():
        ack = await ad.place_bracket(ACCT, REQ)
        link.on_frame(json.dumps({"type": "history", "fills": []}))
        link.on_frame(json.dumps({"type": "fill", "account": ACCT, "executionId": "X1", "orderId": "S1",
                                  "symbol": "MNQ", "action": "Sell", "qty": 2, "price": "19900",
                                  "timestamp": "2026-12-04T15:00:00Z"}))  # fmt: skip
        gen = ad.stream_fills()
        f = await asyncio.wait_for(anext(gen), 1)
        return ack, f

    ack, f = asyncio.run(go())
    args = addon.sent[0]["args"]
    assert args["contract"] == "MNQZ6" and args["action"] == "buy" and args["stopLoss"] == "19900"
    assert (ack.bracket_id, ack.stop_order_id, ack.tp_order_id) == ("E1", "S1", "T1")
    assert (f.bracket_id, f.role, f.side, f.qty, f.price) == ("E1", "STOP", "SELL", 2, D("19900"))


def test_incomplete_bracket_ack_is_unconfirmed():
    _, ad, _ = _setup(lambda op, a: _ok({"orderId": "E1"}))
    with pytest.raises(UnconfirmedError):
        asyncio.run(ad.place_bracket(ACCT, REQ))


def test_mutation_timeout_is_unconfirmed_but_read_timeout_is_plain_error():
    _, ad, _ = _setup(lambda op, a: None, timeout=0.05)
    with pytest.raises(UnconfirmedError):
        asyncio.run(ad.flatten(ACCT))
    with pytest.raises(BrokerError) as e:
        asyncio.run(ad.get_balance(ACCT))
    assert not isinstance(e.value, UnconfirmedError)


def test_disconnect_while_a_mutation_waits_is_unconfirmed():
    link, ad, _ = _setup(lambda op, a: None, timeout=5)

    async def go():
        task = asyncio.create_task(ad.cancel_all(ACCT))
        await asyncio.sleep(0.01)
        link.detach()
        with pytest.raises(UnconfirmedError):
            await task

    asyncio.run(go())
    assert not link.connected


def test_unknown_outcome_reply_vs_plain_refusal():
    _, ad, _ = _setup(lambda op, a: {"ok": False, "error": "lost", "unknown": True})
    with pytest.raises(UnconfirmedError):
        asyncio.run(ad.flatten(ACCT))
    _, ad2, _ = _setup(lambda op, a: {"ok": False, "error": "protective order"})
    with pytest.raises(BrokerError) as e:
        asyncio.run(ad2.cancel_entry(ACCT, "E1"))
    assert not isinstance(e.value, UnconfirmedError) and "protective order" in str(e.value)


@pytest.mark.parametrize(("shown", "expected"), [("19950", True), ("19900", False)])
def test_modify_stop_counts_only_when_the_snapshot_shows_the_new_stop(shown, expected):
    _, ad, _ = _setup(lambda op, a: _ok(_snap(stop=shown)) if op == "snapshot" else _ok())
    assert asyncio.run(ad.modify_stop(ACCT, "S1", D("19950"))) is expected


def test_modify_stop_refused_returns_false():
    _, ad, _ = _setup(lambda op, a: {"ok": False, "error": "rejected"})
    assert asyncio.run(ad.modify_stop(ACCT, "S1", D("19950"))) is False


def test_snapshot_reads_balance_positions_orders():
    _, ad, _ = _setup(lambda op, a: _ok(_snap(pos=-2)))

    async def go():
        return (await ad.get_balance(ACCT), await ad.get_positions(ACCT), await ad.get_orders(ACCT),
                await ad.list_accounts(), await ad.open_pnl(ACCT))  # fmt: skip

    bal, pos, orders, accts, op = asyncio.run(go())
    assert bal == D(100000) and op == D(50) and accts[0].balance == D(100000)
    assert pos[0].symbol == "MNQ" and pos[0].qty == -2
    assert [(o.order_id, o.kind, o.price, o.role) for o in orders] == [
        ("S1", "STOP", D("19900"), "STOP"),
        ("T1", "LIMIT", D("20100"), "TP"),
    ]


def test_unknown_account_and_null_pnl_are_errors():
    snap = _snap()
    snap["accounts"][0]["openPnl"] = None
    _, ad, _ = _setup(lambda op, a: _ok(snap))
    with pytest.raises(BrokerError, match="P&L null"):
        asyncio.run(ad.get_balance(ACCT))
    with pytest.raises(BrokerError, match="not visible"):
        asyncio.run(ad.get_positions("OTHER"))


def test_startup_history_is_not_booked_but_reconnect_gap_fills_are_and_dedup_holds():
    link, ad, _ = _setup(lambda op, a: _ok())

    def fill(x: str) -> dict[str, Any]:
        return {"account": ACCT, "executionId": x, "orderId": "S9", "symbol": "MNQ", "action": "Buy", "qty": 1,
                "price": "20000", "timestamp": "2026-12-04T15:00:00"}  # fmt: skip

    async def go():
        gen = ad.stream_fills()
        link.on_frame(json.dumps({"type": "history", "fills": [fill("H1")]}))  # at start: history
        link.on_frame(json.dumps({"type": "history", "fills": [fill("H1"), fill("G1")]}))  # reconnect: G1 missed
        link.on_frame(json.dumps({"type": "fill", **fill("G1")}))  # duplicate of the recovered fill
        link.on_frame(json.dumps({"type": "fill", **fill("N1")}))
        got = [await asyncio.wait_for(anext(gen), 1), await asyncio.wait_for(anext(gen), 1)]
        return [f.order_id + ":" + f.role for f in got], [g.at.tzinfo is not None for g in got]

    ids, tz = asyncio.run(go())
    assert ids == ["S9:EXTERNAL", "S9:EXTERNAL"] and all(tz)  # G1 then N1; H1 and the G1 duplicate never booked


def test_pnl_stream_and_second_addon_refused_and_bad_frames():
    link, ad, addon = _setup(lambda op, a: _ok())

    async def go():
        link.on_frame(json.dumps({"type": "pnl", "account": ACCT, "netLiq": None, "openPnl": "1"}))  # skipped
        link.on_frame(json.dumps({"type": "pnl", "account": ACCT, "netLiq": "100100", "openPnl": "100"}))
        return await asyncio.wait_for(anext(ad.stream_pnl()), 1)

    u = asyncio.run(go())
    assert u.balance == D(100000) and u.open_pnl == D(100)
    assert link.attach(addon.send, "x", []) == 0  # one add-on at a time
    for bad in ("not json", "[1]", json.dumps({"type": "weird"})):
        with pytest.raises(BrokerError):
            link.on_frame(bad)
    link.on_frame(json.dumps({"type": "ping"}))


def test_unknown_op_and_unreadable_reply():
    link, ad, _ = _setup(lambda op, a: {"ok": True, "result": [1]})
    with pytest.raises(BrokerError, match="unknown op"):
        asyncio.run(link.call("drop_table", {}, mutation=False))
    with pytest.raises(UnconfirmedError):
        asyncio.run(ad.flatten(ACCT))
    with pytest.raises(BrokerError):
        asyncio.run(ad.get_orders(ACCT))


def test_health_and_register_bracket():
    link, ad, _ = _setup(lambda op, a: _ok({"connected": True}))
    h = asyncio.run(ad.health())
    assert h.ok and "0.1" in h.detail
    ad.register_bracket("E7", "S7", "T7")
    assert ad._roles["S7"] == ("E7", "STOP") and ad._roles["T7"] == ("E7", "TP")
    link.detach()
    assert asyncio.run(ad.health()).ok is False


def test_limit_entry_needs_a_price():
    _, ad, _ = _setup(lambda op, a: _ok({"orderId": "E", "stopId": "S", "tpId": "T"}))
    req = BracketRequest("c", "MNQ", "SELL", 1, stop=D(1), take_profit=D(2), entry_type="LIMIT")
    with pytest.raises(BrokerError, match="limit price"):
        asyncio.run(ad.place_bracket(ACCT, req))


def test_stale_link_is_replaced_and_old_close_does_not_detach_the_new_one():
    from datetime import timedelta

    link = AnkhLink(stale_s=30)

    async def send(_t: str) -> None:
        return None

    first = link.attach(send, "a", [])
    assert first and link.attach(send, "b", []) == 0
    link.last_frame_at -= timedelta(seconds=31)  # the old socket went silent (network drop)
    second = link.attach(send, "b", [])
    assert second and second != first and link.version == "b" and link.disconnects == 1
    link.detach(first)  # the dead socket finally closes: must not touch the new link
    assert link.connected and link.disconnects == 1
    link.detach(second)
    assert not link.connected and link.disconnects == 2


def test_silent_link_is_not_connected_and_calls_fail_closed_without_sending():
    from datetime import timedelta

    link, ad, addon = _setup(lambda op, a: _ok())
    link.last_frame_at -= timedelta(seconds=31)
    assert link.connected is False
    with pytest.raises(BrokerError) as e:
        asyncio.run(ad.flatten(ACCT))
    assert not isinstance(e.value, UnconfirmedError) and addon.sent == []  # nothing left the app


def test_frames_from_a_replaced_session_are_ignored():
    link = AnkhLink()

    async def send(_t: str) -> None:
        return None

    s1 = link.attach(send, "a", [])
    link.on_frame(json.dumps({"type": "pnl", "account": ACCT, "netLiq": "1", "openPnl": "0"}), s1 + 1)
    assert link.pnl.empty()
    link.on_frame(json.dumps({"type": "pnl", "account": ACCT, "netLiq": "1", "openPnl": "0"}), s1)
    assert not link.pnl.empty()


def _fillmsg(x: str, oid: str = "S9", **kw: Any) -> dict[str, Any]:
    m = {"account": ACCT, "executionId": x, "orderId": oid, "symbol": "MNQ", "action": "Sell", "qty": 1,
         "price": "19900", "timestamp": "2026-12-04T15:00:00Z"}  # fmt: skip
    m.update(kw)
    return m


def test_unreadable_fill_is_not_lost_a_replay_books_it():
    link, ad, _ = _setup(lambda op, a: _ok())

    async def go():
        gen = ad.stream_fills()
        link.on_frame(json.dumps({"type": "history", "fills": []}))
        link.on_frame(json.dumps({"type": "fill", **_fillmsg("B1", price="oops")}))
        with pytest.raises(BrokerError):
            await asyncio.wait_for(anext(gen), 1)
        gen2 = ad.stream_fills()  # the router restarts the stream
        link.on_frame(json.dumps({"type": "history", "fills": [_fillmsg("B1")]}))  # reconnect replay
        return await asyncio.wait_for(anext(gen2), 1)

    f = asyncio.run(go())
    assert f.price == D("19900")


def test_startup_history_books_fills_of_brackets_restored_from_the_db():
    link, ad, _ = _setup(lambda op, a: _ok())
    ad.register_bracket("E5", "S5", "T5")  # restart recovery re-mapped this open trade

    async def go():
        gen = ad.stream_fills()
        link.on_frame(json.dumps({"type": "history", "fills": [_fillmsg("OLD", "Z1"), _fillmsg("STOP", "S5")]}))
        return await asyncio.wait_for(anext(gen), 1)

    f = asyncio.run(go())
    assert (f.bracket_id, f.role) == ("E5", "STOP")  # the stop that closed it while Paytience was down
    assert "OLD" in ad._seen  # unrelated history stays history


def test_d195_stored_hash_is_argon2_and_rejects_wrong_passwords():
    from app.api.dev import DEV_PASSWORD_HASH, check_password

    assert DEV_PASSWORD_HASH.startswith("$argon2id$")
    assert check_password("not-the-password") is False


def test_add_on_flag_is_sent_only_when_marked():
    def h(op, args):
        return _ok({"orderId": "E1", "stopId": "S1", "tpId": "T1"}) if op == "place_bracket" else _ok()

    _link, ad, addon = _setup(h)
    add = BracketRequest("cid-2", "MNQ", "BUY", 1, stop=D("19900"), take_profit=D("20100"), add_on=True)
    asyncio.run(ad.place_bracket(ACCT, REQ))
    asyncio.run(ad.place_bracket(ACCT, add))
    assert "addOn" not in addon.sent[0]["args"]
    assert addon.sent[1]["args"]["addOn"] is True


def test_entry_fill_pushed_before_the_bracket_reply_is_booked_as_entry():
    """Code review 2026-12-08 #1: for a market entry the add-on waits for the fill + protective submit before it
    replies, so the execution frame arrives BEFORE the reply. Its order NAME is deterministic (AR-<clOrdId>-E|S|T,
    NtBroker.cs), so the adapter maps those ids before sending and the fill is booked as this bracket's ENTRY."""
    link = AnkhLink(call_timeout_s=1)

    async def send(text: str) -> None:
        cmd = json.loads(text)
        if cmd["op"] != "place_bracket":
            return
        cl = cmd["args"]["clOrdId"]

        async def respond() -> None:
            link.on_frame(json.dumps({"type": "fill", "account": ACCT, "executionId": "X9", "orderId": f"AR-{cl}-E",
                                      "symbol": "MNQ", "action": "Buy", "qty": 2, "price": "20000",
                                      "timestamp": "2026-12-08T15:00:00Z"}))  # fmt: skip
            await asyncio.sleep(0.02)
            link.on_frame(json.dumps({"type": "reply", "id": cmd["id"], "ok": True,
                                      "result": {"orderId": f"AR-{cl}-E", "stopId": f"AR-{cl}-S",
                                                 "tpId": f"AR-{cl}-T"}}))  # fmt: skip

        asyncio.get_running_loop().create_task(respond())

    assert link.attach(send, "0.1", [ACCT])
    ad = AnkhReflectAdapter(link, TV, contract_for=lambda s: f"{s}Z6", verify_delay_s=0)
    ad._started = True  # past the start-up history
    got: list = []

    async def go():
        async def pump() -> None:
            async for f in ad.stream_fills():
                got.append(f)

        task = asyncio.create_task(pump())
        ack = await ad.place_bracket(ACCT, REQ)
        await asyncio.sleep(0.02)
        task.cancel()
        return ack

    ack = asyncio.run(go())
    assert ack.bracket_id == "AR-cid-1-E"
    assert len(got) == 1 and (got[0].bracket_id, got[0].role) == ("AR-cid-1-E", "ENTRY")


# --- app -> add-on health check (ping/pong, addon_rtt_ms) ---


def test_default_stale_is_15s() -> None:
    assert AnkhLink().stale_s == 15.0


def test_ping_sends_frame_and_pong_records_rtt() -> None:
    from app.monitor import latency

    async def go() -> None:
        link = AnkhLink()
        sent: list[str] = []

        async def send(t: str) -> None:
            sent.append(t)

        s = link.attach(send, "1", [])
        assert await link.ping() is True
        msg = json.loads(sent[-1])
        assert msg["type"] == "ping" and isinstance(msg["t"], int)
        link.on_frame(json.dumps({"type": "pong", "t": msg["t"] - 1}), s)  # wrong t: ignored
        assert link.addon_rtt_ms is None
        link.on_frame(json.dumps({"type": "pong", "t": msg["t"]}), s)
        assert link.addon_rtt_ms is not None and link.addon_rtt_ms >= 0
        assert "addon_rtt_ms" in latency.BOARD.snapshot()
        link.on_frame(json.dumps({"type": "pong", "t": "x"}), s)  # garbage pong never raises

    asyncio.run(go())


def test_ping_loop_cadence_and_stops_on_detach() -> None:
    async def go() -> None:
        link = AnkhLink()
        sent: list[str] = []

        async def send(t: str) -> None:
            sent.append(t)

        s = link.attach(send, "1", [])
        task = asyncio.create_task(link.ping_loop(s, every_s=0.01))
        await asyncio.sleep(0.055)
        n = len(sent)
        assert 3 <= n <= 7
        link.detach(s)
        await asyncio.sleep(0.03)
        assert task.done() and len(sent) == n

    asyncio.run(go())


def test_ping_without_link_is_false() -> None:
    assert asyncio.run(AnkhLink().ping()) is False


# ---------------- D244: order_status + leftover protective orders ----------------
def test_order_status_is_a_read_and_in_ops():
    from app.execution.adapters.ankhreflect import OPS

    assert "order_status" in OPS
    st = {"found": True, "entryState": "Filled", "filledQty": 2, "avgPrice": "20000"}
    _, ad, addon = _setup(lambda op, a: _ok(st))
    assert asyncio.run(ad.order_status(ACCT, "cid-1")) == st
    assert addon.sent[0]["op"] == "order_status" and addon.sent[0]["args"] == {"account": ACCT, "clOrdId": "cid-1"}

    _, ad2, _ = _setup(lambda op, a: {"ok": False, "error": "x", "unknown": True})
    with pytest.raises(BrokerError) as e:  # a read is never "unconfirmed"
        asyncio.run(ad2.order_status(ACCT, "c"))
    assert not isinstance(e.value, UnconfirmedError)


def _acct(name: str, pos: int, orders: list[str], contract: str = "MNQZ6") -> dict[str, Any]:
    return {
        "name": name,
        "netLiq": "25000",
        "openPnl": "0",
        "positions": [{"symbol": "MNQ", "contract": contract, "netPos": pos, "netPrice": "20000"}] if pos else [],
        "workingOrders": [{"orderId": o, "symbol": "MNQ", "contract": contract} for o in orders],
    }


def _sweep(accounts: list[dict[str, Any]], cancel_reply: dict[str, Any] | None = None):
    from app.execution.adapters.ankhreflect import sweep_leftover_protective

    def handler(op: str, a: dict[str, Any]) -> dict[str, Any]:
        if op == "snapshot":
            return _ok({"accounts": accounts})
        return cancel_reply or _ok()

    link, _, addon = _setup(handler)
    notes: list[tuple[str, str, str, str]] = []
    done = asyncio.run(sweep_leftover_protective(link, lambda *n: notes.append(n), confirm_delay_s=0))
    cancels = [m["args"] for m in addon.sent if m["op"] == "cancel_order"]
    return done, cancels, notes


def test_sweep_cancels_leftover_stop_on_flat_account_and_notifies_error():
    done, cancels, notes = _sweep([_acct("SIM101", 0, ["AR-T1-A-S"]), _acct("LIVE1", 0, ["AR-T2-A-T"])])
    assert cancels == [{"account": "SIM101", "orderId": "AR-T1-A-S"}, {"account": "LIVE1", "orderId": "AR-T2-A-T"}]
    assert done == {"SIM101": ["AR-T1-A-S"], "LIVE1": ["AR-T2-A-T"]}  # sim and live alike
    assert [n[0] for n in notes] == ["error", "error"] and "SIM101" in notes[0][2] and "AR-T1-A-S" in notes[0][2]


def test_sweep_never_touches_open_position_or_non_ar_orders():
    done, cancels, notes = _sweep([_acct("A1", 2, ["AR-T1-A-S", "AR-T1-A-T"]), _acct("A2", 0, ["12345", "AR-T3-E"])])
    assert cancels == [] and done == {} and notes == []


def test_sweep_needs_two_reads_and_failures_are_notified_not_raised():
    from app.execution.adapters.ankhreflect import sweep_leftover_protective

    snaps = iter([[_acct("A1", 0, ["AR-x-S"])], [_acct("A1", 1, ["AR-x-S"])]])  # position appeared: hands off

    def handler(op, a):
        return _ok({"accounts": next(snaps)}) if op == "snapshot" else _ok()

    link, _, addon = _setup(handler)
    notes: list[Any] = []
    assert asyncio.run(sweep_leftover_protective(link, lambda *n: notes.append(n), 0)) == {}
    assert not [m for m in addon.sent if m["op"] == "cancel_order"] and notes == []

    done, cancels, notes = _sweep([_acct("A1", 0, ["AR-x-S"])], {"ok": False, "error": "refused", "unknown": False})
    assert done == {} and len(cancels) == 1 and notes[0][0] == "error" and "NOT cancelled" in notes[0][2]

    link2 = AnkhLink()  # not connected: read fails -> notified, nothing raised
    notes2: list[Any] = []
    assert asyncio.run(sweep_leftover_protective(link2, lambda *n: notes2.append(n), 0)) == {}
    assert notes2[0][0] == "error"


def test_sweep_counts_a_failed_cancel_as_done_when_the_order_is_already_gone():
    from app.execution.adapters.ankhreflect import sweep_leftover_protective

    snaps = iter([[_acct("A1", 0, ["AR-x-S"])], [_acct("A1", 0, ["AR-x-S"])], [_acct("A1", 0, [])]])

    def handler(op, a):
        if op == "snapshot":
            return _ok({"accounts": next(snaps)})
        return {"ok": False, "error": "order AR-x-S not found or not working", "unknown": False}

    link, _, _ = _setup(handler)
    notes: list[Any] = []
    assert asyncio.run(sweep_leftover_protective(link, lambda *n: notes.append(n), 0)) == {"A1": ["AR-x-S"]}
    assert "NOT cancelled" not in notes[0][2] and "Cancelled: AR-x-S" in notes[0][2]


def test_flatten_one_symbol_sends_its_contract_only():
    seen = []
    _, ad, _ = _setup(lambda op, a: (seen.append((op, a)), _ok())[1])
    asyncio.run(ad.flatten(ACCT, "MNQ"))
    asyncio.run(ad.flatten(ACCT))
    assert seen == [("flatten", {"account": ACCT, "contract": "MNQZ6"}), ("flatten", {"account": ACCT})]
