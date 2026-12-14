"""realtime_protocol.md §B/§C: same-instance instant reconnect, chunked history, oversized frame, bounded send."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import Any

import pytest

from app.execution.adapters.ankhreflect import MAX_FRAME_BYTES, AnkhLink
from app.execution.adapters.base import BrokerError
from app.execution.adapters.crosstrade import UnconfirmedError


async def _noop(_t: str) -> None:
    return None


def _closer(log: list[int]):
    async def close(code: int) -> None:
        log.append(code)

    return close


def test_same_instance_replaces_at_once_and_pending_mutation_becomes_unconfirmed():
    async def run() -> None:
        link = AnkhLink(call_timeout_s=5)
        closed: list[int] = []
        s1 = link.attach(_noop, "1", [], instance_id="abc", close=_closer(closed))
        assert s1
        call = asyncio.create_task(link.call("flatten", {"account": "A"}, mutation=True))
        read = asyncio.create_task(link.call("status", {}, mutation=False))
        await asyncio.sleep(0.01)
        s2 = link.attach(_noop, "1", [], instance_id="abc", close=_closer([]))
        assert s2 and s2 != s1 and link.connected and link.replaced == 1
        with pytest.raises(UnconfirmedError):
            await call
        with pytest.raises(BrokerError) as e:
            await read
        assert not isinstance(e.value, UnconfirmedError)
        await asyncio.sleep(0.01)
        assert closed == [4410]
        assert link.detach(s1) is False and link.connected  # old socket's late close does not touch the new link

    asyncio.run(run())


@pytest.mark.parametrize(("first", "second"), [("abc", "xyz"), ("abc", None), (None, None), (None, "abc")])
def test_different_or_missing_instance_keeps_4409_rule(first: str | None, second: str | None):
    async def run() -> None:
        link = AnkhLink()
        closed: list[int] = []
        assert link.attach(_noop, "1", [], instance_id=first, close=_closer(closed))
        assert link.attach(_noop, "1", [], instance_id=second) == 0  # refused → 4409 by the handler
        await asyncio.sleep(0)
        assert closed == [] and link.replaced == 0 and link.disconnects == 0

    asyncio.run(run())


def _hist(fills: list[int], **kw: Any) -> str:
    return json.dumps({"type": "history", "fills": [{"executionId": f"E{i}"} for i in fills], **kw})


def test_chunked_history_accumulates_until_last_and_single_frame_still_works():
    link = AnkhLink()
    s = link.attach(_noop, "1", [])
    link.on_frame(_hist(list(range(200)), part=0, last=False), s)
    link.on_frame(_hist(list(range(200, 400)), part=1, last=False), s)
    assert link.fills.empty()
    link.on_frame(_hist([400], part=2, last=True), s)
    item = link.fills.get_nowait()
    assert item["type"] == "history" and [f["executionId"] for f in item["fills"]] == [f"E{i}" for i in range(401)]
    link.on_frame(_hist([7]), s)  # older add-on: one frame, no part/last
    assert [f["executionId"] for f in link.fills.get_nowait()["fills"]] == ["E7"]
    link.on_frame(_hist([1], part=0, last=False), s)
    link.on_frame(_hist([2], part=0, last=True), s)  # a new part 0 restarts the batch
    assert [f["executionId"] for f in link.fills.get_nowait()["fills"]] == ["E2"]


def test_partial_history_is_dropped_on_reconnect():
    link = AnkhLink()
    s = link.attach(_noop, "1", [])
    link.on_frame(_hist([1], part=0, last=False), s)
    link.detach(s)
    s2 = link.attach(_noop, "1", [])
    link.on_frame(_hist([2], part=1, last=True), s2)
    assert [f["executionId"] for f in link.fills.get_nowait()["fills"]] == ["E2"]


@pytest.mark.parametrize(("mutation", "exc"), [(True, UnconfirmedError), (False, BrokerError)])
def test_stuck_send_times_out(mutation: bool, exc: type[BrokerError]):
    async def stuck(_t: str) -> None:
        await asyncio.sleep(10)

    async def run() -> None:
        link = AnkhLink(call_timeout_s=0.05)
        link.attach(stuck, "1", [])
        with pytest.raises(exc) as e:
            await asyncio.wait_for(link.call("flatten" if mutation else "status", {}, mutation=mutation), 2)
        if not mutation:
            assert not isinstance(e.value, UnconfirmedError)
        assert link._pending == {}

    asyncio.run(run())


class _FakeWS:
    def __init__(self, frames: list[str]) -> None:
        self.frames, self.sent, self.closed = list(frames), [], None

    async def accept(self) -> None:
        return None

    async def receive_text(self) -> str:
        if self.frames:
            return self.frames.pop(0)
        await asyncio.sleep(10)
        return ""

    async def send_text(self, t: str) -> None:
        self.sent.append(t)

    async def close(self, code: int = 1000) -> None:
        self.closed = code


def test_oversized_frame_closes_with_1009_and_notifies(monkeypatch: pytest.MonkeyPatch):
    from app import main

    secret = "s" * 40
    monkeypatch.setattr(main, "_ankh_secret", lambda app: secret)
    notes: list[tuple[str, str]] = []
    link = AnkhLink()
    app = SimpleNamespace(
        state=SimpleNamespace(
            ankh_link=link, controller=SimpleNamespace(notify=lambda lvl, title, *a: notes.append((lvl, title)))
        )
    )
    hello = json.dumps({"type": "hello", "token": secret, "version": "1", "accounts": [], "instanceId": "i1"})
    ws = _FakeWS([hello, "x" * (MAX_FRAME_BYTES + 1)])
    asyncio.run(asyncio.wait_for(main.ankh_session(app, ws), 3))  # type: ignore[arg-type]
    assert ws.closed == 1009
    assert ("error", "AnkhReflect frame too large") in notes and not link.connected


def test_history_overflow_drops_rest_until_last_and_session_closes_1009(monkeypatch: pytest.MonkeyPatch):
    from app import main
    from app.execution.adapters import ankhreflect as ar

    monkeypatch.setattr(ar, "MAX_HISTORY_FILLS", 2)
    link = AnkhLink()
    link.attach(_noop, "1", [])
    f = [{"executionId": str(i)} for i in range(3)]
    with pytest.raises(ar.HistoryTooLarge):
        link.on_frame(json.dumps({"type": "history", "part": 0, "fills": f}))
    link.on_frame(json.dumps({"type": "history", "part": 1, "fills": f[:1]}))
    link.on_frame(json.dumps({"type": "history", "part": 2, "last": True, "fills": f[:1]}))
    assert link.fills.empty()  # partial history is never delivered as if complete
    link.on_frame(json.dumps({"type": "history", "part": 0, "last": True, "fills": f[:1]}))
    assert link.fills.get_nowait()["fills"] == f[:1]  # the next full history works again

    secret = "s" * 40
    monkeypatch.setattr(main, "_ankh_secret", lambda app: secret)
    notes: list[tuple[str, str]] = []
    link2 = AnkhLink()
    app = SimpleNamespace(
        state=SimpleNamespace(
            ankh_link=link2, controller=SimpleNamespace(notify=lambda lvl, title, *a: notes.append((lvl, title)))
        )
    )
    hello = json.dumps({"type": "hello", "token": secret, "version": "1", "accounts": [], "instanceId": "i1"})
    ws = _FakeWS([hello, json.dumps({"type": "history", "part": 0, "fills": f})])
    asyncio.run(asyncio.wait_for(main.ankh_session(app, ws), 3))  # type: ignore[arg-type]
    assert ws.closed == 1009 and ("error", "AnkhReflect history too large") in notes
    main._big_frame_notice(app, "AnkhReflect history too large")  # type: ignore[arg-type]
    assert notes.count(("error", "AnkhReflect history too large")) == 1  # once per 10 min, not per reconnect


def test_failed_send_closes_socket_so_a_cut_frame_never_lingers():
    async def run() -> None:
        async def boom(_t: str) -> None:
            raise OSError("broken")

        closed: list[int] = []
        link = AnkhLink()
        link.attach(boom, "1", [], close=_closer(closed))
        with pytest.raises(UnconfirmedError):
            await link.call("flatten", {"account": "A"}, mutation=True)
        await asyncio.sleep(0.01)
        assert closed == [1011]

    asyncio.run(run())


def test_only_one_leftover_sweep_runs_at_a_time(monkeypatch: pytest.MonkeyPatch):
    from app import main
    from app.execution.adapters import ankhreflect as ar

    calls: list[int] = []

    async def slow(*_a: Any) -> dict[str, list[str]]:
        calls.append(1)
        await asyncio.sleep(0.05)
        return {}

    monkeypatch.setattr(ar, "sweep_leftover_protective", slow)
    app = SimpleNamespace(state=SimpleNamespace(ankh_link=AnkhLink(), controller=SimpleNamespace(notify=print)))

    async def run() -> None:
        await asyncio.gather(main._leftover_sweep(app), main._leftover_sweep(app))  # type: ignore[arg-type]

    asyncio.run(run())
    assert calls == [1]
