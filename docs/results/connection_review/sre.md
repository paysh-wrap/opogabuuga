# Connection resilience review (SRE) - 2026-12-14

Scope: read-only review. V = verifiable here (unit/integration tests); P = only on the owner's PC.

## Findings from the code (facts)
- Safety loops exist and are good: `_watchdog` (flat/news/MLL/exit retry/lost-signal replay), `feed_guard` (position + no 1m bar: warn 3 min -> flatten 6 min), `recover_open_trades` + `reprocess_unprocessed` at startup, AnkhReflect `connected` = frames within stale_s (silent link = not connected, mutations fail closed, UnconfirmedError never resent), webhook idempotent on event id (duplicates ack'd), freshness check (`heartbeat_max_age_s`/`event_max_age_s`), 30 s SQLite busy_timeout + WAL, keep-awake thread (system sleep only), clock-drift measure (HTTP Date), tunnel manager with retry.
- GAP A: notifications are stored `channels=["in_app"]` only (events.py `_store`). Discord exists only as a Connections card + tester; nothing sends to it on `notify`. If the owner is not looking at the dashboard, NOTHING reaches them. This is the biggest gap.
- GAP B: no process supervisor. `/api/health` is only used by the launcher at start. A crash or hang of the one process = nothing restarts it. Console window death = app death.
- GAP C: no file logging/rotation found (structlog to stdout only; no RotatingFileHandler). Post-incident forensics depends on a console that may be closed. Disk-fill risk is low today but there is no history either.
- GAP D: `/api/health` is shallow (returns static fields; does not touch DB, scheduler or feed). A hung event loop is detected by timeout only; a locked DB or dead scheduler task still answers "ok".
- GAP E: `_scheduler` and `_watchdog` are asyncio tasks inside lifespan; each catches exceptions per tick, but there is no heartbeat proving they are still ticking (a stuck await inside one tick freezes all safety checks silently).
- GAP F: keep-awake blocks SYSTEM sleep only: not Wi-Fi NIC power saving, lid-close policy, modern standby (S0ix) forced sleep, hibernate on low battery, or Windows Update restarts.
- GAP G: no "what happened while I was away" report; recovery runs but its result is a transient notice.
- GAP H: no TradingView alert-silence dead-man except `feed_guard`, which only fires while exposed. Flat + feed dead = no alert, then a missed entry window is only discovered by `alert_missed_checks` (NOISE minute only, in-app only).

## Failure-mode table
Positions column assumes live position with broker-side bracket (stop + TP) placed.

| # | Failure | How we notice (today) | Time to notice | Open positions | Mitigation in code | Gap |
|---|---|---|---|---|---|---|
| 1 | PC sleep / hibernate | Nothing runs while asleep. On wake: feed stale, add-on link stale, clock may be off | While asleep: never. After wake: <= 60 s (feed/stale), watchdog tick | Broker-side bracket keeps stop/TP alive (if NT/Tradovate server-side; verify AnkhReflect places OCO at broker). App cannot flatten at 16:44 or on news/kill switch | keep_awake (system sleep blocked, re-asserted /60 s); `connected` fails closed after sleep; recover + replay on resume; flat-time check on next tick | Keep-awake ignores lid-close, modern standby, hibernate-on-battery. No alert to phone. P |
| 2 | Windows Update reboot | App process dies; no autostart | Until owner returns | Broker bracket only; no app-managed exits, no hard flat 16:44 | Startup recovery rebuilds trades; pauses never auto-resume (by design) | No autostart on boot/logon, no active-hours guard, no pre-reboot warning. P (Task Scheduler + Group Policy) |
| 3 | Wi-Fi / ISP drop | Add-on link stale (stale_s), TV heartbeats stop, `feed_guard` WARN 3 min, tunnel watcher | Add-on: stale_s (~30 s); feed: 3 min warn, 6 min flatten (flatten needs broker link, which is also down) | Broker bracket protects; app cannot flatten while offline; on return flatten runs if still over limit | `feed_guard`, `connected` fail-closed, UnconfirmedError->pause+reconcile, fill gap recovery from `history` | No out-of-band alert. Flatten at 6 min may be impossible offline: bracket must be the real protection. P |
| 4 | Router DHCP change / new LAN IP | Phone-on-LAN URL breaks; local app and outbound add-on/tunnel unaffected | Owner notices | None (outbound links reconnect) | Outbound-only design; Tailscale IP stable | Prints LAN IP once at start only. Fix: DHCP reservation or Tailscale URL. P |
| 5 | Cloudflare quick-tunnel URL change / ngrok drop | Tunnel manager banner; TradingView alerts silently 404/timeout at TV side | Tunnel notice instant; TV-side failure: next missed bar (1-5 min) via feed gap | As #3 | TunnelManager retry/backoff, ngrok static domain preferred, one notify per distinct problem | Quick tunnel URL changes every restart, TV alert URL then dead: silent until feed_guard. Must use ngrok static domain or named Cloudflare tunnel. No "public URL reachable from outside" probe. V (probe logic), P (real tunnel) |
| 6 | TradingView delays / duplicates / missed alerts | Duplicate: event id unique -> ack as duplicate. Delay: `bar_lag_s` -> DELAYED blocks entries. Missed: feed_guard (exposed only), `alert_missed_checks` | Delay: next bar. Missed: 90 s (NOISE minute) / 3 min exposed | Exits are driven by bars + broker bracket; missed bars only delay app-managed exits | Idempotent ingest, freshness reject, replay of accepted-but-unprocessed, per-chart delay tracker | No alert when flat and feed silent in session. TV alert expiry / alert-limit not detected. V |
| 7 | TV 3 s webhook timeout | Webhook answers after DB write (`webhook_ack_ms` measured), processing via BackgroundTasks | If ack > 3 s TV retries/drops; duplicates are safe; drops show as feed gap | Same as 6 | Ack before processing; SQLite 30 s busy_timeout | DB write inside the ack path can block up to 30 s under a write lock (the TA bias incident) -> TV times out at 3 s and the alert is LOST (TV does not retry reliably). Fix: ack-first durable spool (see R5). V |
| 8 | Clock drift | Pre-flight measure (HTTP Date), blocks only if known > 2 s | At 09:25 pre-flight only | Stale/fresh checks misjudge bars; wrong flat times | clocksync, injected clock | Not monitored in-session; Windows time service may be stopped/stale after sleep. Add periodic check (30 min) + alert; owner: `w32tm /resync` scheduled. V + P |
| 9 | App crash / hang | Crash: console closes. Hang: UI frozen. Nothing automatic | Until owner notices | Broker bracket only | Restart recovery + replay on next start | No supervisor (GAP B), shallow health (GAP D), no loop heartbeat (GAP E). V (supervisor logic), P (Task) |
| 10 | SQLite lock / disk full | Lock: `scheduler.error`/notify (itself needs DB: `_store` swallows its own failure -> log only). Disk full: writes fail, ingest rejects 500, TV loses alerts | Lock: 30 s per attempt. Disk: first write | Same as 9; if DB unwritable new entries should block (they do only via errors, not via an explicit gate) | WAL, busy_timeout 30 s, notifications fail-soft | No free-disk check, no explicit "DB writable" probe in health or pre-flight, no log rotation, notify path depends on the DB it reports on. V |
| 11 | NinjaTrader crash / restart / login expiry (Tradovate session timeout) | Add-on socket closes -> `disconnects` count, broker_connected false, live gate (30 s loop) fails closed, banner | <= 30 s | Broker bracket survives only if NT crash does not cancel it (Tradovate holds server-side orders; verify in A4). No app-managed exits possible | Fail-closed link, UnconfirmedError->pause+reconcile, `history` frames recover fills, no auto-resume | Login expiry is silent until the add-on reports; NT may need manual re-login (no automation allowed to type credentials). Alert out-of-band needed. P (A4 tests) |
| 12 | Broker rejects | `BrokerError` -> notify error; unknown -> UnconfirmedError pause | Immediate | Entry refused = flat. Rejected stop modify -> flatten + pause (Guard rule) | Error rules in adapter spec, no blind resend | Repeated reject burst has no rate summary. Low priority. V |
| 13 | Power loss | Everything dies | On return | Broker bracket only | Restart recovery | UPS (owner), autostart, "away report" (R3). P |

Cross-cutting rule: every row says "protected only by the broker-side bracket". Confirm in A4 that AnkhReflect places stop+TP as server-side orders and that they survive NinjaTrader exit. This is the single most important P-only check.

## Recommended resilience layer (ranked; all additive, none touches a gate)

R1. Out-of-band alerting (GAP A) - highest value, smallest change.
- `backend/app/notify_out.py`: on `Bus._store` new/refreshed row with level=error (and chosen warn kinds: feed, broker, restart, link, tunnel), POST a one-line message to the saved Discord webhook (credential already in `connections/registry.py`, vault). Own thread, 5 s timeout, retry x2, bounded queue (drop oldest), never raises, never blocks `notify`. Respect the existing 10-min de-dup. Secret never logged.
- Tests (V): fake HTTP sink; error row posts once; dup within 10 min doesn't; sink down does not raise or block; no webhook saved = no-op; body contains no secrets. Extend `test_events*`.
- Prefer a second channel later (ntfy.sh push to phone) via the same module.

R2. Dead-man alert (b).
- `backend/app/monitor/deadman.py` + a 15 s task started in lifespan (alongside `_watchdog`): during CME-open AND inside the owner's session window (06:45-16:44 ET; skip early-close/holidays via existing helpers) evaluate: (1) no HEARTBEAT for > N s (default 150 s; config `reliability.deadman_feed_s`), exposed OR flat; (2) add-on link not connected > 60 s (`reliability.deadman_link_s`) when a live account is armed; (3) loop heartbeat: scheduler/watchdog last-tick age > 3x interval. Edge-triggered: one alert on entering, one "recovered", re-alert every 10 min while down. Output = notify (in-app + R1 Discord). Alert only, NEVER trades, never resumes anything.
- Config in `ReliabilityCfg` (tighten-only semantic: it only adds alerts).
- Tests (V): injected clock; session/closed matrix; flat vs exposed; edge trigger; no alert outside windows; recovered message.

R3. Startup self-check + "while you were away" report (c).
- `backend/app/monitor/selfcheck.py` called from lifespan AFTER recovery, wrapped in try/except, run as a background task so START IS NEVER BLOCKED. Gathers: previous clean-shutdown marker (write `run/clean_exit` on graceful shutdown; absence = crash/power loss/reboot), downtime = now - last heartbeat/last tick (store `app.last_alive` every 30 s in settings table or file), DB writable probe, free disk (warn < 2 GB, error < 500 MB), clock drift, open trades vs broker (recovery result), exits/events missed (heartbeats gap count), news/flat events that occurred during downtime (hard flat 16:44 missed?). Output: one persisted `Notification(kind="restart")` summary + audit row + Discord via R1. Any inconsistency raises the existing banner and leaves accounts paused (no auto-resume).
- Tests (V): crash marker present/absent; downtime computed; DB-readonly probe; low disk (monkeypatch `shutil.disk_usage`); failures in the self-check never raise into startup.

R4. Watchdog / supervisor (a).
- `desktop/paytience_watchdog.ps1` (+ `desktop/install_watchdog.ps1` registering a Scheduled Task): triggers "At log on" and every 1 min, runs hidden, single instance. Logic: GET `http://127.0.0.1:8000/api/health` timeout 5 s; require JSON `app=="paytience"`; if fail 3 consecutive times (~N=60-90 s, tunable) AND process exists -> kill the stale PID (read `run/shutdown.token`/pid from health or tasklist) and start Paytience.exe; if process absent -> start. Backoff: max 3 restarts per 10 min, then stop and write `run/watchdog.alarm` + Discord post (restart loops must not hammer). Never restarts during an in-progress update (check `updates/` marker, `app.updater`). Restart = same startup path => recovery, pauses persist, PAPER default, no auto-resume; this does not arm or enable anything.
- Alternative for Windows server: NSSM service or Task with "restart on failure". Keep the script tiny.
- Deepen health (GAP D): add `GET /api/health/deep` (local only): DB `SELECT 1` write probe in a savepoint with 2 s timeout, scheduler/watchdog last-tick ages, last heartbeat age. The watchdog uses deep for hang detection; plain `/api/health` stays unchanged for the launcher.
- Tests: V = Python side (deep health, last-tick fields) and Pester/PowerShell-free logic by factoring the decision into a testable Python function `desktop/watchdog_logic.py` (consecutive fails, restart budget) with unit tests; P = actual Task Scheduler run, kill -9 test, reboot test.

R5. Protect the 3 s webhook budget (row 7).
- In `webhook.py` `_tradingview`: keep DB work off the loop (already) but add `asyncio.wait_for(..., 2.0)` around `work()`; on timeout, append the raw body to an append-only spool file (`paytience-data/spool/webhook-YYYYMMDD.jsonl`, fsync) and return ok so TV does not drop it; a drain task replays the spool through the SAME `ingest` (idempotent by event id) once the DB frees. Freshness checks still apply on drain, so stale bars are rejected as today. No gate weakened; only reduces lost alerts.
- Tests (V): simulate locked DB (hold write txn in another connection), expect ack < 2.5 s, spool written, event ingested after release, duplicates not double-processed, stale spool entry rejected.

R6. Log rotation (d).
- `backend/app/logging_setup.py`: configure structlog + stdlib `RotatingFileHandler` to `paytience-data/logs/paytience.log` (10 MB x 10 files = 100 MB cap), JSON lines, redaction filter (secrets/tokens), also keep stdout. Called first in `desktop/paytience_app.py main()` inside try/except (never block start). Also `uvicorn` access log stays warning. Prune `logs/` older than 30 days at startup.
- Tests (V): rotation triggers at size, cap respected, redaction of a fake token, handler failure (read-only dir) falls back to stdout without raising.

R7. Connection speed + feed-status surface (e).
- Backend: `/api/monitor/connection` returning one object: per feed (symbol/profile): last bar age (s), status FRESH/STALE/CLOSED/NO_DATA, delayed lag; add-on link: connected, last frame age, disconnects count, version; tunnel state/public URL/last change; clock drift; DB write probe ms; disk free; loop last-tick ages; uptime and last restart reason (clean/crash from R3); webhook rejects by code (last 1 h).
- Frontend `ConnectionSpeed.tsx`: add a top "Link health" strip with green/gold badges and AGE counters that tick client-side, a visible "No data for N s" banner in session, and a 24 h mini timeline of disconnect/stale events (from stored notifications kind feed/broker/link). Keep blue/gold fonts, red/green only as small badges (CLAUDE.md UI rule); no mock data.
- Persist latency percentiles' last 24 h (today resets on restart) to a small table or JSONL so a restart does not erase the evidence (row 9/10 forensics).
- Tests (V): API shape with injected clock; component test for stale/closed/no-data rendering and badge text; e2e smoke in `make e2e`.

R8. Clock + tunnel + NIC watchers (small, alert-only).
- Reuse `clocksync` every 30 min in session; alert if known drift > 1 s (warn) / 2 s (error); suggest `w32tm /resync`.
- Tunnel: external reachability probe of the public webhook URL every 5 min (HEAD/GET `/api/health` through the public URL), alert on failure or URL change since TradingView alert was configured. Setting: refuse to rely on quick tunnel for live (banner, not a block).

## What must NOT change
No gate/limit/rule value edited; no auto-resume of kill switch, mismatch, hedge or stop-modify pauses; watchdog restarts into PAPER-safe startup; self-check and alerting run in background with try/except so app start is never blocked; D139 reversal behavior untouched; hard flat/news/kill-switch exits keep their "never wait" semantics.

## Verifiability summary
- Verifiable here (V): R1, R2, R3, R5, R6, R7 backend+UI, R8 logic, watchdog decision logic, deep health.
- Only on owner's PC (P): Scheduled Task registration and kill/reboot tests, power plan/NIC settings, Windows Update behavior, NT/Tradovate session expiry and bracket survival (A4), real tunnel/URL stability, UPS, Wi-Fi roaming.

## Owner PC checklist (print this)
1. Wired Ethernet, not Wi-Fi. If Wi-Fi is unavoidable: Device Manager -> network adapter -> Power Management -> untick "Allow the computer to turn off this device to save power"; Advanced -> Roaming aggressiveness = lowest.
2. Power plan: High performance (or Ultimate). Sleep = Never, Hibernate = Never (`powercfg /h off`), "Turn off hard disk" = Never, USB selective suspend = Disabled, lid close = Do nothing, PCI Express Link State = Off. Laptop on mains only; modern standby: disable via vendor BIOS or registry if the PC still sleeps.
3. Windows Update: Set Active hours to cover 06:00-18:00 and enable "Notify to restart"; Group Policy "No auto-restart with logged on users"; pause updates during an open eval week; install updates Friday after 17:05 ET and reboot on purpose.
4. Auto-login + autostart: Paytience (and NinjaTrader) start at logon via Task Scheduler; set Windows to auto-login on the dedicated trading PC (accept the physical-security trade-off) so a power cut self-recovers.
5. UPS (>= 600 VA) for PC, router and modem; configure Windows to do nothing on battery until 10 min left, then shut down cleanly.
6. Router: DHCP reservation for the PC; use Tailscale URL for the phone; reboot the router weekly at a non-session time; set DNS to 1.1.1.1/8.8.8.8.
7. Time: Settings -> Time -> Sync now; set `w32tm /config /syncfromflags:manual /manualpeerlist:"time.windows.com time.cloudflare.com" /update` and schedule a resync daily 06:00.
8. Exclusions: add `paytience-data` and the exe folder to Defender exclusions (stops scan locks on the SQLite file); keep 20 GB free.
9. NinjaTrader: tick auto-reconnect, keep the Tradovate login saved/remembered by NT itself (never in Paytience), and check it at 06:30 daily.
10. TradingView: alert URL must be the static ngrok domain or named Cloudflare tunnel, never a quick-tunnel URL; keep TV chart open on a machine that is not the trading PC if possible (or confirm server-side alerts) and renew alerts before expiry.
11. Phone: install Discord, enable notifications for the Paytience channel, allow it through Do Not Disturb.
12. Weekly test: Friday after the close pull the Ethernet cable for 2 minutes and confirm the Discord alert, the banner, and that nothing resumes by itself.

## Cloud Windows server note
Same code; supervisor = NSSM service or Task with auto-restart; disable sleep/updates reboot window via Group Policy; use `deploy/` Caddy path for a fixed HTTPS URL (kills rows 4 and 5). Run only one Paytience at a time (DEPLOY.md). Lucid VPS permission still VERIFY.

## Suggested order of work
1. R1 Discord out-of-band (half a day) 2. R2 dead-man 3. R4 watchdog + deep health 4. R6 log file 5. R3 self-check/away report 6. R5 webhook spool 7. R7 UI 8. R8. Owner does checklist items 1-5 today.
