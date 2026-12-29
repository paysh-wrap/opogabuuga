# UI upgrade done (2026-12-08, frontend only, not committed)
Changed: frontend/src/pages/Today.tsx, components/MobileDock.tsx, components/Layout.tsx, components/HindsightNote.tsx, mission.css.
- Today hero (P&L ▲/▼, cushion to MLL, DLL left from /api/dashboard, SAFE/BLOCKED chip with reasons, existing attest -> Ready to trade flow); "—" when unknown. Projection notice in collapsed details. Empty Trades/Signals = one line. Page H1 hidden on phone.
- Phone: top tab strip hidden, dock = 5 items + More sheet (all pages). Kill switch stays in header (unchanged); header wraps, no clipping.
- Contrast: blueLight for notice/secondary text on phone, 14px body, 44px buttons/dock.
Tests: vitest 48 files / 202 tests pass; tsc clean; vite build ok. Screenshots: ./after/today-phone.jpg, today-desktop.jpg (scratch DB, server stopped).
