# Final Mission Plan — Paytience after go-live (2026-12-08)

Status: PLAN ONLY. Nothing here is built. Live trading on BIG SABALI is not touched by any step below until the
owner approves it, and no release goes to the Update button during market hours (06:40–16:45 ET).

## 0. Ground rules for every step
- Firm-rule compliance > capital safety > correctness > UI > speed (CLAUDE.md). Never weaken a safety check.
- WIN-RATE / USER RULE: only ship a strategy change measured to improve it on HELD-OUT data (pick 2019–2023, judge
  2024–2026); never ship anything that cuts measured profit or pass rate.
- All backtests / simulations run in subagents (Sonnet, low effort, per user prefs); the main session plans + checks.
- Releases: only outside market hours, without Part B until the owner says so, with every account disarmed.
- Tools actually available in this environment (checked 2026-12-08): agency agents (financial-analyst,
  investment-researcher, statistician, synthesist), last30days skill, ffmpeg, Playwright + Chromium.
  NOT installed here: Hyperframes, gstack, Scroll Craft, Playwright MCP — step 1 attaches/installs them (or the
  owner points to the exact repos) before any phase that needs them. Nothing is claimed as used until it ran.

## 1. Tooling setup (½ day)
1. Owner names the exact repos for Hyperframes, gstack and Scroll Craft; attach with add_repo (read access), read
   their README/licence, record in DECISIONS.md what each is for and its licence (non-negotiable 6).
2. Playwright MCP: add as an MCP server for this repo (UI review screenshots of OUR app only — non-negotiable 1).
3. Verify ffmpeg (present) for demo-video assembly.

## 2. Win rate + pass rate (research, agents, held-out only) — 1–2 weeks
| # | Study | Agent | Gate to ship |
|---|---|---|---|
| W1 | Live vs backtest drift: compare BIG SABALI's first 20 live trades with the replay of the same days | statistician | report only |
| W2 | Pass rate per plan size with today's rules (eval_odds.yaml is the source; 25K pass 52%, 100K 76% in "all") — which size + fast-pass row passes fastest at lowest bust | financial-analyst | held-out pass ↑, bust not ↑ |
| W3 | Entry-quality filters already built but OFF (trend switches D44, MSO) re-tested at R:R ≥ 1.75 on held-out data | statistician | held-out win rate ↑ AND profit not ↓ |
| W4 | Day-of-week / news-proximity / volatility-regime skips (small sample risk flagged) | statistician | same |
| W5 | Exit management: break-even timing, partials, trail — on held-out data only | statistician | same |
| W6 | last30days scan: what changed for Lucid rules, MNQ/MGC regimes, prop-firm automation policy in the last 30 days | last30days | inform only |
Output: docs/results/final_mission/W1..W6.md; each proposal goes to docs/IMPROVEMENTS.md for owner approval.

## 3. Client software (Part B + docs/CLIENT_MODE_IDEAS.md) — 3–5 weeks
1. Finish Part B phases 1–8 (plan 2026-12-08-partb-multitenant-licensing.md), Opus review after each task.
2. Then CLIENT_MODE_IDEAS A1–A3 (setup wizard, pick-account-from-add-on, "Is my setup OK?"), B7–B9 (disconnect
   alert, never-locked-out, account-ID guard), C10–C12, D14–D17.
3. Staged rollout: 2 pilot clients on paper → 2 live → 10 → 50 → 100.

## 4. Safety of code + protection from copying — 1 week
1. Client build stays engine-free (thin client, plan 2026-12-07-thin-client-split.md): strategy code never ships to
   clients; it runs only on the owner's server.
2. License: signed, device-bound, server-checked, revocable (Part B phases 2 + 7). Offline grace period short.
3. AnkhReflect add-on: obfuscate the compiled DLL (e.g. ConfuserEx-class tool, licence-checked), pairing secret
   per tenant, refuse to run without a valid server handshake.
4. Legal: terms of service + licence agreement forbidding copying/reverse engineering; copyright notice.

## 5. Security + code review — 1 week (agents + /security-review + /code-review high)
1. /security-review on the whole branch; /code-review high on execution/, risk/, api/, AnkhReflect.
2. Threat list to check: webhook secret + replay, login brute force, dev-password limiter, CSRF, secrets in logs,
   AnkhReflect relay auth (pairing secret ≥ 32 chars, per tenant), update channel integrity (signed releases /
   checksum), DB encryption of tokens, tenant isolation tests (Part B Review Focus).
3. Fix only with tests; never weaken a check.

## 6. Speed — software + AnkhReflect — 3–5 days
1. Measure first: signal→order latency, order→fill ack, stop-modify round trip (log timestamps already exist).
2. AnkhReflect: keep WebSocket push (already faster than CrossTrade polling); add per-command latency to the
   Connections card; reconnect back-off tuning; heartbeat interval.
3. App: profile the 30 s live-gate loop and dashboard endpoints; cache rule reads; trim UI bundle.
Gate: no behaviour change, only latency numbers ↓ with tests green.

## 7. Unnecessary noise — 2 days
1. Notification audit: 648 unread notifications seen on 2026-12-08 → group duplicates, mute info-level by default,
   keep every error/rule alert (no silent failures, non-negotiable 8).
2. Remove dead strategy cards/settings already retired (D43, D105, D107, D174) from client builds.

## 8. UI major upgrade — 1–2 weeks (Playwright MCP + Hyperframes + Scroll Craft after step 1)
1. Playwright MCP screenshot audit of every page (desktop + phone), list issues in docs/UI_AUDIT.md.
2. Client UI: one phone-first "Today" card, setup wizard, plain-language skip reasons; keep theme rules
   (blue/gold fonts, red/green only as small badges, ▲/▼ P&L, "Paytience" on every page — §18).
3. Hyperframes (+ ffmpeg): demo/onboarding videos generated from real app screens (no fake numbers: no mock data).
4. Scroll Craft / gstack: only where they fit the existing React/Tailwind stack after reading their docs.

## 9. Business model for 100 clients — research with agents, owner decides
1. Pricing options to model (financial-analyst): monthly subscription; setup fee + monthly; tiered by number of
   accounts (1 / 5 / 10); never profit-share on client payouts until legal says it is allowed.
2. Unit costs: server per tenant, support time, NinjaTrader licence (client pays), Lucid accounts (client pays).
3. Who to pitch (investment-researcher + synthesist): prop-firm traders already paying for automation bridges
   (CrossTrade users), NinjaTrader/Tradovate communities, prop-firm Discord groups, trading educators with
   audiences (affiliate). Output: ranked list with reasons, no personal data scraped.
4. Compliance before selling (blocking): written OK from Lucid; lawyer on whether running software for other
   people's trading accounts needs registration; ToS + risk disclosure; no performance promises.

## 10. Order + approvals
1 → 5 (security first) → 4 → 2 (research runs in background) → 6 → 7 → 3 → 8 → 9.
Each phase: tests green, results in docs/results/, DECISIONS.md entry, owner approval before release.
