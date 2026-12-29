# The Vault: 3D Dashboard and menu (slice 1)

Approved by the owner 2026-12-25 ("Yes"; "Use all these" for the four libraries). UI only: no engine, risk, rule or API change.

**Why:** the 3D (D231) is mostly backdrop, the Dashboard buries the accounts under ~15 blocks, and the menu is one strip of 17 pages.
**Goal:** see every account's safety at a glance in 3D, then what needs action, then details.
**Not in this slice:** other pages, the members' app, a release build.

## What it does
- Account towers from `/api/dashboard`: height = MLL room / max loss, inner fill = DLL left / DLL, top ring = eval progress
  (`/api/today/plan` eval_pace). Paused or failed = dark. Unknown = wireframe at a neutral height, "—" in the label. Never mock data.
- Every tower has a real HTML button with the same values: works by keyboard, screen reader, and with no WebGL.
- Default account = paused/failed first, else the smallest MLL room. Tapping a tower or card opens its details.
- Trade ribbon: closed trades from `/api/today` (last 24 h): wins gold and up, losses blue and down.
- "Needs you": paused/failed/plan error/near kill/idle accounts, approvals, attestation, pre-flight, calendar, mandatory connections.
  If a source cannot load it says so. It never says all clear on missing data.
- Remaining blocks in tabs. Cooldowns, "Why no trade?" and the approval queue stay outside tabs.
- Menu: Trade / Money / Setup / Review, a 3D side rail from 1024 px. Below that the existing strip and dock stay (D231).

## Rules kept
Blue/gold text only. Safety surfaces flat. Reduced motion, Motion OFF, Data Saver or no WebGL = no canvas and no animation.
three stays out of the main bundle. No fonts, HDRs or scripts from a CDN (CSP is `default-src 'self'`).

## Approaches
1. **React Three Fiber scene on the Dashboard + HTML controls (picked):** real 3D, text stays readable.
2. CSS-only 3D: lighter, but looks like what is there now.
3. All UI inside WebGL (uikit): most 3D, but worse text and accessibility.

## Libraries (all MIT, checked on GitHub 2026-12-25)
@react-three/fiber 8 and @react-three/drei 9 (React 18 lines), motion 11, plus adapted source from Magic UI (MagicCard,
BorderBeam, NumberTicker) and Motion Primitives (AnimatedBackground, TransitionPanel). Notices: frontend/THIRD_PARTY_LICENSES.md.
