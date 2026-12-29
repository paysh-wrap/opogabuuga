# Money-path code review (read-only, gstack-style whole-module review, 2026-12-08)

No code or config was changed. Proof tests (throwaway, outside the repo):
`/tmp/claude-0/s/075986017487/scratchpad/review_tests/test_race.py` and `test_partial.py` (both FAIL = bug confirmed).
Not covered in depth: risk/checks.py, consistency.py, fast_pass.py, hedge_lock.py, sizing.py, mll_tracker.py were read; no defect found there.

## Confirmed findings (most severe first)

1. HIGH - AnkhReflect entry fill is booked as EXTERNAL (race), so the trade loses its entry.
   `backend/app/execution/adapters/ankhreflect.py:301` registers `_roles` only AFTER the place_bracket reply; the add-on pushes the entry
   fill frame BEFORE the reply (NtBroker waits for the fill + protective submit before it answers). `_fill` (line 341) then
   resolves `(None, "EXTERNAL")` and marks the execution seen (line 354), so it is never re-mapped.
   Outcome: `leg.entry` stays None, so `OrderManager.on_bar` skips management (profit lock, trails, BE), `pnl()` books 0 for the leg
   (`order_manager.py:100`), and any flatten runs `_cancel_entries -> cancel_unfilled` which treats the filled leg as an unfilled
   entry: `cancel_all`, trade popped, CANCELLED, Trade row deleted while the position is open.
   Proof: test_race.py shows `role='EXTERNAL', bracket_id=None` for a fill that arrives 50 ms before the reply.
   Fix: pre-register `_roles` from the deterministic names (`AR-<clean clOrdId>-E/-S/-T`) before sending the command (drop on failure), or buffer unmatched fills and re-resolve in `place_bracket`.
   Applies as soon as AnkhReflect carries live orders.

2. HIGH - Live P&L cache is never checked for age, so MLL / DLL / kill switch run blind on stale data.
   `router.py:122` `get_balance` and `open_pnl` return the last pushed `_live_pnl` forever; `pnl_age` (router.py:135) is defined but never called anywhere
   (the add-on's own comment says "pnl_age watchdog then trips": no such watchdog exists). If the add-on or NinjaTrader's Tradovate
   connection drops, `_monitor` keeps evaluating frozen numbers: no NO_LIVE_PNL pause, no kill switch, an open position unwatched.
   Fix: treat `pnl_age > ~15 s` as BrokerError in `_equity`/`open_pnl` (-> NO_LIVE_PNL pause + banner) and alert.

3. MEDIUM-HIGH - Partial exit fills close the whole trade.
   `order_manager.py:289` `on_fill` ignores `Fill.qty` for STOP/TP/ENTRY roles: the first partial execution sets `leg.closed=True`, `t.closed` -> CLOSED,
   the trade is deleted from `om.trades` while contracts remain open at the broker (their resting OCO still works but is untracked, P&L booked at the first partial price).
   Entry side (line 285): each partial ENTRY overwrites `leg.entry` with the LAST partial price (not the average) and re-runs `_entries_done` (duplicate OPENED / RR check).
   Proof: test_partial.py (2-lot leg, 1-lot TP fill -> CLOSED).
   Fix: accumulate filled qty per leg per role; close the leg only when qty >= leg.qty; use a qty-weighted entry average.

4. MEDIUM - Unverified exit books $0 and counts as a WIN.
   `controller.py:1939` (`retry_closing`, after CLOSE_GRACE_S=60) -> `_close_trade` with legs that have no exit: `pnl()` = 0, `row.pnl_usd=0`,
   then `consecutive_losses = 0; win_streak += 1` (`_close_trade` else-branch). A losing flatten whose exit fill was lost resets the
   2-loss day stop / streak floor and understates `day_profit` for consistency. Fix: on unverified close, derive P&L from the balance delta (or flag the day
   `unverified` and do NOT reset the loss streak).

5. MEDIUM - Emergency flatten of a failed second leg wipes sibling trades' tracking.
   `order_manager.py:258/221` `_emergency_flatten` calls account-wide `adapter.flatten` when leg B (or any add-on / D181 / D184 leg) fails to place. Any OTHER
   tracked trade on that account (not `closing`) stays in `om.trades` as a phantom: broker flat, no exit fill matches (`_closing_fill` needs `closing`),
   so `POSITION_OPEN` blocks the account and `inflight_positions` feeds the household hedge lock until the 16:40 flatten + 60 s grace (then item 4 applies).
   Also, the failed trade's day-trade counter is not incremented although fills occurred (`_one`, only on success).
   Fix: after a successful emergency flatten, mark every tracked trade of that account `closing="EMERGENCY_FLATTEN"`.

6. MEDIUM - No periodic reconcile.
   `controller.reconcile` runs only from the pre-flight (`api/automation.py:100`); `watchdog_tick` has no position-vs-broker check. A phantom/orphan
   position (items 1, 3, 5, or an add-on emergency flatten after a rejected protective order) is not detected during the session, only at 16:40.
   Fix: add reconcile (armed accounts + accounts with trades) to `watchdog_tick`, pause on mismatch (existing behaviour).

7. MEDIUM - Ack returned for an unprotected market entry after 3 s.
   `NtBroker.cs:389`: if fill + protective submit take > 3 s, `PlaceBracketAsync` acks OK anyway; Paytience's `open_trade` never verifies that a STOP order exists
   after the ack (`order_manager.py` place loop), so a slow NT leaves a naked position until the add-on reports a failure. Fix: after an ack, read
   `get_orders` once and flatten if the `-S` order is missing after N seconds.

8. LOW-MEDIUM - Live fill drain is outside the controller lock.
   `controller.py:1541` `process_live_fills` calls `drain_live()` BEFORE `async with self.lock`; another lock holder can drain and apply later fills first
   (`strategy_exit`, `_flatten_account` call `drain_fills`), so an exit fill can be applied before its ENTRY fill (`leg.entry=None` -> P&L 0).
   Fix: drain inside the lock.

9. LOW - Live fills carry no fee.
   `ankhreflect.py:_fill` builds `Fill` without `fee` (default 0), so `OpenTrade.pnl()` and day_profit / consistency tracking are overstated by the round-turn commission on live accounts.
   Fix: apply `inst.fee_rt * qty` when the adapter reports no fee.

10. LOW - `_close_trade` early return leaves a tracked trade forever.
    `controller.py:1629`: `row is None or a is None` returns before the trade is removed from `om.trades`; `retry_closing` then re-notifies "Exit fill missing" every watchdog tick and the trade keeps blocking the account.
    Fix: delete from `om.trades` before returning.

11. LOW - `delete_account` (D202/D210) takes no controller lock and checks neither pending broker positions nor in-flight orders (`api/automation.py:343`).
    Only `armed` and `om.trades` are checked; a real, disarmed account that holds an untracked broker position can be deleted. Fix: take `controller.lock`, require flat broker position.

12. LOW - Router fill pump only restarts on `BrokerError`.
    `router.py:74` `_pump_fills` catches only BrokerError; any other exception from the stream (e.g. an `AttributeError` on a malformed frame) ends the task silently and live fills stop being applied. Fix: catch Exception, log + notify, continue.

## Checked and found OK
- BracketGuard (D196) refuses opposite-position / opposite-entry add-ons; add_on only set for legs i>0 or same-direction stacking.
- D204 pre-flight BrokerError handling, D205 `armed_selected_only` (includes accounts holding our trades), D206 update block (still blocks armed / tracked accounts).
- update_mll intraday/EOD/lock logic; kill switch + DLL monitor ordering; flat_time / hard flat retry and FLATTEN_FAILED pause; hedge_lock; consistency fit; fast-pass sizing only shrinks/skips.
