"""D197: Paytience-driven AnkhReflect bridge test, against a stateful fake NinjaTrader add-on over the real relay."""

from __future__ import annotations

import asyncio
from decimal import Decimal as D
from typing import Any

from app.execution.adapters.ankhreflect import AnkhLink, AnkhReflectAdapter
from app.execution.bridge_test import account_allowed, run_bridge_test
from tests.unit.test_ankhreflect_adapter import FakeAddon

ACCT = "Playback101"


class FakeNT:
    """Minimal NinjaTrader: market fills at `px`, OCO stop + target per bracket, add-on guard like Core/BracketGuard."""

    def __init__(self, px: str = "27000", hedge_bug: bool = False) -> None:
        self.px, self.net, self.orders, self.hedge_bug = D(px), 0, [], hedge_bug
        self.flattens = 0

    def snapshot(self) -> dict[str, Any]:
        pos = (
            [{"symbol": "MNQ", "contract": "MNQ 12-26", "netPos": self.net, "netPrice": str(self.px)}]
            if self.net
            else []
        )
        return {"accounts": [{"name": ACCT, "netLiq": "100000", "openPnl": "0", "positions": pos,
                              "workingOrders": list(self.orders)}]}  # fmt: skip

    def __call__(self, op: str, a: dict[str, Any]) -> dict[str, Any]:
        if op == "snapshot":
            return {"ok": True, "result": self.snapshot()}
        if op == "place_bracket":
            buy = a["action"] == "buy"
            if self.net and not a.get("addOn"):
                return {"ok": False, "error": "already has a position", "unknown": False}
            if a.get("addOn") and self.net and (self.net > 0) != buy and not self.hedge_bug:
                return {"ok": False, "error": "has an opposite position; add-on refused (no hedging)", "unknown": False}
            self.net += 1 if buy else -1
            cid, exit_ = a["clOrdId"], "Sell" if buy else "Buy"
            self.orders += [
                {"orderId": f"AR-{cid}-S", "symbol": "MNQ", "action": exit_, "qty": 1, "orderType": "Stop", "stopPrice": a["stopLoss"]},  # noqa: E501
                {"orderId": f"AR-{cid}-T", "symbol": "MNQ", "action": exit_, "qty": 1, "orderType": "Limit", "price": a["takeProfit"]},  # noqa: E501
            ]  # fmt: skip
            return {"ok": True, "result": {"orderId": f"AR-{cid}-E", "stopId": f"AR-{cid}-S", "tpId": f"AR-{cid}-T"}}
        if op == "modify_stop":
            for o in self.orders:
                if o["orderId"] == a["orderId"]:
                    o["stopPrice"] = a["stopPrice"]
            return {"ok": True, "result": {}}
        if op == "cancel_all":
            if not self.net:
                self.orders = []
            return {"ok": True, "result": {"keptProtective": len(self.orders)}}
        if op == "flatten":
            self.flattens += 1
            self.net, self.orders = 0, []
            return {"ok": True, "result": {}}
        return {"ok": False, "error": "unknown op", "unknown": False}


def _run(nt: FakeNT, account: str = ACCT) -> tuple[Any, FakeAddon]:
    link = AnkhLink(call_timeout_s=1)
    addon = FakeAddon(link, nt)
    assert link.attach(addon.send, "0.1", [ACCT])
    ad = AnkhReflectAdapter(link, {"MNQ": "MNQ"}, contract_for=lambda s: f"{s}Z6", verify_delay_s=0)

    async def no_sleep(_: float) -> None:
        await asyncio.sleep(0)

    r = asyncio.run(run_bridge_test(ad, account, D("27000"), wait_s=0.01, sleep=no_sleep))
    return r, addon


def test_only_sim_and_playback_accounts():
    assert account_allowed("Sim101") and account_allowed("sim102") and account_allowed("Playback101")
    for n in ("LTP100K1", "LucidSim", "", "Playback102", "1Sim101"):
        assert not account_allowed(n), n


def test_full_pass_through_the_real_relay_including_add_on():
    nt = FakeNT()
    r, addon = _run(nt)
    assert r.passed, r.steps
    assert r.steps[-1].startswith("ALL ") and not any(s.startswith("FAIL") for s in r.steps)
    sent = [m["args"] for m in addon.sent if m["op"] == "place_bracket"]
    assert [s.get("addOn", False) for s in sent] == [False, True, True, False]  # L1, L2 add-on, H1 refused, S1
    assert all(s["contract"] == "MNQZ6" for s in sent)
    assert nt.net == 0 and not nt.orders


def test_lucid_account_is_refused_and_nothing_is_sent():
    r, addon = _run(FakeNT(), account="LTP100K1")
    assert not r.passed and r.steps[0].startswith("REFUSED") and addon.sent == []


def test_an_accepted_hedge_fails_the_test_and_flattens():
    nt = FakeNT(hedge_bug=True)
    r, _ = _run(nt)
    assert not r.passed
    assert any("opposite add-on must be refused" in s for s in r.steps)
    assert r.steps[-1].startswith("Flattened") and nt.net == 0
