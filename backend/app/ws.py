"""WebSocket hub: server → UI push events (§19). UI auto-reconnects.

Each UI client has its own bounded queue and writer task, so `broadcast` never awaits a socket: a slow or stalled
browser tab can never delay order sending or the other tabs. A client whose queue fills, or whose single send takes
longer than SEND_TIMEOUT_S, is dropped and closed (its UI reconnects and reloads state)."""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any

import structlog
from fastapi import WebSocket

log = structlog.get_logger()

QUEUE_MAX = 256
SEND_TIMEOUT_S = 1.0


class _Client:
    def __init__(self, ws: WebSocket, queue_max: int) -> None:
        self.ws = ws
        self.queue: asyncio.Queue[str] = asyncio.Queue(maxsize=queue_max)
        self.task: asyncio.Task[None] | None = None


class Hub:
    def __init__(self, queue_max: int = QUEUE_MAX, send_timeout_s: float = SEND_TIMEOUT_S) -> None:
        self._clients: dict[WebSocket, _Client] = {}
        self._queue_max = queue_max
        self._send_timeout_s = send_timeout_s
        self._closing: set[asyncio.Task[None]] = set()

    async def add(self, ws: WebSocket) -> None:
        c = _Client(ws, self._queue_max)
        self._clients[ws] = c
        c.task = asyncio.get_running_loop().create_task(self._writer(c))

    async def remove(self, ws: WebSocket) -> None:
        c = self._clients.pop(ws, None)
        if c is not None and c.task is not None and c.task is not asyncio.current_task():
            c.task.cancel()

    @property
    def count(self) -> int:
        return len(self._clients)

    def _drop(self, c: _Client, why: str) -> None:
        if self._clients.pop(c.ws, None) is None:
            return
        log.warning("ws.client_dropped", reason=why)
        if c.task is not None and c.task is not asyncio.current_task():
            c.task.cancel()

        async def _close() -> None:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(c.ws.close(code=1013), self._send_timeout_s)

        t = asyncio.get_running_loop().create_task(_close())
        self._closing.add(t)  # keep a reference until it finishes
        t.add_done_callback(self._closing.discard)

    async def _writer(self, c: _Client) -> None:
        while True:
            msg = await c.queue.get()
            try:
                await asyncio.wait_for(c.ws.send_text(msg), self._send_timeout_s)
            except TimeoutError:
                self._drop(c, "send_timeout")
                return
            except Exception:  # dead socket → drop it; UI reconnects
                self._drop(c, "send_failed")
                return

    async def broadcast(self, event: str, data: dict[str, Any]) -> None:
        """Never blocks on a socket: enqueue only (no await on any client)."""
        msg = json.dumps({"event": event, "data": data}, default=str)
        for c in list(self._clients.values()):
            try:
                c.queue.put_nowait(msg)
            except asyncio.QueueFull:
                self._drop(c, "queue_full")
