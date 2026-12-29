# Final mission — progress ledger (plan: docs/superpowers/plans/2026-12-08-final-mission-plan.md)
Owner go-ahead 2026-12-08 ("1-9 start with all your might"). Live trading untouched; no release without owner OK.

## Step 1 tooling — DONE
- heygen-com/hyperframes (Apache-2.0) — HTML/CSS/JS → deterministic MP4 (needs Node ≥ 22.19). Use: demo/onboarding videos.
- garrytan/gstack (MIT) — skill procedures: /review, /qa, /design-review, /plan-*-review. Used as written procedures
  (SKILL.md read by agents); its setup script / hooks NOT installed (untrusted code not run).
- nateherkai/scroll-craft (MIT) — skill for premium scroll-driven websites. Use: client pitch landing page.
- microsoft/playwright-mcp (Apache-2.0) — added to .mcp.json for future sessions (OUR app only, non-negotiable 1).
- ffmpeg present; Playwright + Chromium present; agency agents present; last30days skill present.
Clones (read-only, untrusted): scratchpad/tools/{hyperframes,gstack,scroll-craft,playwright-mcp}.

## Agents launched
- Step 5 security + copy-protection audit (general-purpose) → security/RESULTS.md — DONE
- Step 5 money-path code review, gstack review method (general-purpose) → code_review/RESULTS.md — DONE
- Step 2 win/pass research W2–W5 (statistician) → winrate/RESULTS.md — DONE
- Steps 6–7 speed + notification noise (general-purpose) → speed_noise/RESULTS.md — DONE
- Step 8 UI audit with Playwright screenshots (general-purpose) → ui/RESULTS.md + ui/shots — DONE
- Step 9 business model + pitch list + compliance (investment-researcher) → business/RESULTS.md — DONE

## Step 2 result — nothing qualifies to SHIP
- W2/W3/W5 not re-run: the 1-minute bar cache (days.pkl) is gone and Databento is locked; only ~1 month of MNQ 1m
  bars is committed. No numbers invented. Existing pass_fastest figures show judge-period (2024–26) pass rates
  10–20 pts below the all-era headline on every plan (150K 58.0%, 100K 65.8%, 50K 56.5%, 25K 54.6%).
- W4 (partial, on committed trade streams): every weekday / hour / gap skip either reverses between pick and judge
  or cuts profit in both → DON'T SHIP (matches D153). 12 variants per stream; permutation p 0.56 = noise.
- To unblock W3/W5: re-download MNQ.v.0 + MGC.v.0 1-minute bars 2019–2026 (Databento key) and re-run the exact
  pre-registered study in winrate/RESULTS.md (3 variants, Bonferroni 0.05/3).

## Step 9 result — see business/RESULTS.md
- Pricing proposal: Starter 1 acct $79/mo · Pro 3 accts $149/mo · Team 5 accts $219/mo; setup $149; annual = 10 months.
- Blocking before any sale: lawyer on CFTC/NFA CTA status (Rule 4.14(a)(9) may not cover central signal fan-out),
  hypothetical-performance disclaimers (CFTC 4.41 / NFA 2-29), Lucid written OK, ToS + risk disclosure.

## Steps 5–7 fixes built (branch only, NOT released) — D211–D215
| Finding | Fix | Commit |
|---|---|---|
| Review #1 HIGH: Ankh entry fill before reply → EXTERNAL | pre-map AR-<cl>-E/S/T + drain inside lock | 89fb1a2 |
| Review #2 HIGH: frozen live P&L | > 30 s old = no P&L → NO_LIVE_PNL pause | 908376c |
| Review #3: partial fills close whole trade | qty-weighted fills, close when all out | 75b153c |
| Review #4: unverified close counted as win | streak unchanged | 75b153c |
| Review #12: pump dies silently | catch + log + reopen | 75b153c |
| Audit #5: add-on qty ≤ 1000 | MaxQty 100 (+ zip rebuilt) | 89fb1a2 |
| Audit #8: pre-auth force-install CSRF | app header + same-host Origin | 89fb1a2 |
| Audit #11: 8-char setup password crash | 12 chars | 89fb1a2 |
| Noise: 648 unread | dedup per day, bell = warn+error, No-P&L once | 908376c |
| Speed: /api/strategies 443 ms | YAML parse cache → 19 ms | 908376c |
Tests after each: backend 1890 → 1900 passed, frontend 202 passed, tsc clean, add-on 51/51 + NT8check build.
RELEASED 2026-12-08 13:21 UTC (owner: "Publish now"): d8ab5db on the Update button (desktop.yml run 48068844601, no
Part B); Part B re-applied on the branch as 42fa8ac. Install only when flat: disarm → Update → attest → pre-flight.

## RELEASED 2026-12-08 21:58 ET: desktop-latest = b138c21 (run 48217181099, without Part B): adds the live "What runs now" Safety card (D228). Part B re-applied after.

## RELEASED 2026-12-08 16:50 ET: desktop-latest = e41af0d (run 48169511214, without Part B; zips not signed: no UPDATE_SIGNING_KEY secret yet)
Everything in the table below up to 42cd133 is in this release (D217–D227, DPAPI opt-in, add-on limits code). Part B re-applied on the branch after the build (8d19abb).

## Built before the 2026-12-08 release — D217–D221
| Item | Change | Commit |
|---|---|---|
| Step 8 UI upgrade | phone-first Today hero (READY/BLOCKED + reasons), 5-item dock + More, AA contrast | 21d85d9 |
| W6 last-30-days scan | early closes 2027-01-01 closed, 2027-01-18 13:00 ET (UNVERIFIED) | fd8206d |
| Step 9 sales drafts | HyperFrames video 16:9 + 9:16, landing page, EULA / risk / privacy drafts | 24585c1 |
| Review #9: live fills carry no fee | live exit fill with fee 0 gets fee_rt × qty; every fill path via _apply_fill | b09867a |
| Review #7: no check the stop exists | watchdog: stop listed 5 s after the fill, else flatten + pause STOP_MISSING | b09867a |
| Review #5: phantom sibling after a flatten | every trade with a filled leg on the account waits in closing | d29b949 |
| Review #10: unbookable trade tracked forever | dropped once with "Trade could not be booked" | d29b949 |
| Review #11: delete beside an open position | under the controller lock; open broker position refuses | d29b949 |
| Review #6: no in-session reconcile (D223) | watchdog every 30 s; same mismatch twice → alert + pause POSITION_MISMATCH | 4779b26 |
| Review #5 remainder (D224) | failed second leg: first leg's round trip booked + counted in day stats | 4779b26 |
| Early closes 2027 cross-check | 4 third-party calendars agree; cmegroup.com 503 → still UNVERIFIED | 4779b26 |
| HyperFrames UI (D225) | glass, aurora, count-up hero, chart-story bars, title lockups, ticker, recent-days bars | c5d36ca, 521ce77 |
| Audit #7, #2 (code), #5 rest, #6 min, #4 opt-in (D226) | all inert until switched on; .env lock grant-first + read check | 452cfe4..231b501 |
| Reconcile acts (D227, owner "do everything") | confirmed unmanaged position flattened; phantom booked via closing; failed flatten retried | fcd8160 |
| Audit #6 full (opt-in) | PAYTIENCE_KEYSTORE=dpapi keeps the master key in Windows DPAPI (verify-before-delete); untested on real Windows | 50cd3a4, b11ca6a |
| Audit #2 CI | release job signs zips when the UPDATE_SIGNING_KEY secret exists (owner makes the key; secrets API not reachable here) | 6c2d977 |
| Marketing | landing page at 2x + 9:16 phone screens | d4755f0 |
| Marketing v2 | landing $150/month or $10,000 + 10-account weekly outcomes (simulated, disclaimer); uncut 9:16/16:9 screens; 3D video v2 (16:9 + 9:16, new short disclaimer, soft whooshes) | 3938ee3..42cd133 |
| Marketing v3 | fancier 3D video, 9:16 only (9 transitions, warm low chimes) | 2b3e35e |

## Open (owner decision or later work)
- Reconcile follow-up (owner decision): auto-flatten a position Paytience does not track on an armed account? Today it
  alerts + pauses only.
- Audit #1/#2 (copy protection + update integrity): separate release repo with no source token, Ed25519-signed
  update zips (needs a CI secret from the owner), thin client for customers (security/RESULTS.md §B).
- Audit #2: owner creates the key pair + GitHub secret, sends the PUBLIC key → embed it (SIGNING_HOWTO.md).
- #9 per-install dev secret: NOT built (owner 2026-12-08: the client version logs in with a license # instead).
- Part B in progress (owner "Do everything" 2026-12-08): Task 1.1 fix round 1, then 1.2 → Phase 8 in worktree
  partb-local, merged onto the branch after tonight's no-Part-B release.
- Step 3 Part B (multi-week, never on the Update button without the owner's go-ahead), W3/W5 data.
