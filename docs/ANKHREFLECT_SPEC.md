# AnkhReflect — homemade order bridge (D194, user 2026-12-04)

AnkhReflect replaces CrossTrade Pro as the app's broker route to Lucid Tradovate accounts. It is a **clean-room
rebuild**: written only from the app's own adapter contract (`execution/adapters/base.py`, the current
`crosstrade.py` behaviour) and NinjaTrader's public NinjaScript documentation. No CrossTrade code is decompiled or
copied (non-negotiable 6).

## Why NinjaTrader
- Tradovate does not issue API keys to prop or evaluation accounts (D19).
- The only routes without NinjaTrader go through Tradovate-approved partners such as CrossTrade, TradersPost and
  PickMyTrade. A homemade app cannot become one of these.
- NinjaTrader 8 logs into the Lucid Tradovate account with the credentials Lucid issued. The user types them into
  NinjaTrader on their own PC; they never reach Paytience (non-negotiable 2).

## Pieces
1. **NinjaTrader add-on** (C#, phase A3), running inside NinjaTrader 8 on the user's Windows PC or a Windows VPS.
   It connects **out** to Paytience, so no port is opened on the PC.
2. **Relay endpoint** in Paytience: `wss://<app>/api/ankh/ws`. It accepts exactly one add-on at a time.
3. **`AnkhReflectAdapter`** (`execution/adapters/ankhreflect.py`). It implements the same `BrokerAdapter` contract as
   CrossTrade, so every safety check stays unchanged: the live checklist, read-back, the kill switch, flatten on
   error, and pauses that never resume on their own.
4. **TradingView** stays unchanged. It is the signal source (webhooks), and the user watches and trades by hand in
   its Tradovate panel on the same account.

## Pairing
- The user makes a random secret of at least 32 characters and saves it on the Connections page under
  "AnkhReflect". It is stored encrypted, write-only, and never returned or logged (D3).
- The same secret goes into the add-on's settings.
- The first frame on the socket must be `{"type":"hello","token":…,"version":…,"accounts":[…]}`. Rejections:
  - wrong token, compared in constant time: close 4401;
  - no secret saved: close 4403;
  - a second add-on while one is connected: close 4409.
  - the SAME add-on process reconnecting (same `instanceId` in hello): the old socket is replaced at once and closed with 4410
    (retryable; its pending mutations become unconfirmed). After its own drop the add-on retries a 4409 10 × 2 s before stopping.

## Protocol (JSON text frames)

### Paytience → add-on
`{"type":"cmd","id":"<uuid>","op":<op>,"args":{…}}`

| op | args | result |
|---|---|---|
| `snapshot` | – | `{"accounts":[{"name","netLiq","openPnl","positions":[{"symbol","contract","netPos","netPrice"}],"workingOrders":[{"orderId","symbol","contract","action","qty","orderType","price","stopPrice"}]}]}` |
| `place_bracket` | `account, contract, action (buy/sell), qty, orderType (market/limit), limitPrice?, stopLoss, takeProfit, clOrdId, addOn?` | `{"orderId","stopId","tpId"}`; refused (`unknown:false`, "duplicate clOrdId") when `AR-<clOrdId>-E` already exists in the account's orders or today's executions (D244, survives a restart) |
| `modify_stop` | `account, orderId, stopPrice` | `{}` (command ack only; Paytience verifies with a snapshot) |
| `cancel_all` | `account` | `{}` |
| `cancel_order` | `account, orderId` | `{}` (an unfilled entry, or a leftover `AR-…-S/-T` on an instrument the account is FLAT in (D244); any other protective order is refused) |
| `order_status` | `account, clOrdId` | `{"found","entryState","filledQty","avgPrice","stopId","stopState","targetId","targetState"}` (READ-ONLY, never under the mutation lock; D244: used only for logs/notices after an unconfirmed place) |
| `flatten` | `account, contract?` | `{}` (with `contract`: only that contract's position and working orders; other instruments stay open) |
| `status` | – | `{"connected":bool,"accounts":[…]}` |

### Add-on → Paytience
- Reply to a command: `{"type":"reply","id":…,"ok":true,"result":{…}}` or
  `{"type":"reply","id":…,"ok":false,"error":"…","unknown":bool}`. `unknown` = true means the add-on cannot tell
  whether the broker acted.
- Pushed events:
  - `{"type":"history","fills":[…]}`: the session's fills so far, sent right after `hello`. After a Paytience start
    they are history and are not booked. After a reconnect, any fill not seen yet is applied, so nothing done
    during the gap is lost.
  - `{"type":"fill","account","executionId","orderId","symbol","action":"Buy|Sell","qty","price","timestamp"}`
  - `{"type":"pnl","account","netLiq","openPnl","timestamp"}`
  - `{"type":"ping"}`
- Health check (app → add-on): every 5 s Paytience sends `{"type":"ping","t":<ms>}`; the add-on answers
  `{"type":"pong","t":<same>}` and Paytience records the round trip as `addon_rtt_ms` (latency board + Live panel).
  Paytience treats a link silent for 15 s as not connected; the add-on aborts and reconnects when it has received no
  frame for 15 s, but only after the app has pinged on that connection (an older app sends no ping, so the watchdog stays
  off and mixed versions keep working). Reconnect backoff has ±20 % jitter.

## Add-on brackets (D196)
- Default: the add-on refuses a bracket while the account has a position or any working order on that instrument.
- `addOn: true` (Paytience sets it on a Drawdown Guard leg B, and on a new trade beside an open SAME-direction trade on
  that account + symbol, e.g. D145 / D181, which risk code already approved): allowed only beside a same-direction
  position and AnkhReflect's own orders. An opposite position, an opposite working entry, or any order not placed by
  AnkhReflect refuses it. It never permits a hedge. Rule: `Core/BracketGuard.cs`.

## Error rules (same as CrossTrade, D-review fixes)
- Not connected:
  - a read raises `BrokerError`;
  - a mutation raises `BrokerError` and is **not** sent, so nothing happened.
- A mutation that times out, loses the socket before its reply, gets `unknown:true`, or gets an unreadable reply
  raises `UnconfirmedError`. It is never resent blind; the caller pauses and reconciles.
- `ok:false` without `unknown` raises `BrokerError`.
- `modify_stop` returns True only after a snapshot shows the new stop price on that order.
- A `place_bracket` ack without all three ids raises `UnconfirmedError`.
- Fills are deduplicated by `executionId`. The first `history` batch after a Paytience start is history; later batches recover gaps.
- Stale P&L: the watchdog's existing `pnl_age` check applies. The add-on pushes `pnl` at least every 5 s.
- No silent failures: every disconnect is logged and raises a UI notice through the existing broker-error paths.

## Live gating
- AnkhReflect counts as `broker_connected` only while the add-on is connected with the saved secret.
- If **both** CrossTrade and AnkhReflect are saved, no live broker is attached. A banner asks the user to remove one,
  so it is never ambiguous which bridge sends orders.
- Accounts stay PAPER until the full Live-Readiness Checklist passes (non-negotiable 5). Nothing here weakens it.
- D236 (owner 2026-12-14): the AnkhReflect-only wait ("paper until the Sim tests A4 pass") is REMOVED. AnkhReflect counts as
  `broker_connected` as soon as the add-on is connected; the general checklist, typed phrase and Settings toggle still apply.

## Phases
| Phase | Scope | Tested |
|---|---|---|
| A1 | This spec | – |
| A2 | Relay endpoint, adapter, Connections card, live wiring, tests against a fake add-on | here (CI) |
| A3 | NinjaTrader 8 add-on (C#) | the user's Windows PC: NinjaTrader Sim accounts |
| A4 | Lost-connection and restart tests, paper run beside the app | the user's PC |
| A5 | ~~Counts toward the live checklist only after A4 passes~~ removed by the owner (D236): counts as soon as connected | app |
