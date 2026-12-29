# Part B — Multi-Tenant Hosted Server + License-Token Client Access Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. This plan is large — execute it phase by phase, running the full suite and STOPPING for approval at each phase boundary (CLAUDE.md §22 / "one phase per branch").

**Goal:** Turn the single-admin app into a hosted multi-tenant server where each customer runs an engine-free **client** build that signs in with a **license token** (not the developer password), gets their own password and up to 10 accounts, fully isolated from every other customer, with one device per license; the owner keeps the full/engine build gated by the developer password.

**Architecture (settled 2026-12-07/08, binding):**
- One **owner-run cloud server** runs the engine (engine never ships — Plan 2 Approach A). Customers run the thin **client** (`settings.mode == "client"`) + NinjaTrader 8 / AnkhReflect for execution only.
- **Signals stay centralized on the owner's side:** the owner runs the TradingView feed (charts + tick/footprint Pine indicators + alerts → the server). A market signal is the same for everyone; the engine applies each tenant's own rules, sizing and accounts. Customers need no TradingView account. (User decision 2026-12-08: keep TradingView webhooks — the edge is real-time tick data + footprints only TradingView provides.)
- **Tenant = one license token.** Every tenant-owned row carries `tenant_id`; every query is tenant-scoped. 10 accounts per tenant; household caps (5 funded + 5 live, config/household.yaml) are per tenant.
- **Client gate = license token; owner/full gate = developer password.** The `require_dev_login` gate (already built) stays for `mode == "full"`. In `mode == "client"` the gate is license activation. One device per license (device fingerprint bound on first activation).
- **Per-tenant AnkhReflect:** the single `app.state.ankh_link` becomes a per-tenant registry, routed by a tenant-scoped pairing secret; `broker_connected` is per tenant.
- Trading logic stays **byte-for-byte**: `engine/ risk/ management/ phases/` are pure and unchanged. This plan is tenancy, routing and access control only (design NG4/AG1).

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.0 (Mapped), Alembic, pydantic-settings, argon2-cffi, `cryptography>=43` (Ed25519, Plan 1), existing updater/auth/connections, React/TS client.

**Spec:** `docs/superpowers/specs/2026-12-07-code-protection-licensing-design.md` (§8, §10b) and this plan's Architecture (the decisions above supersede/extend Plan 2 `2026-12-07-thin-client-split.md` Part B stubs B1–B4). Reuses Plan 1 (`app/licensing.py`, `app/license_service.py`, `License` model, `Settings.mode`, `Settings.license_public_key`).

## Global Constraints
- Fail closed everywhere: no/invalid/revoked/expired license → no session, no data, no trading. Missing `tenant_id` scope on any tenant-owned query is a defect.
- **Never persist the license private key or broker passwords.** The Ed25519 signing key stays on the owner's server env (`PAYTIENCE_LICENSE_PRIVATE_KEY`); the client verifies with the public key only. Broker credentials live only on the customer's PC (NinjaTrader).
- Trading-logic modules (`engine/ risk/ management/ phases/`) are PURE and unchanged — `make test` still enforces 100% coverage there. Never lower the bar.
- Tenant isolation is absolute: a request authenticated for tenant A can never read or write tenant B's rows, state, AnkhReflect link, or notifications. Cross-tenant leakage is release-blocking.
- Evaluation Mode stays EVAL-only; all Lucid safety rules, hedge lock, kill switch, news/flat rules apply per tenant exactly as today.
- The developer-password gate (`require_dev_login`, full mode) and the forced-update-at-login wall (A5) remain and must not regress.
- Rule numbers stay in config + DB only (per-tenant settings versions); no hardcoded rule values.

## Review Focus
- **Cross-tenant leakage:** any endpoint, controller, notification, or AnkhReflect frame that could surface tenant B's data to tenant A — tenant-scope tests on every listing/mutation (Phase 4/5).
- **Unlicensed/expired/revoked access:** a client with no/invalid/revoked/expired token is refused at activation AND on the next session resolve after revocation (Phase 2/7).
- **Second device:** a license already bound to device X is refused on device Y (DEVICE_MISMATCH) until released; one active session (Phase 2).
- **AnkhReflect mis-routing:** an add-on presenting tenant A's pairing secret must never attach to tenant B; a second add-on for the same tenant follows the existing single-link rule per tenant (Phase 5).
- **Account cap bypass:** the 11th account on a tenant, or exceeding per-tenant household caps, is refused (Phase 4).
- **Mode confusion:** in `client` mode the dev-password gate must not also fire; in `full` mode token activation must not be required (Phase 3).

---

## Phase 1 — Tenancy foundation

### Task 1.1: Tenant model + `tenant_id` on tenant-owned tables
**Files:** Modify `backend/app/models/__init__.py`; Create `backend/alembic/versions/<rev>_tenants.py`; Test `backend/tests/unit/test_tenant_model.py`
**Interfaces:**
- Produces `class Tenant(_Row, Base)` table `"tenants"`: `id` (int pk), `slug` (unique, ≤64), `name` (≤128), `created_at`, `disabled` (bool default False). 
- Adds nullable-then-backfilled `tenant_id: Mapped[int]` (FK `tenants.id`, indexed) to every tenant-owned table: `User`, `Account`, `Trade`, `Signal`/signal rows, `Proposal`, `BacktestRun`, `BiasDecision`, settings-version rows, audit rows, connection-credential rows, payout rows. (Enumerate against the live models; the owner's own data becomes tenant `slug="owner"`.)
- `_Row` tenant-owned base or mixin `TenantRow` exposing `tenant_id`.

- [ ] Step 1: failing test — `test_tenant_table_and_fk` (create a Tenant, create an Account with its `tenant_id`, assert the relationship and NOT NULL after backfill); `test_every_tenant_table_has_tenant_id` (introspect metadata: each listed table has a `tenant_id` column).
- [ ] Step 2: run → FAIL.
- [ ] Step 3: add `Tenant`, add `tenant_id` columns + the `TenantRow` mixin; write the Alembic migration (create `tenants`, insert the `owner` tenant, add columns nullable, backfill existing rows to `owner`, set NOT NULL where safe).
- [ ] Step 4: run → PASS; `alembic upgrade head` on a scratch DB succeeds.
- [ ] Step 5: commit.

### Task 1.2: Tenant scope resolver + query guard
**Files:** Create `backend/app/tenancy.py`; Modify `backend/app/api/deps.py`; Test `backend/tests/unit/test_tenancy.py`
**Interfaces:**
- Produces `@dataclass(frozen=True) TenantCtx(tenant_id: int, slug: str)` and `current_tenant(request, principal) -> TenantCtx` (derived from the authenticated principal's user row; raises 401 if none).
- `scoped(stmt, ctx)` helper that appends `.where(Model.tenant_id == ctx.tenant_id)` for a given model, and a `tenant_session` pattern used by routers.
- `deps.current_user` gains the tenant on the `Principal` (so routes read `p.tenant`).

- [ ] Step 1: failing test — `test_scoped_filters_by_tenant` (two tenants, two accounts; `scoped(select(Account), ctxA)` returns only A's); `test_current_tenant_from_principal`.
- [ ] Step 2: run → FAIL.
- [ ] Step 3: implement `tenancy.py` + wire `tenant` onto `Principal`.
- [ ] Step 4: run → PASS.
- [ ] Step 5: commit.

### Task 1.3: Scope the data endpoints
**Files:** Modify `backend/app/api/{routes,risk,signals,logs,dashboard,automation,live}.py` and `backend/app/signals/service.py` to filter by `current_tenant`; Test `backend/tests/integration/test_tenant_isolation.py`
**Interfaces:** Every read/write of a tenant-owned row goes through `scoped(...)`/`ctx.tenant_id`. No signature changes to the pure engine.

- [ ] Step 1: failing test — `test_two_tenants_cannot_see_each_others_accounts` (tenant A creates accounts/signals/trades; tenant B's `/api/dashboard`, `/api/accounts`, `/api/signals`, `/api/logs`, `/api/lab` show none of A's); `test_tenant_b_cannot_mutate_a_account` (B PUT/arm on A's account id → 404).
- [ ] Step 2: run → FAIL.
- [ ] Step 3: thread `current_tenant` through each router/query.
- [ ] Step 4: run → PASS; full suite green (owner tenant behaves exactly as the old single-tenant app).
- [ ] Step 5: commit. **STOP for approval (end of Phase 1).**

---

## Phase 2 — License → tenant, activation, device binding

### Task 2.1: License row links to a tenant + device binding fields
**Files:** Modify `backend/app/models/__init__.py` (`License`); Modify `backend/app/license_service.py`; Create `backend/alembic/versions/<rev>_license_tenant_device.py`; Test `backend/tests/test_license_tenant.py`
**Interfaces:** `License` gains `tenant_id` (FK), `active_device_hash` (nullable, already reserved in Plan 1), `active_token_hash` (already present). `check_license` return `LicenseCheck` unchanged; add `tenant_id` to it.

- [ ] Step 1: failing test — `test_license_carries_tenant`, `test_device_hash_roundtrip`.
- [ ] Step 2–4: migrate, implement, test → PASS.
- [ ] Step 5: commit.

### Task 2.2: Activation endpoint (B1) + one-device binding (B2)
**Files:** Create `backend/app/api/license_activate.py`; register in `backend/app/main.py`; Test `backend/tests/integration/test_license_activate.py`
**Interfaces:** `POST /api/license/activate` body `{token, device_id}` →
1. `check_license(settings, public_key, token, clock)`; not-OK → 403 with the reason code (NO_PUBLIC_KEY / MALFORMED / BAD_SIGNATURE / UNKNOWN / REVOKED / EXPIRED).
2. Resolve the license's tenant. If `active_device_hash` unset → bind `sha256(device_id)`; if set and differs → 403 `DEVICE_MISMATCH`; if same → OK.
3. Single active session: set `active_token_hash = sha256(new session token)`, invalidating any prior session (takeover).
4. If the tenant has no user yet → return `{tier, tenant, needs_setup: true}` so the client collects a first password (Task 2.3); else open a session for the tenant principal and return `{tier, csrf}`.

- [ ] Step 1: failing tests — OK path returns tier+tenant and sets session; revoked/expired/unknown/bad/empty-key → 403 with reason; second device → 403 DEVICE_MISMATCH; re-activate same device → OK and old session invalidated (its next authed call → 401).
- [ ] Step 2–4: implement reusing `app.auth.open_session` + `check_license` → PASS.
- [ ] Step 5: commit.

### Task 2.3: First-run password setup per tenant
**Files:** Modify `backend/app/api/license_activate.py` (add `POST /api/license/setup`); Test extends `test_license_activate.py`
**Interfaces:** `POST /api/license/setup` body `{token, device_id, username, password}` — only valid when the tenant has no user; creates the tenant's admin user (argon2) and opens a session. Idempotency: once a user exists, returns 409.

- [ ] Step 1: failing test — setup creates the user and logs in; second setup → 409; setup with a bad token → 403.
- [ ] Step 2–5: implement, test, commit. **STOP for approval (end of Phase 2).**

---

## Phase 3 — Client-mode login = token gate (instead of developer password)

### Task 3.1: Mode-aware login gate
**Files:** Modify `backend/app/api/routes.py` (login); Modify `backend/app/api/deps.py`; Test `backend/tests/integration/test_mode_login.py`
**Interfaces:** Login behaviour keys off `settings.mode`:
- `mode == "full"` (owner): unchanged — username + password + developer password (`require_dev_login`).
- `mode == "client"`: the developer-password gate does **not** apply; entry requires an **activated, device-bound, non-revoked license** for the tenant (the session established via Task 2.2/2.3). Ordinary `/api/auth/login` for a client tenant verifies username + password within the tenant and that the tenant's license still resolves OK (revocation/expiry takes effect here).

- [ ] Step 1: failing tests — in client mode, login with no active license → 403 LICENSE_REQUIRED; with a revoked license → 403; with a valid license + correct tenant credentials → 200; dev password is neither required nor accepted in client mode. In full mode, behaviour is exactly today's (dev password required).
- [ ] Step 2–4: implement (branch on `settings.mode`; reuse `check_license`) → PASS.
- [ ] Step 5: commit.

### Task 3.2: Client login/activation UI
**Files:** Modify `frontend/src/pages/Login.tsx`; Create `frontend/src/pages/Activate.tsx`; Test `frontend/src/pages/Activate.test.tsx`
**Interfaces:** Client build (`GET /api/system/mode` → `client`) shows: license-token entry → on `needs_setup`, a username+password setup form → thereafter the normal username+password login (no developer-password field). Full build keeps the current Login (with developer password). The A5 forced-update wall stays ahead of both.

- [ ] Step 1: failing test — client mode renders the token field (no developer-password field); a `needs_setup` response shows the password-setup form; full mode renders the developer-password field.
- [ ] Step 2–3: implement, vitest + tsc + eslint green. Commit. **STOP for approval (end of Phase 3).**

---

## Phase 4 — Per-tenant runtime (engine, rules, state) + account cap

### Task 4.1: Per-tenant runtime registry
**Files:** Create `backend/app/runtime.py`; Modify `backend/app/main.py` (replace the single `app.state.controller`/`app.state.rules` with a registry); Test `backend/tests/integration/test_tenant_runtime.py`
**Interfaces:** Produces `class TenantRuntime` bundling that tenant's `controller`, rules holder (`RulesHolder`), automation state, market state, and AnkhReflect link; and `runtime_for(app, tenant_id) -> TenantRuntime` (created lazily on first use, from that tenant's stored settings). The pure engine/risk/management/phases code is **reused unchanged** per tenant (injected Clock, no I/O). The owner tenant keeps today's behaviour.

- [ ] Step 1: failing test — `runtime_for` returns distinct controllers/holders per tenant; a settings change in tenant A doesn't affect tenant B's holder; the pure modules are called identically.
- [ ] Step 2–4: implement the registry; route `request.app.state` consumers through `runtime_for(current_tenant)` → PASS.
- [ ] Step 5: commit.

### Task 4.2: 10-account + per-tenant household caps
**Files:** Modify `backend/app/api/routes.py`/accounts endpoint; Modify the household-cap check to scope per tenant (`config/household.yaml`); Test `backend/tests/integration/test_account_caps.py`
**Interfaces:** Adding an 11th account to a tenant → 409 `ACCOUNT_LIMIT`. Household caps (5 funded + 5 live) counted within the tenant only.

- [ ] Step 1: failing tests — 11th account refused; tenant A at its cap does not affect tenant B; funded/live caps counted per tenant.
- [ ] Step 2–5: implement, test, commit. **STOP for approval (end of Phase 4).**

---

## Phase 5 — Per-tenant AnkhReflect relay

### Task 5.1: Per-tenant pairing secret
**Files:** Modify `backend/app/api/dev.py`/connections where the AnkhReflect secret is saved so it is stored per tenant; Test `backend/tests/integration/test_ankh_secret_per_tenant.py`
**Interfaces:** Each tenant has its own pairing secret (≥32 chars), saved/rotated within the tenant; `broker_connected` reflects that tenant's link only.

- [ ] Step 1: failing test — tenant A's secret is independent of B's; reading/rotating is tenant-scoped.
- [ ] Step 2–5: implement, test, commit.

### Task 5.2: Relay registry keyed by tenant
**Files:** Modify `backend/app/main.py` (`ankh_session`, `ankh_ws`, replace `app.state.ankh_link` with a per-tenant map); Modify `backend/app/execution/adapters/ankhreflect.py` if the link object is shared; Test `backend/tests/integration/test_ankh_multitenant.py`
**Interfaces:** On `hello`, the add-on's token is matched against **each tenant's** secret; the socket attaches to the matching tenant's link (close 4401 if none). The existing single-link rule (close 4409 on a second add-on) applies **per tenant**. Orders/commands for tenant A only ever go down A's socket. No add-on can cause cross-tenant frames.

- [ ] Step 1: failing tests — add-on with A's secret attaches to A and never sees B's commands; a second add-on for A → 4409 while B stays connected; unknown secret → 4401; disconnect fails closed for that tenant only (non-negotiable 8, per tenant).
- [ ] Step 2–4: implement the registry + routing → PASS; the 30 existing AnkhReflect tests still pass for the owner tenant.
- [ ] Step 5: commit. **STOP for approval (end of Phase 5).**

---

## Phase 6 — Centralized TradingView signals → fan-out to tenants

### Task 6.1: One webhook feed, per-tenant evaluation
**Files:** Modify `backend/app/webhook/` + `backend/app/signals/service.py`; Test `backend/tests/integration/test_webhook_fanout.py`
**Interfaces:** A single authenticated TradingView webhook (owner-held secret) produces one market signal that is evaluated against **every active tenant's** rules/accounts/sizing independently (each tenant gets its own Signal rows, gates, sizing, and — if armed — its own AnkhReflect execution). A tenant with the strategy off, or no eligible account, simply produces a skip for that tenant. The webhook carries no tenant identity; tenancy is applied on the server. (Decision 2026-12-08: TradingView stays the signal source for its tick/footprint edge.)

- [ ] Step 1: failing tests — one webhook creates a signal for each active tenant with independent gate/sizing results; a disabled/unlicensed tenant gets nothing; tenant A's skip reason doesn't change B's; owner tenant unchanged.
- [ ] Step 2–4: implement the fan-out over `runtime_for` per active tenant → PASS.
- [ ] Step 5: commit. **STOP for approval (end of Phase 6).**

---

## Phase 7 — Require-license gate everywhere (B3) + revocation

### Task 7.1: License-required principal + live revocation
**Files:** Modify `backend/app/api/deps.py` (`current_user`/session resolve); Test `backend/tests/integration/test_license_required.py`
**Interfaces:** In `client` mode, resolving any authed request re-checks the tenant's license (OK/revoked/expired) — revocation takes effect on the next request (403 then session invalidated). The principal carries `tier`. Owner (full mode) is exempt. This never changes engine behaviour, only who may reach it.

- [ ] Step 1: failing tests — no session → 401; valid license session → allowed; license revoked after login → next authed call 403 and session cleared; expired likewise.
- [ ] Step 2–5: implement, test, commit. **STOP for approval (end of Phase 7).**

---

## Phase 8 — CLI, operator docs, full suite (B4)

### Task 8.1: License/tenant CLI
**Files:** Modify `backend/app/cli.py`; Test `backend/tests/test_cli_license.py` (extend)
**Interfaces:** `license-issue SUBJECT [--tier lesser] [--days N]` creates a tenant (slug from subject) + signs a token (prints once); `license-list` shows tenant + device-bound + revoked; `license-revoke KEY_ID` disables the tenant's access; `license-release-device KEY_ID` clears `active_device_hash` (lets a customer move machines). Private key only from server env.

- [ ] Step 1: failing tests — issue creates tenant + token; list shows binding; revoke blocks activation/login; release-device lets a new device bind.
- [ ] Step 2–5: implement, test, commit.

### Task 8.2: Full suite + operator docs
**Files:** Modify `docs/LICENSING.md`, `docs/DEPLOY.md`, `docs/DECISIONS.md`, `HANDOFF.md`
- [ ] Run the full backend suite (incl. 100% coverage on risk/management/phases) + frontend vitest/tsc/eslint + changed-file lint/format/mypy, all green.
- [ ] Document: how to deploy the server, issue/revoke/transfer a customer license, the per-tenant model, the one-device rule, that the owner runs the single TradingView feed, and that customers need only a token + NinjaTrader/AnkhReflect. Record the settled decisions (hosted multi-tenant; client gate = token, owner gate = dev password; per-tenant AnkhReflect; centralized TradingView) in DECISIONS.md/HANDOFF.md.
- [ ] Commit. **STOP for approval (end of Phase 8 / plan complete).**

---

## Open items for the owner (pre-launch)
- O1. Lucid approval for cloud-server trading (design C2).
- O2. The server URL + the owner's TradingView webhook secret.
- O3. When to flip `desktop-latest` to the client build (the moment existing full installs downgrade; owner-timed).
- O4. Device fingerprint source on the client (machine GUID vs. a generated+stored id) — confirm during Task 3.2.
- O5. Confirm the live **bar source** for engine-computed strategies (NinjaTrader heartbeat vs. a server market-data feed) — affects whether a token-only customer needs anything besides NinjaTrader.
