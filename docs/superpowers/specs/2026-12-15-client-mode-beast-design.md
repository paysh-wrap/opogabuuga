# Paytience Client Mode ("Part B", new goal) — Design

> Canonical copy now lives in paysh-wrap/beast (same path). This copy is kept only for history.

Date: 2026-12-15
Status: Awaiting owner approval (all open questions answered 2026-12-15)
Supersedes: the multi-tenant hosted-engine Part B (`docs/superpowers/plans/2026-12-08-partb-multitenant-licensing.md`,
spec `2026-12-07-code-protection-licensing-design.md` §8/§10b). Those documents stay for history; this design replaces
their architecture.

Hard rule for every step of building and testing this: **never touch real or Lucid accounts, no live trading.**
Everything is built and tested against NinjaTrader Sim101, fakes, a test relay and Stripe test mode.

## 0. Repo placement — EVERYTHING IN BEAST (owner, 2026-12-15; binding, supersedes any placement below)

- **beast** holds all client-mode code: the relay, the **Clients tab** (owner admin UI served by the relay, reached only
  over Tailscale/localhost), the **feed runner** (client feeds), trade signing, payments, referrals, Telegram bot, the
  client app, the AnkhReflect copy, the contract, the deploy guides, and this design + the build plan.
- **opogabuuga** gets exactly ONE change: a "Clients" link/tab in the developer app that opens beast's Clients page
  (e.g. `http://127.0.0.1:<relay-admin-port>/clients`). Its trading code, engine, rules and tests are untouched.
- **Feed runner and the engine:** on the owner's server only, the feed runner installs opogabuuga's backend package
  (`backend/`, read-only, pinned commit) as a dependency and calls the engine's pure functions unchanged. The engine is
  never copied into the beast repo and never packaged into a client build. beast CI has two separate build targets:
  `server` (may depend on opogabuuga at install time) and `client` (must not); a guard test fails the client build if
  any opogabuuga module, rule yaml or strategy text is importable or present in the bundle.
- Wherever sections below say "developer app" for the Clients tab, client feeds, Publish to clients, Pause all
  clients, trade signing or relay sync, read "beast (server side)". The owner's own alerts stay on Discord in the
  developer app; client-event notifications to the owner are sent by beast to the same Discord webhook (owner pastes
  it into beast's Clients settings).

---

## 1. Intent and why

The owner wants to sell access to Paytience's trades to paying clients without ever giving away the strategies.

- **Developer mode** stays the owner's own app (opogabuuga), unchanged, self-updating from GitHub releases.
- **Client mode** is a separate, stripped-down app built from a separate private repo (**paysh-wrap/beast**) so strategy
  code can never leak into a client build. It looks like Paytience, has no strategy code and no developer settings, and
  places trades in the client's own NinjaTrader 8 through the existing AnkhReflect add-on.
- Clients unlock it with a **token key**. A valid key receives trades; an expired (after grace) or cancelled key stops.
- One owner-run **Windows server** hosts the developer app, the owner's NinjaTrader and the relay that sends trades to
  clients. Clients only ever connect to that server, never to the owner's home PC.
- The owner manages everything from a new **Clients tab** in the developer app: keys, trials, payments, referrals,
  what clients receive, and an emergency stop.

Business shape (owner, 2026-12-15): **$150 per month**, a **$10,000 Lifetime + Add Your Strategy** tier, 3-hour
trial keys, and a 20% referral program. First target: pilot clients on Sim, then a handful of paying clients.

## 2. Goals

- G1. A client build that contains zero strategy, risk-rule or decision code, and no developer settings.
- G2. Token keys issued, renewed, cancelled and reset from the owner's Clients tab; checked by the server on every
  connection; 30-day validity, same key on renewal, 7-day countdown, 3-day grace.
- G3. Clients receive finished, signed trades (sized from their own Lucid plan) and place them in their own
  NinjaTrader with mandatory stop and target.
- G4. Client feeds are completely isolated from the owner's own trading.
- G5. Payments (Stripe automatic; Cash App and Bitcoin owner-confirmed) renew keys; referrals earn 20%.
- G6. Client app updates itself from its own signed feed, with an Update button.
- G7. Simple, honest, beginner-friendly client UI (setup checklist, plain words, no jargon, no secrets).

## 3. Non-goals

- NG1. Changing any strategy, risk rule, Lucid rule or the developer app's trading behaviour. The engine stays
  byte-for-byte; client feeds reuse it.
- NG2. Prop firms other than Lucid at launch (later: one checked rules file per firm).
- NG3. Order Flow and the combined MAIN + Order Flow option for clients at launch (later, only after a held-out test
  on real order-flow data).
- NG4. Making the client app impossible to reverse-engineer. It is made empty of value instead.
- NG5. A general billing system. Only what the Stripe links, Cash App, Bitcoin and referral payouts need.

## 4. Anti-goals (failure even if it "works")

- AG1. Any strategy logic, rule code, settings or descriptions of how a strategy works reaching a client.
- AG2. A client feed, client switch or client event changing the owner's own trades, switches, hedge lock, day stops,
  kill switch, P&L or history.
- AG3. A compromised relay or network being able to place unbounded orders, swap the payment address, or push an
  unsigned update to clients.
- AG4. Silent failure: a dropped link, failed payment, failed update or failed order with no banner, alert or log.
- AG5. A client entering a trade late (stale entry) or holding opposite positions.
- AG6. Weakening any existing safety rule (CLAUDE.md non-negotiables) to make this easier.

## 5. Constraints

- C1. Strategies, rules and sizes live in opogabuuga only (`backend/app/engine`, `risk`, `management`, `phases`,
  `config/rules/*.yaml`). beast may contain: the client app, the relay, the AnkhReflect add-on copy, an allow-listed
  copy of UI components, and the message/wire contract. A CI check in beast fails the build if strategy modules,
  rule yamls or strategy-describing text appear.
- C2. Clients need NinjaTrader 8 on Windows, running with the client app during trading hours.
- C3. One server (Contabo Cloud VPS 6: 6 vCPU, 12 GB, Windows Server, Auto Backup, US Central, 1-month term), bought
  only when the first client is ready. Needs a domain. Owner dashboard reachable only through Tailscale; Remote
  Desktop locked down. Ask Lucid in writing whether trading the owner's accounts from a VPS is allowed.
- C4. Both repos stay private. The developer updater keeps its read-only token; clients never need a GitHub token.
- C5. Pre-launch (before taking money): futures lawyer check (CTA registration, paid referrals / solicitor rules,
  affiliate disclosure, terms wording, hypothetical-performance warning), written OK from Lucid that clients may use
  the add-on for automation on their own accounts, terms of service + risk disclosure.

## 6. Approaches considered

**A. Developer app makes the trades, a light relay passes them on (CHOSEN).**
The owner's developer app already runs the engine. It runs extra paper "client feeds" and sends finished, signed
trades to a small relay that checks keys and forwards to clients. Strategy never leaves the owner's server.
Trade-off: clients depend on the owner's server being up; the developer app gains a Clients tab and client feeds.
Chosen because it reuses everything already built, keeps the relay small and keeps strategy code off client machines.

**B. Hosted multi-tenant engine (the Dec 8 Part B, REPLACED).** One server runs a full Paytience per customer
(tenants, per-tenant logins, accounts, rules). Rejected for the new goal: large rework of every table and endpoint
(only Task 1.1 of 8 was ever built), and the owner now wants a separate client app in its own repo.

**C. TradingView sends finished orders straight to clients.** Simplest relay, but the alerts are raw pattern events
(`C1_SWEPT`, `MSO_CHOCH`, …); turning them into trades needs the engine. Moving the logic into Pine loses every engine
gate. Rejected.

## 7. Architecture

```
 TradingView alerts ──HTTPS──▶ ┌──────────────── Owner's Windows server ────────────────┐
                               │ Developer app (opogabuuga)                              │
                               │  • owner's own trading → owner's NinjaTrader (unchanged)│
                               │  • client feeds (paper, per strategy × plan)            │
                               │  • Clients tab                                          │
                               │        │ signed trade messages, key list, settings      │
                               │        ▼  (localhost)                                   │
                               │ Relay service (beast, own limited Windows user)         │
                               │  • key checks • fan-out • update feed • payments hooks  │
                               │  • Telegram bot • trial/referral bookkeeping            │
                               └──────────────┬──────────────────────────────────────────┘
                                   HTTPS/WSS  │  one public address (domain), Caddy in front
                 ┌────────────────────────────┼───────────────────────────┐
                 ▼                            ▼                           ▼
        Client PC / client VPS          Client PC                  Stripe webhooks
        Client app (beast) ─localhost─▶ AnkhReflect in NinjaTrader 8 ─▶ client's broker
```

- Public entry: one domain behind Caddy (Windows build): `/webhook/tradingview` → developer app (as today's webhook,
  replacing the ngrok tunnel on the server), `/relay/*` (WebSocket + key + updates) and `/stripe/webhook` → relay.
  Everything else (owner dashboard) is not exposed; owner uses Tailscale.
- The developer app and the relay talk over localhost. The developer app is the **source of truth** for keys,
  settings, payment details and published feeds; it pushes changes to the relay. The relay keeps a copy so it can
  check keys and expiry even if the developer app restarts.
- Owner's live trading has priority: client feeds and relay run at lower priority; a busy relay can never delay the
  owner's orders.

## 8. Client feeds (developer app, opogabuuga)

- A **client feed** = one offered strategy × one Lucid plan, run as a paper run by the existing engine on the server.
  At launch: NOISE and CANDACE × the 9 Lucid plans in `config/rules/` (Daily 25K; Flex 25/50/100/150K; Pro
  25/50/100/150K). Feeds produce trades whether or not the owner's own accounts trade.
- **Isolation (binding):** feeds never place orders on the owner's accounts; the owner's strategy switches don't affect
  feeds and vice versa; the owner's hedge lock, day stops and kill switch count only real accounts (feeds have their
  own separate copies); feed trades appear only in the Clients tab, never in the owner's P&L, trade history or
  dashboard.
- **Own settings copy:** each feed uses its own versioned copy of the strategy settings. The owner's changes reach
  clients only when the owner presses **Publish to clients** (shows the diff, versioned, audited, one-click rollback).
- **Size:** comes from the plan's existing rules (the same per-plan sizes the owner's app uses).
- Lifetime buyers' **private feeds** (§17) are feeds allowed only for that one key.
- Later strategies (Order Flow, MAIN + Order Flow) are added as new feeds; the client strategy list comes from the
  server, so no client rebuild is needed.

## 9. Trade messages and client-side safety

Message (JSON, versioned `v`, sent relay → client):
`{v, msg_id, trade_id, feed_id, action: ENTER|MOVE_STOP|EXIT|FLATTEN_ALL, instrument: MNQ|MGC, side, qty,
stop, target, sent_at, expires_at, sig}`

- Signed by the **developer app's signing key** (Ed25519); clients verify with the public key built into the app. The
  relay only forwards — it cannot create or alter trades.
- ENTER expires about 30 s after `sent_at`; a late entry is skipped and listed ("2 trades missed while offline").
  MOVE_STOP / EXIT / FLATTEN_ALL for the client's open trades are delivered (and replayed on reconnect) until flat.
- Never carries: score, reasons, indicators, settings, or anything describing how the trade was found.
- **Client-side safety (enforced in the client app, independent of the server):** every entry needs stop + target or
  it is refused; only instruments allowed on the key; qty clamped to the key's max contracts; if the fill lands at or
  beyond the stop → flatten immediately; never opposite positions on the same instrument (second trade skipped);
  plan limits enforced (below); duplicate `msg_id` refused.
- **Plan limits:** the client picks their Lucid plan; the server sends only that plan's numbers (daily loss limit, max
  contracts). The client app watches the client's **real** NinjaTrader P&L and stops new entries for the day when the
  daily loss limit is reached. Rule code never ships.
- Contract month mapping, bracket placement, OCO and fills reuse AnkhReflect (BracketGuard, ContractMap, self-test).

## 10. Token keys and the key lifecycle

- Format: random, high-entropy key shown once (e.g. `PX-XXXX-…`); stored server-side **hashed**; logged only by key
  id. One device per key (bound on first activation); **Reset device** in the Clients tab.
- Per key: client name, status, expiry, plan(s) allowed, strategies allowed, max contracts, allowed instruments,
  referral code, referred-by, tier (monthly / lifetime / trial), terms version accepted, last seen, online now.

| When | Client sees | Trading |
|---|---|---|
| > 7 days left | normal | normal |
| 7 days → expiry | ⏳ "Your key expires in N days — Click to renew" (every page; urgent on last day) | normal |
| Grace days 1–3 | 🔴 "Your key expired — trading stops in N days unless renewed — Click to renew" | normal |
| After grace | login page: "Key expired — renew or contact support" | no new entries; open trades managed until flat |
| Cancelled | login page: "Key cancelled — contact support" | stops immediately, no grace; open trades managed until flat |

- **Renew** (manual button or confirmed payment) adds 30 days to the current expiry; during grace, from the
  **original** expiry date (grace days are not free). Same key; the client does nothing.
- Owner is notified at 7 days, at expiry and when grace ends; Clients tab shows Active / Expiring / Grace (Nd left) /
  Expired / Cancelled / Trial / Lifetime.
- Lifetime keys never expire (no countdown, grace or renew UI).
- Revocation latency: a cancel reaches the relay at once and drops the client's connection within seconds.

## 11. Trial keys

- **Generate trial key** in the Clients tab. Lasts **3 hours from first use**; no grace, renewal or extension; one
  device. Listed as "Trial — 2h 13m left".
- Client can open and click every tab. Disabled ("Not available on a trial key"): NinjaTrader install/connect
  (AnkhReflect installer), every action on Connections, setup checklist steps 1+.
- **The relay never sends trade messages to a trial key** (server-enforced, not just hidden in the UI).
- Dashboard and Trades show a realistic **sample** day, every item and page labelled "Demo — example only". Sample
  data exists only in trial mode (scoped exception to the no-mock-data rule).
- Top of every page: "⭐ Click To Upgrade To Real Token Key" + time left → opens the **Upgrade** page (§13).

## 12. Client app (beast/client)

- Stack: Python backend without engine + the Paytience React UI, packaged with PyInstaller for Windows (same pattern as
  `desktop/paytience_client.py` / `paytience_client.spec`). UI comes from opogabuuga through an **allow-list sync
  script** (approved components only; strategy pages and decision-math files like `frontend/src/lib/orderflow.ts`,
  `insights.ts` can never be copied); beast CI fails if a non-allow-listed file appears.
- **Login:** username + password + **token key** (replaces the developer password). First launch: key → choose username
  and password → accept terms → setup checklist. Key is checked with the server at every login.
- **Menu (in order):** Dashboard · Trades · Accounts · Strategies · Connections · License · Opportunity · Updates ·
  Profit calculator · Support. Extra screens: Terms, Setup checklist, Upgrade (trial).
  - **Dashboard:** today's P&L, open position, recent trades (from their own NinjaTrader), **Flatten now**.
  - **Trades:** history (real trades; sample on trial).
  - **Accounts:** pick NinjaTrader account and Lucid plan.
  - **Strategies:** only strategies the key allows (all others never sent); name + short owner-approved description
    + on/off. Launch: NOISE ("Intraday trend strategy on Micro Nasdaq. A few trades a week, every trade protected by a
    stop."), CANDACE ("Morning session strategy on Micro Nasdaq. Fewer trades; tested on a smaller sample.").
  - **Connections:** server link, NinjaTrader connection (Reconnect, Run test), Telegram link. Clients see
    "NinjaTrader connection", never the name AnkhReflect.
  - **License:** key status, days left, **Renew section** (payment options §13), lifetime card.
  - **Opportunity:** referral program (§14).
  - **Updates:** Update button (§15).
  - **Profit calculator:** same calculation as the developer dashboard's IncomeProjection (computed on the server),
    simplified: Plan, Funded accounts, Live accounts → "About $X a week per account / about $Y a week in total", one
    plain line per figure, warning "Based on past test results — not a promise. Funded accounts are often lost."
    Hidden defaults for micros, size profile, payout cadence, growth.
  - **Support (last):** email **thecodeofpaytience@gmail.com** (tap to email) and Telegram **t.me/Theonewhohelped**
    (open in Telegram). "Need help?" links from banners, Upgrade and Renew.
- **Setup checklist (first launch):** 0 Install NinjaTrader 8 (auto-detected; button to NinjaTrader's official
  download page, URL verified at build time, 3 short steps) · 1 Connect NinjaTrader (one click: AnkhReflect install +
  Sim self-test, existing D238/D246) · 2 Pick account and plan · 3 Turn on a strategy → Dashboard. Includes the optional
  VPS tip (§16).
- **Banners:** disconnected (NinjaTrader or server, with button to Connections), renewal countdown / grace, trial,
  "Trading paused by provider", update available. Every failure is visible (AG4).
- **Flatten now:** Dashboard + header; closes open positions and cancels working orders in NinjaTrader with one
  confirm; works even when the key is expired or the server is unreachable (acts locally via AnkhReflect).
- **Terms:** shown on first launch and whenever the owner publishes a new version; "I accept" required; stored
  server-side with key id, date, version.
- All client-facing text is brief and reveals no proprietary details (no rules, indicators, times, stops, filters).
- Key stored with Windows DPAPI; logs never contain the key.

## 13. Payments

Payment options appear on the trial **Upgrade** page and the full key's **License → Renew** section, in this order:

1. **Stripe** — "⭐ Recommended" banner above it. $150 / 30 days, renews automatically; card, Apple Pay, Google Pay,
   Cash App Pay and other Stripe methods. Link: `https://buy.stripe.com/6oU00ier4gh1dtrcA1a7C00`; the app appends
   `?client_reference_id=<key id>` (never the key). The relay verifies Stripe's signed webhook
   (`checkout.session.completed` / `invoice.paid`), renews the key 30 days, syncs the developer app, notifies the
   owner, clears the client's banner within seconds. A failed charge leads into grace. Refund/dispute → owner notified
   (no automatic cancel).
2. **Cash App** — `$RisingOfTheGrands` (Paytience), copy button; note "Renew-(your name)" (trial upgrades:
   "Join-(your name)"). Client presses **I've paid** → owner notified → owner checks Cash App → **Confirm payment** in
   the Clients tab → renewed 30 days.
3. **Bitcoin (Advanced Option, Not Beginner)** — last. Live BTC amount equal to $150 at that moment (public price
   source; quote valid 15 min with countdown, then refreshes), copy button for the amount; receiving address
   `3EFG39tNQgM36dveZo92S4PuVcVawA6573` with copy button and QR code; bold warning: "Always copy and paste the address.
   Never type it in. A wrong address means your payment is lost forever." Network fee on top. Client pastes the
   transaction ID → **I've paid** → owner verifies → **Confirm payment** → renewed.
4. **Lifetime Access + Add Your Strategy — $10,000** (separate card):
   `https://buy.stripe.com/5kQ4gyaaO6Grexv8jLa7C01` → on confirmed payment the key becomes lifetime (§17).

- **Layout (owner, 2026-12-15): Stripe is the biggest option.** The Stripe card is first, full width, the largest
  card and button on the page, with the "⭐ Recommended" banner. Cash App and Bitcoin sit below it as smaller cards
  under an "Other ways to pay" heading (Bitcoin last). The Lifetime card follows as its own section. Same on the
  trial Upgrade page and the License Renew section; in the Opportunity tab, Stripe (automatic payouts) is likewise
  the biggest payout option.
- All payment and contact details are set in the Clients tab (not hard-coded), sent by the relay **signed with the
  owner's key**; the client app refuses unsigned or altered details (a hacked server cannot swap the Bitcoin address).
- Clients tab: **Test links** button checks every link before publishing. Checked 2026-12-15: both Stripe links,
  Cash App and Telegram respond (HTTP 200); Stripe price/product must be click-tested by the owner.
- Owner to verify in Stripe: the $150 link is a recurring monthly subscription.

## 14. Referral program (Opportunity tab)

- Each full key has an invite link/code. When an invited person's payment is **confirmed** (Stripe automatically;
  Cash App/Bitcoin on owner confirm), the referrer earns **20%**: **$30 per paid month** of a $150 member, **$2,000 one
  time** for a $10,000 lifetime sale. One level only.
- **Holds:** monthly referral payouts are paid **7 days** after the referred payment is confirmed; lifetime referral
  payouts after **14 days**. Tab shows "Pending — pays on <date>". Refunds/chargebacks after payout are clawed back
  from future earnings.
- Tab shows: invite link + copy, invited, paying now, earned this month, paid to date, pending.
- **Getting paid:** Stripe Connect Express (main, automatic — bank or debit card entered on Stripe's own page; Stripe
  handles 1099s) or, as manual extras, PayPal email / $Cashtag / Bitcoin address. Manual payouts appear on the Clients
  tab's daily **Pay today** list ([Copy] [Mark paid]). No bank details or tax IDs are ever typed into the app.
- Affiliate disclosure shown with the invite link ("I earn a commission if you join"); lawyer check (C5).

## 15. Client updates

- beast CI builds the client app, signs the release with the owner's **update key** (GitHub encrypted secret, never on
  the server), uploads it to the relay. Client app checks, shows "Update available — Install"; verifies the signature
  and sha256; installs and restarts; refuses downgrades; blocked while a position is open ("Close your position to
  update"); rolls back if the new version doesn't report healthy (same pattern as `backend/app/updater.py`).
- AnkhReflect add-on updates are delivered through the same feed.
- During Sim testing a test relay serves updates.

## 16. Client hosting guidance

Help + optional tip in the setup checklist: keep the PC plugged in, sleep off, NinjaTrader and the app open
9:00–16:45 ET, solid internet. "Can't leave your PC on all day, have unreliable internet, or always on the move? Run
Paytience on a Windows VPS — about $20–25 a month (8 GB memory recommended, 4 GB minimum, US Central region)." Guide
includes installing NinjaTrader + the client app and checking the prop firm's VPS rules. Open trades keep stop+target
at the broker (VERIFY per NinjaTrader connection type during the build).

## 17. Lifetime tier ($10,000)

- Key never expires. "Add Your Strategy": the owner builds the buyer's own strategy on the server as a **private client
  feed** visible only on that buyer's Strategies tab. Custom work: code, backtest, maintain.
- Buyer's strategy code lives only in opogabuuga's server-side code, never in beast or any client build; it passes every
  normal safety rule (stop+target, plan limits, never hedge); the buyer receives a held-out backtest report and switches
  it on themselves. Intake: a short written description (form in the License tab).
- Terms define "lifetime" and what happens if the service ends.

## 18. Owner's Clients tab (developer app)

- List of keys (name, masked key, status, expiry/time left, tier, plan, strategies, max contracts, online now, device,
  app version, terms version, referred-by) with **Issue key**, **Generate trial key**, **Renew 30d**, **Cancel**,
  **Reset device**, **Confirm payment** (Cash App/Bitcoin), edit allowed strategies / max contracts / instruments.
- **Publish to clients** (feed settings, diff + rollback) and strategy descriptions (owner-approved text).
- **Payment & contact settings** (Stripe links, Cashtag, Bitcoin address, support email, Telegram), signed on publish;
  **Test links**.
- **Payments log** (who, amount, method, date, renewed to), **Referrals** (who invited whom, earnings, holds) and the
  **Pay today** list.
- **Pause all clients** (red, confirm): relay refuses all new entries to every client at once; exits and stop moves
  still flow; clients see "Trading paused by provider"; only **Resume** restarts it; audited.
- Client-feed trades and results (separate from the owner's own).
- Owner notifications (Discord, unchanged): expiring/grace/expired keys, payments, "I've paid" claims, refunds/disputes,
  referral payouts due, clients offline during trading hours.

## 19. Alerts

- **Clients: Telegram.** "Connect Telegram" (one tap) links the client to a Paytience bot owned by the owner (bot token
  encrypted on the server). Alerts: trade opened/closed (+P&L), NinjaTrader or server disconnected, key expiring/grace,
  trading paused by provider; each type on/off. Narrow reversal of D90 for client alerts only; record a new decision.
- **Owner: Discord**, unchanged; no Telegram in the owner's alert path.

## 20. Security summary

- Trades signed by the developer app; payment/contact details signed by the owner's key; updates signed by the update
  key kept off the server. Clients verify all three.
- Keys hashed at rest; one device per key; activation rate-limited; key never in logs, URLs or payment links.
- Client-side hard caps (instruments, max contracts, mandatory stop/target, plan loss limit) bound what even a fully
  compromised channel could do.
- Relay runs as a limited Windows user; only 443 (and 80 for certificates) public; dashboard via Tailscale; RDP only
  via Tailscale with a long password; Auto Backup on.
- Stripe webhook signature verified; TradingView webhook keeps its existing secret, freshness and duplicate checks.

## 21. Repos and what lives where

- **beast:** `client/` (app backend + synced UI + packaging), `relay/` (Windows service), `addon/AnkhReflect/` (copy),
  `contract/` (message schema + test vectors), `tools/sync_ui.py` (allow-list), CI (tests, no-strategy guard, signed
  release, upload to relay).
- **opogabuuga:** only the "Clients" link in the developer app (see §0).

## 22. Build order (each phase testable on Sim / fakes / Stripe test mode)

1. Contract + signing (message schema, Ed25519 keys, test vectors in both repos).
2. Relay core: key store, activation, device binding, WebSocket fan-out, expiry/grace/cancel, trial rules, pause-all.
3. Developer app: Clients tab (keys, trials, renew/cancel/reset), client feeds with isolation tests, Publish to clients.
4. Client app: login with token key, terms, setup checklist, AnkhReflect link (Sim101), client-side safety, Flatten now.
5. Client UI pages: Dashboard, Trades, Accounts, Strategies, Connections, License, Updates, Profit calculator, Support,
   banners, trial sample data, Upgrade page.
6. Payments: Stripe (test mode) webhook + auto-renew; Cash App/Bitcoin "I've paid" → Confirm; signed payment details;
   Test links.
7. Referrals: invite links, crediting, holds, clawback, Pay today, Stripe Connect (test mode).
8. Telegram client alerts; client update feed + Update button.
9. Server deploy guide (Windows: Caddy, services, Tailscale, RDP lockdown, backups) and client VPS guide.
10. Pilot: 1–2 clients on Sim, then owner decision to go further (after C5 legal/Lucid checks).

## 23. Left to the builder

Exact table layouts, file names inside each package, the BTC price source and QR library, retry/backoff values,
UI styling within the existing Paytience theme rules (§18 of CLAUDE.md: "Paytience" on every page, blue/gold fonts),
and test structure — following the existing conventions in opogabuuga (pure modules, tests first, Decimal for money).

## 24. Builder-check resolutions (reviewer read the doc cold; calls below are the designer's unless marked owner)

- **Instruments:** MNQ and MGC only (MES was removed, D1/D192). Launch strategies trade MNQ.
- **Engine wiring:** engine *logic* stays byte-for-byte. Adding a per-feed context (own settings copy, own hedge lock,
  own day-stop/kill-switch state, own trade store) to the plumbing that calls the engine is allowed and required for
  isolation. Acceptance for Phase 3: (a) isolation tests (owner and feeds cannot affect each other in any direction);
  (b) replay parity: a feed's trades equal the owner's own paper run for the same inputs, settings and account state.
- **Entry fills:** client ENTER is a market order; stop and target stay the feed's absolute prices. Skip the entry if the
  live price is already more than a slippage tolerance (sent per instrument with the plan numbers, default 4 ticks MNQ /
  2 ticks MGC) beyond the feed's entry, or if R:R after the fill would fall below the feed's minimum; flatten if the fill
  lands at or beyond the stop. qty = min(feed qty, key max). One position per instrument per client account: if two
  enabled strategies signal the same instrument, the first wins and the second is skipped ("Skipped: position already
  open"); opposite side always skipped.
- **Time-based flats when the client is offline:** the server sends, with the plan numbers, the day's flat deadlines
  (16:40 auto flat, Lucid 16:45 cutoff, news flat windows, early closes). The client app runs a simple local timer that
  flattens at those times even if the relay is unreachable. These are times, not rule code. Residual risk (client PC off
  entirely) is shown in Help and the terms: broker-held stop/target only.
- **Client daily-loss watch:** baseline = account value at the start of the CME session (18:00 ET previous day) from
  NinjaTrader; measured on realized + open P&L; new entries stop when the loss reaches the plan's DLL minus a small
  buffer (sent as a number). MLL tracking is NOT done client-side (it needs trailing-peak rule logic); Lucid's own MLL
  stays the backstop, and Help says so.
- **Stripe mapping:** on the first `checkout.session.completed`, store Stripe customer id + subscription id against the
  key (from `client_reference_id`); later `invoice.paid` renewals match by subscription id. `invoice.payment_failed` →
  owner notified, key runs into grace as normal; subscription cancelled → no more auto-renew, key expires normally.
  Trial upgrade issues a NEW full key (shown once after payment, also emailed/Telegram-able by the owner); the trial key
  just runs out. Referral: an invite link opens a sign-up page that creates a pending sign-up id (carrying referred-by)
  used as `client_reference_id`; the new key inherits referred-by. Owner must enable Stripe Connect (Express) in test
  mode before Phase 7.
- **State authority:** the developer app owns configuration (keys' settings, feeds, payment/contact details, publish).
  The relay owns events it witnesses (payments, first-use stamps for trials, connections, I've-paid claims) and writes
  them to an append-only ledger that the developer app ingests; key expiry = derived from the ledger, so both sides
  compute the same answer. If the developer app is down, the relay still renews from confirmed payments and enforces
  cancel/expiry from its copy; on reconnect the app ingests the ledger. Config changes made while the relay is down are
  pushed on reconnect.
- **NinjaTrader bridge in the client:** the server side of the AnkhReflect protocol
  (`backend/app/execution/adapters/ankhreflect.py` and the `/api/ankh/ws` endpoint) is extracted into beast
  without engine imports; the add-on protocol (`docs/ANKHREFLECT_SPEC.md`) becomes part of `contract/`.
- **Signing keys:** two keys. (1) Trade/config signing key on the server (Windows DPAPI-protected file), used for trade
  messages and payment/contact details. (2) Update signing key, never on the server (GitHub encrypted secret).
  Payment/contact details are additionally **pinned** by the client on first sight: if the Bitcoin address or Cashtag
  ever changes, the client shows "Payment details changed — confirm with support before paying" until the change
  arrives inside a signed app update. Key rotation: new public keys ship in a signed app update; the old key is refused
  after a stated date.
- **Feed account state (owner, 2026-12-15):** the client picks their Lucid plan AND stage (Eval or Funded) in the
  Accounts tab. A feed = strategy x plan x stage, sized as a fresh account at that stage (fast-pass sizes apply to Eval
  only, as in the owner's rules). Launch: 2 strategies x 9 plans x 2 stages = 36 paper runs. A client who passes
  switches to Funded in their Accounts tab. Feeds never follow an individual client's real balance.
