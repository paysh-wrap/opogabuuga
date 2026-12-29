# Paytience — Code Protection & Licensing (Design)

Date: 2026-12-07
Status: Awaiting approval
Owner decisions captured: hosted "lesser version" server (step-by-step explained & accepted);
master full-local version is for the owner **only**.

---

## 1. Intent & why

The owner wants Paytience's value protected against three threats, in priority order:

1. **Source / IP theft** — the strategy engine (confluence, risk, phases, management) is the
   real asset. It must not be extractable by customers.
2. **Tampering** — a customer must not be able to alter the client to bypass broker/firm
   safety rules (hedge lock, risk caps, kill switch, etc.).
3. **Cloning / mimicking** — reduce how easily the app's look and behaviour can be copied,
   while accepting that pure *imitation* is a legal matter, not a technical one.

The honest framing (agreed): **no code that runs on someone else's machine can be made
impossible to copy or reverse-engineer** — it can only be slowed. Real protection comes from
*not shipping* the valuable code. Therefore the product splits into two tiers.

## 2. The two tiers (what we're building)

### Master (full, local) — owner only
- The existing app, unchanged in capability: full Python engine runs locally.
- Gated by a **single master license** tied to the owner. No multi-user license server needed.
- Accepts that whoever holds it could, in principle, extract the logic — acceptable because
  it is owner-only.

### Lesser (thin client + hosted engine) — customers
- Customers receive a **client that contains no strategy logic** — screens, charts, buttons
  only. The engine, rules, risk math, and gates never ship.
- The engine runs on a **server the owner controls**. The client authenticates with a
  **per-user license key** and receives only *decisions and display data* over the existing
  API/WebSocket.
- Trade execution still goes through the customer's own broker / NinjaTrader, exactly as today.
  The server tells the client *what* to do; the client relays it to the broker.

## 3. Goals

- G1. Ship a customer client that contains **zero** decision-making logic (engine, risk,
  phases, management, gates, bias, scoring).
- G2. A **license server** that issues, validates, and revokes per-user keys; every customer
  connection is authenticated and bound to a valid, active license.
- G3. The master local build keeps working unchanged for the owner, behind a master license.
- G4. **Tamper resistance for the lesser tier:** because safety rules run server-side, a
  modified client cannot bypass them — the server refuses invalid instructions.
- G5. Obfuscate/minify whatever still ships (thin client JS/Electron; any C# that remains) as
  a secondary speed bump.
- G6. Proprietary license text + clear copyright so copying is also legally actionable.

## 4. Non-goals

- NG1. Making the shipped client impossible to reverse-engineer. We make it *empty of value*,
  not impossible to read.
- NG2. Preventing imitation of the UI's appearance. That is addressed legally (trademark /
  license), not technically.
- NG3. Multi-tenant SaaS billing, subscriptions, payment processing. Out of scope now; the
  license system is designed so billing can bolt on later.
- NG4. Changing any trading logic, strategy behaviour, or firm-rule compliance. This work is
  packaging and access control only; the engine's decisions stay byte-for-byte identical.

## 5. Anti-goals (would make this a failure even if it "works")

- AG1. Any weakening of the safety/compliance rules (CLAUDE.md non-negotiables) to make the
  split easier. The split must preserve every pillar and safety check exactly.
- AG2. Decision logic leaking into the client "for convenience" (e.g. computing a gate
  client-side to save a round-trip). If it decides anything, it lives server-side.
- AG3. A server outage silently causing unsafe behaviour. No engine response ⇒ the client
  shows a blocked/offline state and does **not** trade.
- AG4. Secrets (license-signing keys, API keys) shipped in the client or committed to the repo.

## 6. Constraints

- C1. **Compliance is sacred.** `engine/`, `risk/`, `management/`, `phases/` are pure and
  already server-side; the split must not touch their logic or their 100%-coverage tests.
- C2. **Lucid rule (VERIFY, blocking for launch):** `DEPLOY.md` already flags that trading
  from a cloud server may need Lucid's approval. Must be confirmed with Lucid before customers
  rely on the hosted tier. Does not block *building* it.
- C3. **Existing deploy path reused:** `deploy/` (Caddy + edge login, HTTPS, `setup.sh`) and
  `docker-compose.prod.yml` already exist from session 22. Build on them, don't reinvent.
- C4. **No new broker automation surface.** Execution stays through the customer's existing
  broker/NinjaTrader bridge; the server does not touch anyone's broker directly.
- C5. **Cost ceiling:** owner expects roughly ~$10–25/month server + ~$10–15/yr domain.
- C6. Budget/effort: the engine is already server-side, so the main new build is the license
  system + the client/server build split, not a rewrite.

## 7. Approaches considered

**Approach A — Hosted thin-client + license server (CHOSEN).**
Engine stays on the owner's server; customers get a logic-free client + license key.
- Trades off: owner must run and maintain a server; customers depend on its uptime.
- Why chosen: the only approach that actually protects the IP (G1, the owner's stated goal)
  and gives real tamper resistance (G4). The engine is already server-side, and a deploy path
  already exists, so the lift is moderate.

**Approach B — Local install everywhere + heavy obfuscation (REJECTED).**
Everyone runs the full app locally; protect with license keys + PyInstaller/JS/C#
obfuscation.
- Trades off: no server to run; cheap.
- Why rejected: works directly against the owner's why — the engine still ships, so the IP is
  extractable with standard tools (a frozen Python app's bytecode is recoverable). Obfuscation
  is a speed bump, not protection. Fails G1 and G4.

**Approach C — Compile the engine to a native/obfuscated binary and ship that (REJECTED).**
Ship the engine as a compiled extension (e.g. Cython/Nuitka) inside the local app.
- Trades off: raises reverse-engineering effort meaningfully; no server needed.
- Why rejected: still shipping the asset to the customer's machine, so it is still
  extractable with enough effort, and it still can't prevent client tampering of safety rules.
  Weaker than A on every threat while adding a brittle build step. (Its obfuscation technique
  is folded into A as a secondary measure for the thin client where useful.)

## 8. Architecture (the decided "how")

```
  MASTER (owner only)                 LESSER (customers)
  ┌───────────────────────┐          ┌──────────────────┐        ┌───────────────────────────┐
  │ Local full app         │          │ Thin client       │  TLS  │ Owner's server            │
  │ (engine + UI, as today)│          │ (UI only,         │──────▶│ (full engine + license    │
  │ master license check   │          │  license key)     │◀──────│  server; Caddy + edge)    │
  └───────────────────────┘          └──────────────────┘        └───────────────────────────┘
        │                                    │                              │
        ▼                                    ▼                              ▼
   owner's broker                     customer's broker              NO broker access
```

### 8.1 Build modes (one codebase, a mode flag)
Introduce a build/runtime **mode**: `FULL` (default, today's behaviour) and `CLIENT`
(engine stripped, talks to a remote server). Mechanism to be fixed in the plan; the intent:
- `FULL`: engine modules present and used locally (master, and the server itself runs full).
- `CLIENT`: engine modules **not packaged** into the client artifact; the client's data layer
  calls the remote server instead of an in-process engine.

The server deployment is just `FULL` running headless and reachable over TLS.

### 8.2 License system (new — the main build)
On the server:
- **Key issuance:** generate signed, per-user license keys (owner CLI/admin endpoint).
- **Validation:** every client connection presents its key; server verifies signature,
  expiry, active status, and a single-active-session binding (detect sharing).
- **Revocation:** owner can disable a key immediately.
- Keys are signed with a private key that lives **only on the server** (never shipped, never
  committed). Reuses the existing `User` / `AuthSession` tables where sensible; adds a
  `License` concept.

### 8.3 Thin-client contract
- The client sends: authenticated session + market/account state the server needs.
- The server returns: decisions (enter/skip/size/manage), display data, skip-reason codes —
  the same things the UI already renders — but computed server-side.
- The client never computes a gate, score, size, or rule outcome. Audit `frontend/src/lib/*`
  (e.g. `orderflow.ts`, `insights.ts`) and move any real decision math server-side (G1/AG2).

### 8.4 Tamper resistance
- Because every decision and every safety rule runs on the server, a patched client cannot
  loosen risk, disable the hedge lock, or skip the kill switch — the server simply won't emit
  an unsafe instruction (G4).
- Add client integrity signalling (version/build attestation on connect) so obviously forged
  clients are rejected; treat as a speed bump, not a guarantee (NG1).

### 8.5 Secondary obfuscation (speed bump)
- Minify + obfuscate the thin client's JS / Electron bundle.
- If any C# NinjaTrader add-on still ships to customers, obfuscate it (e.g. a .NET
  obfuscator). Document it as speed-bump-only.

### 8.6 Legal layer
- Add a proprietary LICENSE + copyright headers; keep the repo private.
- Note (not implement) trademark on the name and the UI mark as the real anti-mimic lever.

## 9. What's left to the builder (plan will resolve)

- Exact mechanism for stripping the engine from the `CLIENT` artifact (packaging-level
  exclusion vs. an import boundary + a remote data provider) — pick the one that keeps the
  shared code paths and tests intact (CLAUDE.md: live/paper/replay/backtest/shadow call the
  same code).
- License key format and signing scheme (e.g. Ed25519-signed token) and DB schema for
  `License`.
- Where the client/server boundary sits precisely in the API (the existing routes vs. a
  dedicated client gateway).
- Which `frontend/src/lib` helpers are display-only vs. decision logic needing to move.
- Deployment hardening checklist on top of existing `deploy/setup.sh`.
- Branch/push strategy for this work (current session is based on `ccr-da1df75f-kd32k3`;
  confirm with owner before pushing).

## 10. Decisions settled as the builder's call

- **Shared server (settled):** all customers connect to one server the owner runs. A
  per-customer server was rejected — it would ship the engine to the customer again and defeat
  G1.
- **Web-login client first (settled):** customers start with a hosted web login (nothing to
  install, nothing to decompile — strongest and simplest). A desktop thin client is a later
  optional add-on, not part of the first build.

## 10b. Forced downgrade of already-distributed full builds (owner request)

The owner has already sent the full local build to some people and wants future updates to
**remove the full engine from those installs**, gated so the owner's own copy stays full.
A **developer password** controls master/developer capabilities (reusing the existing pattern
— AnkhReflect is already hidden behind a developer password, only its hash stored).

**Mechanism (chosen: separate builds, Approach A):**
- Going forward, the distributed artifact is the **CLIENT build with no engine inside**. The
  **master build (engine present) is a separate artifact the owner never distributes.**
- The existing auto-updater (`backend/app/updater.py`, `desktop/`) pushes the CLIENT build to
  all existing installs. On update the full engine is **physically absent**, not merely locked
  — so there is nothing to unlock or extract.
- The developer password unlocks developer/admin tools and identifies the owner's environment;
  it is **not** what re-enables the engine (the engine simply isn't in the client artifact).

**Hard limits (must be stated to the owner, cannot be engineered away):**
- L1. **Only applies if the client actually installs the update.** An install that never
  updates, or runs offline, keeps its old full copy. The real lever to force laggards is
  **server-side dependency**: make the old full client require something only the owner's
  server supplies (data-feed auth, signal validation, rotating keys) so an un-updated old
  client stops being useful and must update. Design the client build to depend on the server
  for live data/signals so this lever exists.
- L2. **Cannot un-leak what already shipped.** Anyone who already copied or decompiled a full
  build keeps it. This stops *future use on updated clients*, not past extraction.

**Rejected — Approach B (one build, password-locked engine):** ship the engine in every build
but keep it locked behind the dev password. Rejected: the engine is still shipped and
extractable, and a local password check is bypassable. Weaker on G1 for no benefit.

## 11. Open item for the owner (pre-launch, not a build blocker)

- O1. **Lucid approval** for cloud-server trading (C2) — must be confirmed before customers
  trade on the hosted tier. Does not block building or testing it.
