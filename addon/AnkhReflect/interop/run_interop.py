"""A3 interop: the REAL Paytience backend (/api/ankh/ws) + the REAL AnkhReflectAdapter against the C# add-on Core.

The C# side is addon/AnkhReflect/interop (RelayClient + CommandDispatcher + in-memory FakeBroker).
Run with one command from the repo root:   bash addon/AnkhReflect/interop/run.sh
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import socket
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "backend"))

import uvicorn  # noqa: E402
from pydantic import SecretStr  # noqa: E402

from app.crypto import Vault, new_master_key  # noqa: E402
from app.execution.adapters.ankhreflect import AnkhReflectAdapter  # noqa: E402
from app.execution.adapters.base import BracketRequest, BrokerError  # noqa: E402
from app.execution.adapters.crosstrade import UnconfirmedError  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import ApiCredential  # noqa: E402
from app.settings import REPO_ROOT, Settings  # noqa: E402

SECRET = "interop-secret-" + "x" * 30
ACCT = "LTP100K1"
DLL = os.environ.get("INTEROP_DLL") or str(HERE / "bin" / "Release" / "net8.0" / "Interop.dll")
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(cond), detail))
    print(f"  {'ok  ' if cond else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not cond else ""), flush=True)


async def until(cond, timeout: float = 8.0, what: str = "condition") -> None:
    end = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < end:
        if cond():
            return
        await asyncio.sleep(0.02)
    if not cond():
        raise TimeoutError(f"timeout waiting for {what}")


class Addon:
    """The C# process. Reads its stdout in the background; commands go in over stdin."""

    def __init__(self, url: str, secret: str, backoff_ms: int = 300) -> None:
        self.url, self.secret, self.backoff_ms = url, secret, backoff_ms
        self.lines: list[str] = []
        self.proc: asyncio.subprocess.Process | None = None

    async def start(self) -> None:
        dotnet = os.path.expanduser("~/.dotnet/dotnet")
        exe = dotnet if os.path.exists(dotnet) else "dotnet"
        self.proc = await asyncio.create_subprocess_exec(
            exe, DLL, "--url", self.url, "--secret", self.secret, "--accounts", ACCT, "--backoff-ms", str(self.backoff_ms),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        )  # fmt: skip
        asyncio.create_task(self._pump())

    async def _pump(self) -> None:
        assert self.proc and self.proc.stdout
        async for raw in self.proc.stdout:
            self.lines.append(raw.decode().rstrip())

    async def cmd(self, text: str) -> None:
        assert self.proc and self.proc.stdin
        before = len(self.lines)
        self.proc.stdin.write((text + "\n").encode())
        await self.proc.stdin.drain()
        verb = text.split()[0]
        await until(lambda: any(ln in (f"OK {verb}",) or ln.startswith(f"ERR {verb}") for ln in self.lines[before:]), 8, text)

    def saw(self, needle: str) -> bool:
        return any(needle in ln for ln in self.lines)

    async def stop(self) -> None:
        if self.proc and self.proc.returncode is None:
            try:
                self.proc.stdin.write(b"quit\n")  # type: ignore[union-attr]
                await asyncio.wait_for(self.proc.wait(), 5)
            except Exception:
                with contextlib.suppress(ProcessLookupError):
                    self.proc.kill()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ankh-interop-"))
    settings = Settings(
        database_url=f"sqlite:///{tmp / 'interop.db'}",
        master_key=SecretStr(new_master_key()),
        webhook_secret=SecretStr("wh-secret-0123456789abcdef"),
        rules_path=REPO_ROOT / "config" / "rules" / "lucid_daily_25k.yaml",
        web_dist=tmp / "no-dist",
        ta_python=str(tmp / "missing-python"),
        scheduler_enabled=False,
    )
    app = create_app(settings)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="on"))
    serving = asyncio.create_task(server.serve())
    await until(lambda: server.started, 20, "backend start")
    url = f"ws://127.0.0.1:{port}/api/ankh/ws"
    link = app.state.ankh_link
    addon: Addon | None = None
    extra: list[Addon] = []
    consumers: list[asyncio.Task] = []
    try:
        print("1. pairing refusals")
        a0 = Addon(url, SECRET)
        extra.append(a0)
        await a0.start()
        await until(lambda: a0.proc.returncode is not None, 10, "exit on 4403")  # type: ignore[union-attr]
        check("no secret saved in Paytience -> close 4403, add-on stops for good", a0.saw("FATAL 4403") and a0.proc.returncode == 3)  # type: ignore[union-attr]

        with app.state.sessionmaker() as s:  # the user saved the pairing secret on the Connections page
            blob = Vault(settings.master_key.get_secret_value()).seal({"token": SECRET})
            s.add(ApiCredential(provider="ankhreflect", ciphertext=blob, status="saved", updated_at=datetime.now(UTC)))
            s.commit()

        a1 = Addon(url, "wrong-" + "y" * 40)
        extra.append(a1)
        await a1.start()
        await until(lambda: a1.proc.returncode is not None, 10, "exit on 4401")  # type: ignore[union-attr]
        check("wrong secret -> close 4401, add-on stops and does not reconnect", a1.saw("FATAL 4401") and a1.proc.returncode == 3)  # type: ignore[union-attr]
        check("wrong secret never attaches", not link.connected and link.disconnects == 0)
        check("the secret never appears in the add-on's output", not any(SECRET in ln or "yyyy" in ln for ln in a1.lines + a0.lines))

        print("2. pairing + adapter")
        adapter = AnkhReflectAdapter(link, {"MNQ": "MNQ1!", "MGC": "MGC1!"}, contract_for=lambda s: f"{s}Z6", verify_delay_s=0.2)
        fills: list = []
        pnls: list = []

        async def eat_fills() -> None:
            async for f in adapter.stream_fills():
                fills.append(f)

        async def eat_pnl() -> None:
            async for p in adapter.stream_pnl():
                pnls.append(p)

        consumers += [asyncio.create_task(eat_fills()), asyncio.create_task(eat_pnl())]
        addon = Addon(url, SECRET)
        await addon.start()
        await until(lambda: link.connected, 10, "pairing")
        check("correct secret pairs", link.connected and link.version == "interop-0.1" and link.accounts == [ACCT], f"{link.version} {link.accounts}")
        await until(lambda: adapter._started, 5, "first history batch")
        check("first history batch (empty) consumed as history", fills == [])

        h = await adapter.health()
        check("health() ok through the status op", h.ok, h.detail if hasattr(h, "detail") else str(h))
        accts = await adapter.list_accounts()
        check("list_accounts reads the snapshot", [(a.name, a.balance) for a in accts] == [(ACCT, D("25000"))], str(accts))
        check("flat account has no positions / orders", await adapter.get_positions(ACCT) == [] and await adapter.get_orders(ACCT) == [])

        print("3. bracket, snapshot, stop move, fill, P&L")
        req = BracketRequest("trade-0001", "MNQ", "BUY", 2, stop=D("19900.25"), take_profit=D("20150"))
        ack = await adapter.place_bracket(ACCT, req)
        check("place_bracket returns entry/stop/tp ids", (ack.bracket_id, ack.stop_order_id, ack.tp_order_id) == ("AR-trade-0001-E", "AR-trade-0001-S", "AR-trade-0001-T"), str(ack))
        await until(lambda: len(fills) >= 1, 5, "entry fill")
        f = fills[0]
        check("entry fill arrives through the socket, mapped ENTRY on the bracket", (f.role, f.bracket_id, f.side, f.qty, f.price, f.symbol) == ("ENTRY", ack.bracket_id, "BUY", 2, D("20000"), "MNQ"), str(f))
        pos = await adapter.get_positions(ACCT)
        check("get_positions: MNQ long 2 @ 20000", [(p.symbol, p.qty, p.avg_price) for p in pos] == [("MNQ", 2, D("20000"))], str(pos))
        orders = await adapter.get_orders(ACCT)
        by_role = {o.role: o for o in orders}
        check("get_orders: STOP @19900.25 and TP @20150, both SELL x2", set(by_role) == {"STOP", "TP"} and by_role["STOP"].price == D("19900.25") and by_role["TP"].price == D("20150") and all(o.side == "SELL" and o.qty == 2 for o in orders), str(orders))

        moved = await adapter.modify_stop(ACCT, ack.stop_order_id, D("20000"))
        check("modify_stop verified by a fresh snapshot (move to break even)", moved is True)
        after = {o.role: o for o in await adapter.get_orders(ACCT)}
        check("snapshot shows the new stop price", after["STOP"].price == D("20000"))
        bad = await adapter.modify_stop(ACCT, "AR-nope-S", D("20001"))
        check("modify_stop on an unknown order returns False", bad is False)

        await addon.cmd("price 20010")
        await until(lambda: pnls and pnls[-1].open_pnl == D("40"), 8, "pnl push")
        check("P&L pushed (open +40 = 10 pts x 2 x $2), balance = netLiq - open", pnls[-1].open_pnl == D("40") and pnls[-1].balance == D("25000"), str(pnls[-1]))
        check("open_pnl() read from the snapshot agrees", await adapter.open_pnl(ACCT) == D("40"))

        try:
            await adapter.cancel_entry(ACCT, ack.stop_order_id)
            refused = False
        except BrokerError as e:
            refused = not isinstance(e, UnconfirmedError)
        check("cancel_entry refuses a protective order (known refusal, not unconfirmed)", refused)
        check("protective orders still in place", len(await adapter.get_orders(ACCT)) == 2)

        try:
            await adapter.place_bracket(ACCT, req)
            dup = False
        except BrokerError as e:
            dup = not isinstance(e, UnconfirmedError)
        check("same client id again is refused by the add-on, position unchanged", dup and (await adapter.get_positions(ACCT))[0].qty == 2)

        st = await adapter.order_status(ACCT, "trade-0001")
        check("order_status (read-only): entry Filled 2 @ 20000, stop + target Working", (st["found"], st["entryState"], st["filledQty"], st["avgPrice"], st["stopState"], st["targetState"]) == (True, "Filled", 2, "20000", "Working", "Working"), str(st))

        print("4. reconnect replays the history batch")
        await addon.cmd("ext LTP100K1 Buy 1 20011")
        await until(lambda: len(fills) >= 2, 5, "external fill")
        check("a fill made by hand in NinjaTrader arrives as EXTERNAL", fills[1].role == "EXTERNAL" and fills[1].qty == 1, str(fills[1]))
        n_before, dis_before = len(fills), link.disconnects
        await addon.cmd("gapfill LTP100K1 Sell 1 20012")
        await until(lambda: link.disconnects > dis_before, 5, "server sees the drop")
        await until(lambda: link.connected, 10, "reconnect")
        await until(lambda: len(fills) > n_before, 5, "gap fill replayed")
        await asyncio.sleep(0.5)
        gap = fills[n_before:]
        check("reconnect: ONLY the fill from the gap is applied (earlier fills deduped by executionId)", len(gap) == 1 and gap[0].side == "SELL" and gap[0].price == D("20012"), str(gap))
        check("after reconnect commands work again", (await adapter.get_positions(ACCT))[0].qty == 2)
        check("add-on logged the reconnect", addon.saw("STATE Connected"))

        print("5. flatten")
        await adapter.flatten(ACCT)
        await until(lambda: any(x.side == "SELL" and x.qty == 2 for x in fills[n_before + 1 :]), 5, "flatten fill")
        check("flatten closes the position and removes orders", await adapter.get_positions(ACCT) == [] and await adapter.get_orders(ACCT) == [])

        print("6. add-on gone")
        await addon.stop()
        await until(lambda: not link.connected, 5, "detach")
        try:
            await adapter.get_positions(ACCT)
            closed = False
        except BrokerError:
            closed = True
        try:
            await adapter.flatten(ACCT)
            closed = False
        except BrokerError as e:
            closed = closed and not isinstance(e, UnconfirmedError)
        check("add-on stopped: reads and mutations fail closed, nothing is sent", closed)
    finally:
        for c in consumers:
            c.cancel()
        for a in [addon, *extra]:
            if a:
                await a.stop()
        server.should_exit = True
        await serving
    bad = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(bad)} passed, {len(bad)} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
