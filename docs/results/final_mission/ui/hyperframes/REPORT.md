# UI rebuilt on the HyperFrames design + motion language

## Built (frontend/src/motion/, no new dependency, no GSAP)
| Component | HyperFrames unit adapted | Notes |
|---|---|---|
| CountUp | count-up | power3.out tween ~0.9 s via existing useCountUp, lands exactly, one 1.07 scale pulse (WAAPI); never animates on mount/refetch with same value; reduced motion = instant |
| ChartStory | chart-story | bars / line / donut / progress; staggered grow, line draw, sweep, fill; values always printed; theme blue/gold only |
| Assemble | grid-card-assemble | 0.65 s power3.out, 0.1 s stagger, 12 px slide, no wrapper (class + CSS var cloned onto children); mount only |
| TitleLockup | titlecard-lockup | kicker "Paytience", wordmark = page h1, gold hairline draws, label; timings 0.45/0.85@0.25/0.55@0.9/0.5@1.3 s |
| GlassCard + global glass CSS | liquid-glass-widgets, ios26-liquid-glass | `.rounded-xl.bg-card`, `.rounded-lg.bg-card` get blur/highlight/hairline on every page; inputs stay plain |
| AuroraBackground | aurora-drift | 3 radial-gradient blobs, transform-only loop, paused when tab hidden |
| Ticker | news-ticker | latest 5 notifications (same ["notifications"] query as the bell), header, hidden on phone, static under reduced motion |
| BadgePop | badge-pop | READY/BLOCKED chip, re-pops when its label changes |

Applied: Layout (aurora, glass header/dock via CSS), Header (Ticker), Today (TitleLockup, CountUp P&L/cushion/DLL, ChartStory progress for MLL room + DLL left, Assemble list of BLOCKED reasons, BadgePop chip, GlassCard), MissionBento (CountUp incl. gauge, Assemble), TitleLockup on 14 pages (Trade, Dashboard, Connections, Journal, Replay, Automation, Lab, Risk, Strategy, Accounts, Settings, Signals, Order Flow, Payouts, Today). Tab titles unchanged ("Paytience · <Page>").

## Files
New: src/motion/{CountUp,ChartStory,Assemble,TitleLockup,GlassCard,AuroraBackground,Ticker,BadgePop}.tsx, prefs.ts, index.ts, hyperframes.css, motion.test.tsx.
Changed: main.tsx (css import last), Layout.tsx, Header.tsx, MissionBento.tsx, Today.tsx, 14 page headers, TodayHero.test.tsx (blocked reasons are now one list item each, so the joined-string assertion became two), docs/LICENSING.md.

## Checks
tsc -b --noEmit: clean. vitest: 50 files, 211 tests pass (6 new). eslint src: clean. npm run build: ok.

## Screenshots (real app, scratch DB, temp admin)
today / dashboard / strategy / risk / accounts at desktop 1440x900 and phone 390x844 (JPEG q80) in this folder. No horizontal overflow at 390 px.

## Not done
- No screen recording / GIF.
- BlockedReasons "Blocked:" no longer a single joined sentence (chip tooltip still has the joined text).
- Dashboard numbers beyond MissionBento (e.g. tables) do not count-up.
- The CountUp does not tween the first value from 0 (by design: refetch/mount must not replay).

## Pass 2
- Today hero: P&L ~3x larger (clamp 2.9-5 rem) CountUp with sign and triangle; MLL room and DLL left real bars with value, max and % printed, building one after the other; BLOCKED reasons an Assemble list with gold bullets.
- Dashboard: new "Net P&L, last 7 sessions" ChartStory bars panel (src/components/RecentDays.tsx) from the existing /api/pnl/daily; hidden when no closed trades. No backend change.
- Phone: the Today TitleLockup was hidden by my own CSS rule; removed, it now shows on phone (smaller wordmark).
- CountUp test is deterministic: fake timers (rAF + performance), asserts a mid-tween value then the exact landing.
- Screenshots re-taken (4.5 s wait) on a scratch DB seeded like e2e: paper EVAL account created and armed via the app API, 8 closed paper trades inserted into the scratch DB. The hero P&L stays $0.00 because the dashboard day P&L comes from live engine state, not DB rows; cushion $1,000 and DLL $600 bars are real account values.
- Clips: today-entrance-phone.mp4, today-entrance-desktop.mp4 (H.264, yuv420p, faststart, CRF 28), today-entrance-phone.gif (1.2 MB).
