"""UI hub never blocks: a stalled client cannot delay broadcast/execute or the other clients; it gets dropped."""

from __future__ import annotations

import asyncio
import time

from app.ws import Hub


class _Fake:
    def __init__(self, stall: bool = False) -> None:
        self.stall = stall
        self.got: list[str] = []
        self.closed = False

    async def send_text(self, msg: str) -> None:
        if self.stall:
            await asyncio.sleep(3600)
        self.got.append(msg)

    async def close(self, code: int = 1000) -> None:
        self.closed = True


def test_stalled_client_does_not_delay_broadcast_or_others() -> None:
    async def run() -> None:
        hub = Hub(send_timeout_s=0.2)
        slow, fast = _Fake(stall=True), _Fake()
        await hub.add(slow)  # type: ignore[arg-type]
        await hub.add(fast)  # type: ignore[arg-type]
        executed: list[float] = []

        async def execute() -> None:
            executed.append(time.monotonic())

        t0 = time.monotonic()
        await hub.broadcast("approval.created", {"signal": 1})  # display broadcast before execute
        await execute()
        assert executed[0] - t0 < 0.05
        await asyncio.sleep(0.05)
        assert len(fast.got) == 1
        await asyncio.sleep(0.3)  # slow send > timeout → dropped and closed
        assert hub.count == 1 and slow.closed
        await hub.broadcast("x", {})
        await asyncio.sleep(0.05)
        assert len(fast.got) == 2

    asyncio.run(run())


def test_full_queue_drops_client_and_remove_is_safe() -> None:
    async def run() -> None:
        hub = Hub(queue_max=2, send_timeout_s=10)
        slow = _Fake(stall=True)
        await hub.add(slow)  # type: ignore[arg-type]
        t0 = time.monotonic()
        for i in range(5):
            await hub.broadcast("e", {"i": i})
        assert time.monotonic() - t0 < 0.05
        await asyncio.sleep(0.01)
        assert hub.count == 0 and slow.closed
        await hub.remove(slow)  # type: ignore[arg-type]

    asyncio.run(run())


def test_dead_socket_dropped() -> None:
    class _Dead(_Fake):
        async def send_text(self, msg: str) -> None:
            raise RuntimeError("gone")

    async def run() -> None:
        hub = Hub()
        d = _Dead()
        await hub.add(d)  # type: ignore[arg-type]
        await hub.broadcast("e", {})
        await asyncio.sleep(0.01)
        assert hub.count == 0

    asyncio.run(run())
