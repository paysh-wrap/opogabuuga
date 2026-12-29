# Client mode — ideas to make it better for the 50 clients (2026-12-08)

Proposals only (nothing here is built or approved). They sit on top of the Part B plan
(`docs/superpowers/plans/2026-12-08-partb-multitenant-licensing.md`). Ranked by how much they help a client.
Every idea keeps the non-negotiables: no hedging, Lucid rules always on, PAPER by default, LIVE only through the
checklist + typed phrase, nothing disguised as manual trading.

## A. Onboarding (most clients fail here)
1. **Setup wizard, one screen per step, with a green tick each:** activate license → set password → install
   NinjaTrader + connect Lucid (screenshots of the exact screens we hit tonight: Multi-Provider, "NinjaTrader"
   connection, Simulation, Tradovate login) → install AnkhReflect (one-click ZIP + pairing secret copy button) →
   bridge test on Playback101 → add the Lucid account by picking it from the list the add-on reports (no typing IDs:
   tonight's LTTEJ5U15H7 vs LTE… mistake becomes impossible).
2. **Auto-generated pairing secret** shown once with a Copy button, pasted into the add-on, never emailed.
3. **"Is my setup OK?" doctor:** one button that runs every check (add-on connected, account visible, plan matches
   account size, drawdown type, attestation, pre-flight) and says in plain words what to fix.

## B. Safety for people who are not developers
4. **Client mode = no developer pages at all** (Backtest, Lab, lesser strategies, data cards, rule editing): already
   D199; client builds should not even ship them.
5. **Locked presets instead of knobs:** client picks "25K eval / 50K eval / funded" and a risk level; every number
   comes from the plan files, never typed.
6. **SEMI-AUTO for a client's first live session by default**, with one click to go FULL afterwards (optional
   setting per tenant, owner decides; D200 removed the forced warm-up).
7. **Heartbeat watchdog:** if NinjaTrader / the add-on drops during the window → push + email + Discord to that
   client within 60 s, and new entries blocked (already blocked; the alert is new).
8. **Never locked out:** D207 behaviour everywhere (a blocked update or failed check always leaves sign-in and the
   Flatten / Kill switch reachable).
9. **Account-ID guard:** refuse to save an account ID the add-on does not report; warn when the plan size does not
   match the Lucid balance.

## C. Daily experience
10. **One "Today" card per client:** am I live, what ran, P&L, distance to MLL/DLL, consistency %, payout progress,
    next news blackout. Phone-friendly.
11. **Daily summary message** at the close (Discord/email): trades, P&L, rule room left, anything that needs action.
12. **Plain-language reasons** for every skipped trade ("skipped: news in 10 min", "skipped: consistency cap").
13. **Pause / resume for the day** in one tap (holiday, travelling), no settings dig.

## D. Owner (you) running 50 tenants
14. **Owner dashboard:** all tenants in one table — live/paper, add-on connected, armed accounts, today's P&L,
    breaches, last error, app version. Red row = needs you.
15. **Fleet update control:** stage an update to 1–2 tenants first, then everyone; block updates during market
    hours; see who is on which version.
16. **Remote help without passwords:** tenant can press "share diagnostics" (logs + settings, no secrets).
17. **License admin:** issue / revoke / move to a new PC in one place; seat count; expiry reminders.
18. **Central signals once, fan out to all tenants** (Part B phase 6) so 50 TradingView setups are not needed.

## E. Business / compliance (check before launch)
19. Written OK from Lucid that clients may use the add-on for automation on their own accounts.
20. Terms of service + risk disclosure each client accepts in the app (stored with date/version).
21. Legal advice on whether running software for other people's trading accounts needs registration where they live.
22. NinjaTrader license each client needs for live trading with add-ons.

## Suggested order
A1–A3 and B7–B9 first (they remove tonight's exact pain points), then C10–C12, then D14–D15, while E is checked in
parallel. All of it waits for Part B phases 1–5 and the owner's go-ahead.
