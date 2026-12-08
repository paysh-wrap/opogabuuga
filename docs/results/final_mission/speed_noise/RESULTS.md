# Speed + noise audit (2026-12-08) — measurement only, no app code/config changed

Scripts + raw data: /tmp/claude-0/s/075986017487/scratchpad/speed/ (bench_ankh.py, test_sig_latency.py, test_endpoints.py, test_prof.py, sig.jsonl, eps.json).
Harness = real app via tests/conftest fixtures (scratch DB, FixedClock, PAPER sim adapter), real AnkhLink/AnkhReflectAdapter with FakeAddon/FakeNT (zero-latency add-on), so numbers = Paytience software cost only. Real network/NT latency is added on top.

## PART A — speed

### A1 signal -> order (webhook -> SEMI approval -> bracket on paper), n=15
- webhook confirm (signal stored, all gates, approval queued): p50 2.9 ms, p95 3.9 ms
- POST /api/signals/{id}/execute (risk+hedge lock+sizing+bracket+DB commit): p50 19.8 ms, p95 28.5 ms
=> software is not the bottleneck; wire/broker latency dominates.

### A2 AnkhReflect command round trip (adapter -> AnkhLink -> fake add-on reply, n=500, 1 and 5 accounts)
| command | p50 | p95 | wire calls |
|---|---|---|---|
| place_bracket | 0.03-0.04 ms | 0.08 ms | 1 |
| flatten | 0.02 ms | 0.04 ms | 1 |
| get_positions / get_orders / get_balance / open_pnl | 0.04-0.07 ms | 0.13 ms | 1 EACH = 1 full snapshot of ALL accounts |
| modify_stop (verify_delay_s=1.0 default) | **1001.5 ms** | 1003.7 ms | 2 (modify + snapshot) |
| modify_stop (verify_delay_s=0) | 0.08 ms | 0.14 ms | 2 |
Avoidable waits:
1. ankhreflect.py:318 `await asyncio.sleep(self.verify_delay_s)` (default 1.0, ctor line 189): the ONLY unconditional wait; 99.99% of modify_stop latency (break-even / trail moves).
2. Every read is a full all-account snapshot (ankhreflect.py:_snapshot ~207, _acct ~212): get_positions per account in controller.open_positions (controller.py:377-384, called from execute path :715) is a SERIAL loop, N accounts = N round trips each returning all N accounts (O(N^2) payload). Est. gain (N-1) x RTT per execute (5 accounts, 30 ms RTT ~ 120 ms).
3. place_bracket then open_positions after fill etc. use no per-call caching of the snapshot; live P&L already comes from the pushed stream (router.py:127 open_pnl cached), so the 5 s monitor does NOT poll the add-on (good).
C# add-on delays (addon/AnkhReflect):
- NtBroker.cs:495/505 FlatWithin(6000 ms), poll 100 ms (:516): returns as soon as flat; 6 s is only the failure budget -> safety-required, keep. Poll 100 -> 25 ms saves <=75 ms on flatten success, optional.
- NtBroker.cs:389 `Task.Delay(3000)` on market bracket: cap, returns on b.Outcome as soon as fill+protective submit done -> not a fixed wait; keep (ack means "protected").
- NtBroker.cs:641 ProtectLocked 20 x 50 ms (~1 s budget) polling, exits early; safety (position must exist before protecting). Keep.
- CommandDispatcher.cs:23 8 s command timeout (Paytience 10 s): safety-required ordering (add-on times out first). RelayClient.cs StaleDelay 10 s / PingEvery 10 s: reconnect tuning only; staleness window in Python stale_s=30 s (ankhreflect.py:56) is the fail-closed bound, keep.
Verdict: only the 1.0 s verify sleep and serial per-account snapshots are reducible; all timeouts/6 s flatten budgets are safety.

### A3 hot endpoints (scratch DB, 3 accounts, 10 calls each; ms p50 / SQL per request)
- **/api/strategies 443 ms, 33 SQL** (everything else <= 9.4 ms). cProfile: 99% = `load_yaml_decimal` called 12x/request (dashboard.py:974-980 _fast_pass_weekly x4 reading eval_odds.yaml 21 KB ~56 ms each; dashboard.py:1187-1196 _fast_pass_cards/_fast_pass_plan_rows re-parsing lucid_pro_*k.yaml ~35 KB ~34 ms each, 8x). Polled every 30 s by 6 components (one shared request per tab) and runs in a threadpool worker.
- /api/dashboard 9.4 ms/19 SQL (9x same daily_account_stats SELECT = N+1 per account), /api/live 8.7 ms/12 SQL, /api/accounts 8.7, /api/today/plan 6.9 ms/14 SQL (3x trades.pnl_usd per-account), /api/safety 6.3, /api/automation 5.7, /api/positions 5.2, /api/connections 4.7, rest 2-5 ms.
- Every authenticated request does 3 SQL for auth_sessions/user lookups (3-4 SQL floor).
- Live gate loop (main.py:~563, every 30 s): live_inputs ~ /api/live cost = ~9 ms, 12 SQL. Cheap; keep the 30 s cadence (it's a safety re-check).
- Polling load: 59 refetchInterval hooks; fastest: /api/dashboard 5 s, /api/positions 5 s, /api/automation 5 s & 10 s (same URL, two different intervals -> cached under same key, effectively 5 s), /api/safety 10 s.
### A4 frontend production bundle (vite build, 3.7 s)
dist 1.4 MB total. index (main) 294.9 kB (91.3 gz); lightweight-charts 162.3 kB (51.7 gz, lazy chunk); biggest page chunks: Risk 32.7, OrderFlow 23.8, Dashboard 23.7, Connections 25.5, Strategy 22.1, Payouts 14.7, Backtest 14.2 kB. Already code-split per page; bundle is not a problem.

### Ranked speed proposals (gain/risk)
1. Cache YAML parse by (path, mtime) — dashboard.py:974-980, 1187-1196 (+ config.py:35 load_yaml_decimal). Sketch: `@lru_cache` keyed on (str(path), path.stat().st_mtime_ns) wrapper `load_yaml_file(path)` returning deepcopy-safe/read-only data. /api/strategies 443 -> ~5-10 ms (~98%), frees a worker thread per 30 s per tab. Risk none (read-only display, file edits still picked up via mtime).
2. modify_stop verification poll instead of fixed sleep — ankhreflect.py:316-322. Sketch: loop checks get_orders at 0.1,0.25,0.5,1.0 s and return True on first match, False after 1.0 s deadline (same total bound, same fail result). Median 1000 ms -> ~100-250 ms per BE/trail move. Risk none (verification kept; same worst case). Same pattern in crosstrade.py:79 if still used.
3. Single snapshot for hedge-lock read — controller.py:377-384 (`open_positions`) + ankhreflect.py: add `get_all_positions()` doing one `_snapshot()`; or gather per-account calls. Execute path 5 accounts: 5 serial snapshots -> 1 (est. -(N-1) x RTT, ~100+ ms at 30 ms RTT). Risk: must keep fail-closed (one unreadable broker blocks) — one snapshot failing blocks all, same semantics.
4. Fix N+1 in /api/dashboard (9x daily_account_stats) and /api/today/plan (3x trades per account): `WHERE account_id IN (...)` batch. ~9 -> ~4 ms each, polled every 5 s; low gain, no risk.
5. Share one snapshot per watchdog tick for get_orders+get_positions in _recover_live / feed guard (controller.py:2033-2034 does 2 snapshots back to back): -1 RTT per recovery pass. No risk.
6. Poll interval 100 -> 25 ms in FlatWithin (NtBroker.cs:516): <=75 ms faster flatten confirm; keep 6000 ms budget. Needs add-on rebuild + Sim retest, so lowest priority.
(Not worth it: bundle splitting, signal->order software path 20 ms.)

## PART B — noise

### Producers (75 notify( call sites; Notification rows written in events.py:_store; no retention, no dedup, bell badge = all unread, HeaderAlerts.tsx:41-62 counts every level)
Hot repeaters (fire every loop tick for the same unchanged condition):
- controller.py:1685 "No live P&L" (error): every monitor tick (watchdog 5 s, settings.py:32) per account without a P&L push -> up to 720/h/account. Pause is deduped (`if a.paused_reason is None`), the notify is not. Likely the main source of 648.
- main.py:494 "Safety watchdog failed" (error) every 5 s while failing; main.py:398 "Watchdog could not read the news calendar" every 5 s; main.py:407 "Lost-signal check failed" every 5 s; controller.py:2217 "Safety watchdog step failed" every 5 s per failing step -> 720/h each.
- main.py:343 "Economic calendar fetch failed" (error) and main.py:384 "Scheduled job failed" (error): scheduler loop every 30 s while failing -> 120/h each (fetched_at never set on failure so it retries each loop).
- recovery.py:132 "Missed check minute" (error): one per missed NOISE minute (dedup only per key) -> 60/h during a feed outage; recovery.py:63 "Replayed missed price bars" (warn) per replay pass.
- main.py:456/472 AnkhReflect connected (info) / disconnected (error): each reconnect/flap pair (PC sleep, 30 s stale).
Event-driven (legit, once per event): Trade closed (info, controller.py:1657, one per trade x account), Half-off defence (warn :2249), Position flattened / Unfilled limit cancelled (warn :1584/1586), Limit entry cancelled (info :1612), Price feed is back (info :2093/2111), CME data real-time again (info webhook.py:170), Restart recovery (info :1999), paper account reset (info :313), Lab found challenger (info lab/cycle.py:198), AnkhReflect connected (info). Already deduped: Pre-flight (transition only), tunnel._alert, feed lost (state change), recovery pending, flatten failed (_flatten_alerted).
Level bug: level "warning" is not in events.LEVELS (events.py:49,140) -> coerced to "error": lab/cycle.py:377 (rollback), system.py:33 ("Paytience is closing") show as red errors. Use "warn".
Counts by level: error ~45 sites, warn ~12, info ~12 (grep of notify call sites).
IMPORTANT coupling: live gate counts a paper day as clean only if `Notification.level=="error"` count == 0 (api/live.py:70-76, risk/live_gate.py:27). Dedup/grouping must keep >= 1 error row per day per condition; muting must be info-only. Spam today already makes sessions "dirty" for the Live-Readiness checklist.

### Ranked noise fixes
1. Dedup-by-condition in Bus.notify/_store (events.py:140): key (level,kind,title); if an UNREAD row with same key exists, increment `count`/update `last_at` and body instead of inserting (add `count` + `last_at` columns, UI shows "x648"). Collapses all repeaters above to 1 row each, ~99% fewer rows. Keeps every error visible; live-gate error>=1/day preserved. Risk none (storage only).
2. Edge-trigger "No live P&L" (controller.py:1685): notify only when the account first enters NO_LIVE_PNL (inside the `a.paused_reason is None` branch), plus a "P&L back" info on recovery. -720/h/account.
3. Back-off the 5 s watchdog notifiers (main.py:398,407,494; controller.py:2217): keep dict {name: last_notified}; notify first failure, then at most once per 10 min while failing; log.error stays every tick. -700/h each, errors still alert at once.
4. Scheduler retries (main.py:343, 384): set `store.fetched_at` backoff (retry 5 min) and notify once per distinct error string. -120/h each.
5. Default-hide info level in bell/badge: HeaderAlerts.tsx:41-62 query `?level=warn,error` for the badge count (add `level` filter to api/notifications.py:19-30), "Show info" toggle persisted; DB still stores info. Trade closed / feed back / connected rows stop inflating the count. Risk none (warn/error unchanged); optionally auto-mark info rows read after 24 h.
6. Group "Missed check minute" (recovery.py:132) into one row per outage ("NOISE x checks missed 09:41-10:12", update on later minutes) and normalise levels ("warning" -> "warn": lab/cycle.py:377, system.py:33). Also add a 14-day retention purge of read info rows.

### Retired / dead UI still shown (frontend/src)
- Squeeze Momentum filter checkbox still on Risk page (pages/Risk.tsx:111) although D45 Squeeze failed and stays OFF.
- Scalp / 1:1 (D43 retired): `scalp`/`one_to_one` params + labels still in pages/Backtest.tsx:9,90, pages/Lab.tsx:6,78, components/BacktestCompare.tsx:3,24 (only shown for old runs; harmless but dead).
- "Afternoon fade" (pm_fade): TrailCushionCard.tsx:11, StrategyButtons.tsx:154, StrategyPresets.tsx:41/81, pages/Risk.tsx:92 text — D183 removed the Afternoon-fade card from the Strategy page, remnants remain in presets text and trail card list.
- AI Duo labels/cards (TaMgcCard.tsx:5-20, StrategyButtons.tsx:164/606, TrailCushionCard.tsx:11) — D174 removed the NOISE+AI Duo split button (AI Duo itself is a still-existing separate option; check with owner before removing).
- LunqFX / MSO (D105/D91): Replay.tsx:61 and ReplayChart.tsx:10-11 (fractal, mso_events) shown only if data exist; Signals.tsx:23 already cleaned.
- Evaluation Mode (RiskPanels.tsx:37-88, Dashboard/Automation/Accounts chips) is NOT retired (it is §11C/EVAL-only); D183 only removed the Strategy-page size card — not found in the frontend any more.
- Opening-drive (D107): no remaining frontend references found.
