"""AnkhReflect (D194): our own order bridge to Lucid Tradovate accounts, replacing CrossTrade Pro.

A NinjaTrader 8 add-on on the user's PC connects OUT to Paytience (`/api/ankh/ws`, docs/ANKHREFLECT_SPEC.md) and
carries out commands on the Tradovate account NinjaTrader is logged into. This module holds:

- `AnkhLink`: the one live add-on connection (request/reply matching + pushed fill / P&L events);
- `AnkhReflectAdapter`: the same `BrokerAdapter` contract as CrossTrade, with the same safety rules:
  * not connected → BrokerError and nothing is sent (known not done);
  * a mutation that times out, loses the socket before its reply, or comes back `unknown` → UnconfirmedError
    (never resent blind; the caller pauses and reconciles);
  * a stop move counts only after a snapshot shows the new stop on that order;
  * fills deduped by executionId; the first history batch after start (chunks merged until `last`) is history,
    not new events.
Clean-room: built from the app's adapter contract + NinjaTrader's public docs; no CrossTrade code (non-negotiable 6).
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import json
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.execution.adapters.base import (
    FULL_CAPS,
    AdapterHealth,
    BracketAck,
    BracketRequest,
    BrokerAccount,
    BrokerError,
    Fill,
    Order,
    PnlUpdate,
    Position,
    Side,
)
from app.execution.adapters.crosstrade import UnconfirmedError
from app.monitor import latency

MIN_SECRET_LEN = 32
MAX_FRAME_BYTES = 1_000_000
REPLACED_CLOSE_CODE = 4410  # old socket replaced by a newer one from the same add-on process (retryable)
MAX_HISTORY_FILLS = 100_000  # chunked history accumulates at most this many fills


class HistoryTooLarge(BrokerError):
    """The add-on sent more history than MAX_HISTORY_FILLS: the caller closes (1009) and notifies."""

OPS = frozenset(
    {"snapshot", "place_bracket", "modify_stop", "cancel_all", "cancel_order", "flatten", "status", "order_status"}
)

# per-task snapshot memo (see AnkhReflectAdapter.shared_snapshot); None = no memo, always read fresh
_SNAP_MEMO: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar("ankh_snap_memo", default=None)


def _d(x: Any) -> Decimal:
    try:
        return Decimal(str(x))
    except (InvalidOperation, ValueError) as e:
        raise BrokerError(f"ankhreflect: bad number {x!r}") from e


PING_EVERY_S = 5.0


def _now_ms() -> int:
    return int(time.time() * 1000)


class AnkhLink:
    """The single add-on connection. `attach` refuses a second add-on while one is connected."""

    def __init__(self, call_timeout_s: float = 10.0, stale_s: float = 15.0) -> None:
        # 15 s (was 30): the app pings every PING_EVERY_S and the add-on answers,
        # so a live link is never silent that long
        self.call_timeout_s, self.stale_s = call_timeout_s, stale_s
        self.addon_rtt_ms: float | None = None  # last app->add-on ping round trip (observation only)
        self.pings_sent = 0
        self._ping_t: int | None = None
        self._session = 0
        self._send: Callable[[str], Awaitable[None]] | None = None
        self._pending: dict[str, tuple[asyncio.Future[dict[str, Any]], bool]] = {}
        self.fills: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.pnl: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.connected_at: datetime | None = None
        self.last_frame_at: datetime | None = None
        self.version = ""
        self.accounts: list[str] = []
        self.disconnects = 0
        self.instance_id: str | None = None
        self.replaced = 0  # same-instance reconnects that replaced the old socket at once
        self._close: Callable[[int], Awaitable[None]] | None = None
        self._closing: set[asyncio.Task[None]] = set()
        self._hist: list[dict[str, Any]] = []  # chunked history being accumulated until `last`
        self._hist_drop = False  # set after an overflow: drop chunks up to `last` (never deliver part of the history)

    @property
    def connected(self) -> bool:
        """Attached AND heard from within `stale_s` (the app pings every 5 s and the add-on answers).
        A silent link (PC asleep, half-open TCP) is not connected: calls fail closed at once instead of timing
        out as unknown outcomes."""
        if self._send is None or self.last_frame_at is None:
            return False
        return (datetime.now(UTC) - self.last_frame_at).total_seconds() < self.stale_s

    def attach(
        self,
        send: Callable[[str], Awaitable[None]],
        version: str,
        accounts: list[str],
        instance_id: str | None = None,
        close: Callable[[int], Awaitable[None]] | None = None,
    ) -> int:
        """Returns a session number (0 = refused). A second add-on is refused while the current one is alive; a link
        silent for `stale_s` (the app pings every 5 s and the add-on answers) is treated as a dead socket and
        replaced, so a reconnect after a network drop is not locked out. A reconnect carrying the SAME `instance_id`
        as the live link is that add-on process itself (its old socket is dead to it): the old link is detached at
        once (pending mutations → UnconfirmedError, as for a stale replace) and its socket closed with 4410."""
        now = datetime.now(UTC)
        iid = instance_id if isinstance(instance_id, str) and 0 < len(instance_id) <= 64 else None
        if self._send is not None:
            silent = (now - self.last_frame_at).total_seconds() if self.last_frame_at else 0.0
            same = iid is not None and iid == self.instance_id
            if silent < self.stale_s and not same:
                return 0
            old_close = self._close
            self.detach(self._session)  # dead / replaced socket: pending mutations become UnconfirmedError
            if same:
                self.replaced += 1
                if old_close is not None:
                    self._spawn_close(old_close, REPLACED_CLOSE_CODE)
        self._session += 1
        self._send, self._close, self.instance_id = send, close, iid
        self._hist = []
        self._hist_drop = False
        self.connected_at = self.last_frame_at = now
        self.version, self.accounts = version[:40], [str(a)[:64] for a in accounts][:50]
        return self._session

    def _spawn_close(self, close: Callable[[int], Awaitable[None]], code: int) -> None:
        async def run() -> None:
            with contextlib.suppress(Exception):
                await close(code)

        try:
            t = asyncio.get_running_loop().create_task(run())
        except RuntimeError:  # no loop (sync caller): nothing to close on
            return
        self._closing.add(t)
        t.add_done_callback(self._closing.discard)

    async def ping(self) -> bool:
        """Health check: send {"type":"ping","t":<ms>}; the add-on answers {"type":"pong","t":<same>}. Never raises."""
        send = self._send
        if send is None:
            return False
        t = _now_ms()
        self._ping_t = t
        try:
            await send(json.dumps({"type": "ping", "t": t}))
        except Exception:
            return False
        self.pings_sent += 1
        return True

    async def ping_loop(self, session: int, every_s: float = PING_EVERY_S) -> None:
        """Ping every `every_s` while `session` is the attached one (run as a task by the websocket handler)."""
        while self._send is not None and session == self._session:
            await self.ping()
            await asyncio.sleep(every_s)

    def detach(self, session: int | None = None) -> bool:
        """Socket gone: every pending call fails. A pending MUTATION may have happened → UnconfirmedError.
        `session` guards against an old socket's late close detaching a newer link."""
        if session is not None and session != self._session:
            return False
        if self._send is None:
            return False
        self._send = self._close = None
        self._hist = []
        self.disconnects += 1
        pending, self._pending = self._pending, {}
        for fut, mutation in pending.values():
            if not fut.done():
                err: BrokerError = (
                    UnconfirmedError("ankhreflect: add-on disconnected before replying; outcome unknown")
                    if mutation
                    else BrokerError("ankhreflect: add-on disconnected")
                )
                fut.set_exception(err)
        return True

    async def call(self, op: str, args: dict[str, Any], mutation: bool) -> dict[str, Any]:
        if op not in OPS:
            raise BrokerError(f"ankhreflect: unknown op {op}")
        send = self._send if self.connected else None
        if send is None:  # nothing sent → known not done, even for a mutation
            raise BrokerError("ankhreflect: add-on not connected (start NinjaTrader + AnkhReflect)")
        cid = uuid.uuid4().hex
        fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._pending[cid] = (fut, mutation)
        try:
            try:
                # bounded: a send stuck on a full socket buffer must not hang the caller (§B)
                await asyncio.wait_for(
                    send(json.dumps({"type": "cmd", "id": cid, "op": op, "args": args})), self.call_timeout_s
                )
            except Exception as e:  # socket broke while sending: a mutation may or may not have left
                if self._send is send and self._close is not None:  # a cut-off frame may corrupt the stream: drop it
                    self._spawn_close(self._close, 1011)
                if mutation:
                    raise UnconfirmedError(f"ankhreflect: send failed on {op}; outcome unknown") from e
                raise BrokerError(f"ankhreflect: send failed on {op}") from e
            try:
                reply = await asyncio.wait_for(fut, self.call_timeout_s)
            except TimeoutError as e:
                if mutation:
                    raise UnconfirmedError(f"ankhreflect: timeout on {op}; outcome unknown") from e
                raise BrokerError(f"ankhreflect: timeout on {op}") from e
        finally:
            self._pending.pop(cid, None)
        if reply.get("ok") is True:
            result = reply.get("result", {})
            if not isinstance(result, dict):
                if mutation:
                    raise UnconfirmedError(f"ankhreflect: unreadable reply on {op}; outcome unknown")
                raise BrokerError(f"ankhreflect: unreadable reply on {op}")
            return result
        err = str(reply.get("error", "error"))[:300]
        if mutation and reply.get("unknown") is True:
            raise UnconfirmedError(f"ankhreflect: {op}: {err}; outcome unknown")
        raise BrokerError(f"ankhreflect: {op}: {err}")

    def on_frame(self, text: str, session: int | None = None) -> None:
        """One frame from the add-on. Garbage frames are dropped (logged by the caller), never crash the link.
        Frames from a replaced (stale) socket session are ignored."""
        if session is not None and session != self._session:
            return
        self.last_frame_at = datetime.now(UTC)
        try:
            msg = json.loads(text)
        except ValueError as e:
            raise BrokerError("ankhreflect: unreadable frame") from e
        if not isinstance(msg, dict):
            raise BrokerError("ankhreflect: unreadable frame")
        kind = msg.get("type")
        if kind == "reply":
            entry = self._pending.get(str(msg.get("id")))
            if entry is not None and not entry[0].done():
                entry[0].set_result(msg)
        elif kind == "fill":
            self.fills.put_nowait(msg)
        elif kind == "history":  # the batch travels inside the queue item, so two quick batches never mix
            fills = msg.get("fills", [])
            batch = [f for f in fills if isinstance(f, dict)] if isinstance(fills, list) else []
            if "part" in msg or "last" in msg:  # chunked: accumulate until last (older add-ons send one frame)
                if msg.get("part") == 0:
                    self._hist, self._hist_drop = [], False
                if self._hist_drop:  # overflowed: never deliver part of the history as if it were all of it
                    if msg.get("last") is True:
                        self._hist_drop = False
                    return
                self._hist.extend(batch)
                if len(self._hist) > MAX_HISTORY_FILLS:
                    self._hist, self._hist_drop = [], True
                    raise HistoryTooLarge("ankhreflect: history too large")
                if msg.get("last") is not True:
                    return
                batch, self._hist = self._hist, []
            self.fills.put_nowait({"type": "history", "fills": batch})
        elif kind == "pnl":
            self.pnl.put_nowait(msg)
        elif kind == "ping":
            pass
        elif kind == "pong":
            t = msg.get("t")
            if isinstance(t, int) and not isinstance(t, bool) and t == self._ping_t:
                self._ping_t = None
                rtt = _now_ms() - t
                if 0 <= rtt < 600_000:
                    self.addon_rtt_ms = float(rtt)
                    latency.record("addon_rtt_ms", float(rtt))
        else:
            raise BrokerError(f"ankhreflect: unknown frame type {kind!r}")


class AnkhReflectAdapter:
    name = "ankhreflect"
    capabilities = FULL_CAPS

    def __init__(
        self,
        link: AnkhLink,
        tv_symbols: dict[str, str],
        contract_for: Callable[[str], str] | None = None,
        verify_delay_s: float = 1.0,
        verify_poll_s: float = 0.12,
    ) -> None:
        self.verify_poll_s = verify_poll_s
        self.link, self.tv_symbols, self.contract_for, self.verify_delay_s = (
            link,
            tv_symbols,
            contract_for,
            verify_delay_s,
        )
        self._roles: dict[str, tuple[str, str]] = {}  # order id → (bracket id, role)
        self._seen: set[str] = set()
        self._started = False  # first history batch since start = history; later batches = gap recovery

    def _symbol(self, sym: str) -> str:
        s = sym.upper()
        for n in (3, 2):
            if s[:n] in self.tv_symbols:
                return s[:n]
        return s

    @contextlib.contextmanager
    def shared_snapshot(self) -> Iterator[None]:
        """Within this block (and this task's context) one snapshot serves every account read: open_positions
        reads all accounts once per call instead of once per account. Nested blocks reuse the outer memo; the
        memo ends with the block, so every new block (e.g. each hedge-lock pass) reads fresh."""
        if _SNAP_MEMO.get() is not None:
            yield
            return
        tok = _SNAP_MEMO.set({})
        try:
            yield
        finally:
            _SNAP_MEMO.reset(tok)

    async def _snapshot(self) -> list[dict[str, Any]]:
        memo = _SNAP_MEMO.get()
        if memo is not None and "accounts" in memo:
            cached: list[dict[str, Any]] = memo["accounts"]
            return cached
        out = await self._read_snapshot()
        if memo is not None:
            memo["accounts"] = out
        return out

    async def _read_snapshot(self) -> list[dict[str, Any]]:
        data = await self.link.call("snapshot", {}, mutation=False)
        accts = data.get("accounts", [])
        if not isinstance(accts, list):
            raise BrokerError("ankhreflect: bad snapshot")
        return [a for a in accts if isinstance(a, dict)]

    async def _acct(self, acct: str) -> dict[str, Any]:
        for a in await self._snapshot():
            if str(a.get("name", "")).upper() == acct.upper():
                if a.get("error"):
                    raise BrokerError(f"{acct}: {str(a['error'])[:200]}")
                return a
        raise BrokerError(f"account {acct} not visible in NinjaTrader (AnkhReflect)")

    # ---------- reads ----------
    async def list_accounts(self) -> list[BrokerAccount]:
        out = []
        for a in await self._snapshot():
            nl, op = a.get("netLiq"), a.get("openPnl")
            bal = _d(nl) - _d(op) if nl is not None and op is not None else Decimal(0)
            out.append(BrokerAccount(str(a["name"]), str(a["name"]), bal))
        return out

    async def get_positions(self, acct: str) -> list[Position]:
        a = await self._acct(acct)
        return [
            Position(
                acct, self._symbol(str(p.get("symbol") or p.get("contract", ""))), int(p["netPos"]), _d(p["netPrice"])
            )
            for p in a.get("positions", [])
            if int(p.get("netPos", 0)) != 0
        ]

    async def get_orders(self, acct: str) -> list[Order]:
        a = await self._acct(acct)
        out = []
        for o in a.get("workingOrders", []):
            kind = {"limit": "LIMIT", "stop": "STOP", "stopmarket": "STOP", "market": "MARKET"}.get(
                str(o.get("orderType", "")).lower(), "LIMIT"
            )
            px = o.get("stopPrice") if kind == "STOP" else o.get("price")
            out.append(
                Order(
                    str(o["orderId"]),
                    acct,
                    self._symbol(str(o.get("symbol") or o.get("contract", ""))),
                    "BUY" if str(o.get("action", "")).lower() == "buy" else "SELL",
                    int(o["qty"]),
                    kind,  # type: ignore[arg-type]
                    _d(px) if px is not None else None,
                    "WORKING",
                    role="STOP" if kind == "STOP" else "TP" if kind == "LIMIT" else "ENTRY",
                )
            )
        return out

    async def get_balance(self, acct: str) -> Decimal:
        a = await self._acct(acct)
        if a.get("netLiq") is None or a.get("openPnl") is None:
            raise BrokerError(f"{acct}: no fresh pricing for open positions (P&L null)")
        return _d(a["netLiq"]) - _d(a["openPnl"])

    async def open_pnl(self, acct: str) -> Decimal:
        a = await self._acct(acct)
        if a.get("openPnl") is None:
            raise BrokerError(f"{acct}: open P&L unavailable")
        return _d(a["openPnl"])

    # ---------- writes ----------
    async def place_bracket(self, acct: str, req: BracketRequest) -> BracketAck:
        args: dict[str, Any] = {
            "account": acct,
            "contract": self.contract_for(req.symbol)
            if self.contract_for
            else self.tv_symbols.get(req.symbol, req.symbol),
            "action": "buy" if req.side == "BUY" else "sell",
            "qty": req.qty,
            "orderType": req.entry_type.lower(),
            "stopLoss": str(req.stop),
            "takeProfit": str(req.take_profit),
            "clOrdId": req.client_id[:64],
        }
        if req.add_on:
            args["addOn"] = True  # D196: same-direction add; the add-on still refuses any hedge
        if req.entry_type == "LIMIT":
            if req.limit_price is None:
                raise BrokerError("limit entry without a limit price")
            args["limitPrice"] = str(req.limit_price)
        # Code review 2026-12-08 #1: a market entry's fill frame arrives BEFORE this reply (the add-on waits for the
        # fill + protective submit). Its ids are the deterministic order names AR-<clOrdId>-E|S|T (NtBroker.cs), so
        # they are mapped before sending; an early fill is then booked as this bracket's ENTRY, never as EXTERNAL.
        cl = args["clOrdId"]
        pre = {f"AR-{cl}-E": "ENTRY", f"AR-{cl}-S": "STOP", f"AR-{cl}-T": "TP"}
        for oid, role in pre.items():
            self._roles[oid] = (f"AR-{cl}-E", role)
        r = await self.link.call("place_bracket", args, mutation=True)
        if not all(r.get(k) for k in ("orderId", "stopId", "tpId")):
            raise UnconfirmedError(f"bracket ack incomplete: {sorted(r)}")
        b, sl, tp = str(r["orderId"]), str(r["stopId"]), str(r["tpId"])
        if b != f"AR-{cl}-E":  # an add-on that names orders differently: only the reply's ids count
            for oid in pre:
                self._roles.pop(oid, None)
        self._roles.update({b: (b, "ENTRY"), sl: (b, "STOP"), tp: (b, "TP")})
        return BracketAck(b, b, sl, tp)

    def register_bracket(self, bracket_id: str, stop_order_id: str, tp_order_id: str) -> None:
        """Restart recovery: re-map recovered order ids so their fills are booked on the right trade."""
        if bracket_id:
            self._roles[bracket_id] = (bracket_id, "ENTRY")
            if stop_order_id:
                self._roles[stop_order_id] = (bracket_id, "STOP")
            if tp_order_id:
                self._roles[tp_order_id] = (bracket_id, "TP")

    async def modify_stop(self, acct: str, order_id: str, price: Decimal) -> bool:
        try:
            await self.link.call("modify_stop", {"account": acct, "orderId": order_id, "stopPrice": str(price)}, True)
        except BrokerError:
            return False
        # poll the read-back (~every verify_poll_s) up to verify_delay_s; accept only when it shows the new stop
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.verify_delay_s
        while True:
            await asyncio.sleep(max(0.0, min(self.verify_poll_s, deadline - loop.time())))
            try:
                orders = await self.get_orders(acct)
            except BrokerError:
                return False
            if any(o.order_id == order_id and o.price is not None and o.price == price for o in orders):
                return True
            if loop.time() >= deadline:
                return False

    async def cancel_all(self, acct: str) -> None:
        await self.link.call("cancel_all", {"account": acct}, mutation=True)

    async def cancel_entry(self, acct: str, bracket_id: str) -> None:
        """Cancels only the unfilled ENTRY order of a bracket (the add-on refuses protective orders)."""
        await self.link.call("cancel_order", {"account": acct, "orderId": bracket_id}, mutation=True)

    async def flatten(self, acct: str, symbol: str | None = None) -> None:
        """Whole account, or (symbol given) only that instrument's position and working orders."""
        args: dict[str, Any] = {"account": acct}
        if symbol is not None:
            args["contract"] = self.contract_for(symbol) if self.contract_for else self.tv_symbols.get(symbol, symbol)
        await self.link.call("flatten", args, mutation=True)

    async def order_status(self, acct: str, client_id: str) -> dict[str, Any]:
        """D244 read-only: what NinjaTrader has for AR-<client_id>-E/-S/-T (found, entryState, filledQty, avgPrice,
        stopId/stopState, targetId/targetState). For logs and notifications only: never a reason to resend."""
        return await self.link.call("order_status", {"account": acct, "clOrdId": client_id[:64]}, mutation=False)

    # ---------- streams ----------
    def _fill(self, f: dict[str, Any]) -> Fill | None:
        key = str(f.get("executionId") or "")
        if not key or key in self._seen or str(f.get("action", "")).lower() not in ("buy", "sell"):
            return None
        oid = str(f.get("orderId", ""))
        bracket, role = self._roles.get(oid, (None, "EXTERNAL"))
        try:
            at = datetime.fromisoformat(str(f["timestamp"]).replace("Z", "+00:00"))
            if at.tzinfo is None:
                at = at.replace(tzinfo=UTC)
            side: Side = "BUY" if str(f["action"]).lower() == "buy" else "SELL"
            fill = Fill(
                str(f["account"]), oid, bracket, role, self._symbol(str(f.get("symbol", ""))), side, int(f["qty"]),
                _d(f["price"]), at,
            )  # fmt: skip
        except (KeyError, ValueError, TypeError, BrokerError) as e:
            # not marked seen: a later history replay can still book it; the router surfaces the error
            raise BrokerError(f"ankhreflect: unreadable fill {key}") from e
        self._seen.add(key)  # only after it parsed, so a bad frame is never lost for good
        return fill

    async def stream_fills(self) -> AsyncIterator[Fill]:
        while True:
            msg = await self.link.fills.get()
            if msg.get("type") == "history":
                batch = list(msg.get("fills", []))
                if not self._started:  # executions on the books at start are history, EXCEPT fills of brackets
                    self._started = True  # restored from the DB (register_bracket): those may have closed a trade
                    for f in batch:  # while Paytience was down, so they are applied (dedup keeps them once)
                        if str(f.get("orderId", "")) in self._roles:
                            if (x := self._fill(f)) is not None:
                                yield x
                        elif f.get("executionId"):
                            self._seen.add(str(f["executionId"]))
                    continue
                for f in batch:  # reconnect: anything missed during the gap is applied now (dedup keeps it once)
                    if (x := self._fill(f)) is not None:
                        yield x
                continue
            if (x := self._fill(msg)) is not None:
                yield x

    async def stream_pnl(self) -> AsyncIterator[PnlUpdate]:
        while True:
            m = await self.link.pnl.get()
            if m.get("netLiq") is None or m.get("openPnl") is None or not m.get("account"):
                continue
            nl, op = _d(m["netLiq"]), _d(m["openPnl"])
            yield PnlUpdate(str(m["account"]), nl - op, op, datetime.now(UTC))  # receive time: PC clock may drift

    async def health(self) -> AdapterHealth:
        if not self.link.connected:
            return AdapterHealth(False, "AnkhReflect add-on not connected")
        try:
            await self.link.call("status", {}, mutation=False)
        except BrokerError as e:
            return AdapterHealth(False, str(e))
        return AdapterHealth(True, f"ankhreflect {self.link.version}".strip())


def _leftovers(accounts: list[dict[str, Any]]) -> dict[str, list[str]]:
    """account -> AR-...-S / AR-...-T orders still working on a contract the account is FLAT in. Orders not named AR-
    and any contract with a position are never listed."""
    out: dict[str, list[str]] = {}
    for a in accounts:
        if a.get("error"):
            continue
        held = {
            str(p.get("contract"))
            for p in a.get("positions") or []
            if isinstance(p, dict) and p.get("netPos") not in (0, None)
        }
        ids = [
            str(o["orderId"])
            for o in a.get("workingOrders") or []
            if isinstance(o, dict)
            and str(o.get("orderId", "")).startswith("AR-")
            and str(o.get("orderId", "")).endswith(("-S", "-T"))
            and str(o.get("contract")) not in held
        ]
        if ids:
            out[str(a.get("name", ""))] = ids
    return out


async def sweep_leftover_protective(
    link: AnkhLink, notify: Callable[[str, str, str, str], None], confirm_delay_s: float = 2.0
) -> dict[str, list[str]]:
    """D244: NinjaTrader simulates OCO on the PC, so if it dies after a target fills the stop can stay working at the
    broker. Cancels AR-...-S/-T orders on a contract the account is FLAT in, with the existing cancel_order op (the
    add-on re-checks flat itself and refuses otherwise). Seen in TWO snapshots `confirm_delay_s` apart so a stop
    submitted a moment before the position shows up is never touched. Sim and live alike. Every outcome is logged and
    notified (error level); a failure blocks nothing else and never raises. Returns account -> cancelled ids."""
    import structlog

    log = structlog.get_logger()
    done: dict[str, list[str]] = {}
    try:
        first = _leftovers(await _accounts(link))
        if not first:
            return done
        await asyncio.sleep(confirm_delay_s)
        second = _leftovers(await _accounts(link))
    except Exception as e:  # read failed: nothing cancelled; say so (never silent)
        log.error("ankh.leftover_check_failed", error=str(e)[:200])
        notify("error", "Leftover-order check failed", f"Could not read NinjaTrader orders: {str(e)[:200]}", "broker")
        return done
    for acct, ids in first.items():
        confirmed = [i for i in ids if i in second.get(acct, [])]
        ok: list[str] = []
        failed: list[str] = []
        failed_ids: list[str] = []
        for oid in confirmed:
            try:
                await link.call("cancel_order", {"account": acct, "orderId": oid}, mutation=True)
                ok.append(oid)
            except Exception as e:
                log.error("ankh.leftover_cancel_failed", account=acct, order=oid, error=str(e)[:200])
                failed.append(f"{oid} ({str(e)[:120]})")
                failed_ids.append(oid)
        if failed:  # a second sweep or a flatten may have cancelled it first: re-read before calling it NOT cancelled
            try:
                still = _leftovers(await _accounts(link)).get(acct, [])
                gone = [f for f, oid in zip(failed, failed_ids, strict=True) if oid not in still]
                ok += [oid for oid in failed_ids if oid not in still]
                failed = [f for f in failed if f not in gone]
            except Exception as e:
                log.error("ankh.leftover_recheck_failed", error=str(e)[:200])
        if ok:
            done[acct] = ok
        if ok or failed:
            log.error("ankh.leftover_protective", account=acct, cancelled=ok, failed=failed)
            body = f"{acct} was flat but still had working stop/target orders."
            if ok:
                body += f" Cancelled: {', '.join(ok)}."
            if failed:
                body += f" NOT cancelled, check NinjaTrader/Tradovate now: {', '.join(failed)}."
            notify("error", "Leftover protective orders on a flat account", body, "broker")
    return done


async def _accounts(link: AnkhLink) -> list[dict[str, Any]]:
    data = await link.call("snapshot", {}, mutation=False)
    accts = data.get("accounts", [])
    if not isinstance(accts, list):
        raise BrokerError("ankhreflect: bad snapshot")
    return [a for a in accts if isinstance(a, dict)]
