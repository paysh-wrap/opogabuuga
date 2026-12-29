# Thin Client Split + Forced Downgrade (Plan 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Customers run an engine-free client that uses the owner's hosted server for all decisions; the owner keeps a separate full master build; the Update button downgrades existing full installs to the client — without downgrading the owner's own master build.

**Architecture (web-login-first, per design):** The full backend runs on the owner's server over HTTPS. Customers get a thin desktop **client build** (`mode=client`) that starts **no local backend** — it opens the hosted URL in the browser; the engine binary never reaches them. The UI is same-origin (`frontend/src/lib/api.ts` uses relative paths), so pointing the client at the server "just works". NinjaTrader's AnkhReflect add-on already accepts `wss://<server>/api/ankh/ws` with a token, so execution stays on the customer's machine. The client build is published as `desktop-latest`; the owner's master build has auto-update disabled so it never pulls the client.

**Tech Stack:** Python 3.11+ (PyInstaller), FastAPI, SQLAlchemy, existing updater (`app/updater.py`), GitHub Actions (`desktop.yml`), existing license foundation (Plan 1).

**Spec:** `docs/superpowers/specs/2026-12-07-code-protection-licensing-design.md` (§8.1, §8.2, §8.3, §10b)

## Global Constraints

- Fail closed: no engine code, no engine source, and no decision logic may ship inside the client build. If unsure whether a module is "decision logic", it stays server-side (design AG2).
- Owner safety: the master build (engine) MUST NOT auto-update to `desktop-latest`. A downgrade of the owner's own install is a release-blocking defect (design §10b).
- No trading-logic change: `engine/ risk/ management/ phases/` behaviour stays byte-for-byte; this is packaging + access control (design NG4, AG1).
- Reuse Plan 1: `check_license`, `License.active_token_hash`, `Settings.mode`, `Settings.license_public_key`. The signing private key stays server-only.
- Lucid rule (VERIFY, pre-launch, not a build blocker): confirm cloud-server trading is allowed (design C2).
- Follow existing patterns: updater channel logic in `app/updater.py`; build in `desktop/*.spec` + `.github/workflows/desktop.yml`.

## Review Focus

- **Owner self-downgrade:** a master build that checks for updates must decline `desktop-latest` (the client) — verify in Task A4's test with a master `version.json`/flag.
- **Engine leakage:** the client artifact must contain no `app/engine`, `app/risk`, `app/management`, `app/phases`, `app/bias`, `app/backtest` files or importable modules — Task A2 guard test.
- **Unlicensed access:** the server must refuse a customer with no/invalid/revoked/expired license (reuses `check_license` fail-closed) — Task B3 tests.
- **Session sharing:** one license used from a second place invalidates or is refused per the binding rule — Task B2 tests.
- **Client offline:** when the client can't reach the server, it shows an offline state and does not trade (no local engine exists to fall back to) — Task A1 test asserts no local fallback path.

---

## Part A — Engine-free client build + forced downgrade (delivers the visible outcome)

### Task A1: Client launcher (`mode=client`, no backend)

**Files:** Create `desktop/paytience_client.py`; Test `backend/tests/test_client_launcher.py`
**Interfaces:** Produces `resolve_server_url(config: dict, env: Mapping[str,str]) -> str` (precedence: `PAYTIENCE_SERVER_URL` env > bundled `client.json`'s `server_url` > raise `SystemExit` with a clear message); `main()` opens that URL with `webbrowser` and never imports `app.*` engine modules.

- [ ] Step 1: failing test — `test_resolve_prefers_env`, `test_resolve_falls_back_to_config`, `test_resolve_errors_when_unset`, and `test_launcher_imports_no_engine` (parse `desktop/paytience_client.py` source; assert it imports nothing from `app.engine/risk/management/phases/bias/backtest` and does not start uvicorn).
- [ ] Step 2: run → FAIL.
- [ ] Step 3: implement the launcher (stdlib only: `webbrowser`, `json`, `os`, `pathlib`). No FastAPI, no backend start.
- [ ] Step 4: run → PASS.
- [ ] Step 5: commit.

### Task A2: Client PyInstaller spec (no engine bundled)

**Files:** Create `desktop/paytience_client.spec`; Test `backend/tests/test_client_spec_guard.py`
**Interfaces:** A spec whose `Analysis` entry is `paytience_client.py`, with `datas` limited to `desktop/version.json` + a `client.json` (no `backend/app`, no `frontend/dist`, no `config`, no `alembic`), and no `collect_submodules("app")`.

- [ ] Step 1: failing test — read `desktop/paytience_client.spec` as text; assert it does NOT reference `backend/app`, `collect_submodules("app")`, `frontend/dist`, or `engine`; assert its Analysis target is `paytience_client.py`.
- [ ] Step 2: run → FAIL.
- [ ] Step 3: write the spec (minimal: launcher + icon + version.json + client.json only).
- [ ] Step 4: run → PASS. (A real PyInstaller build runs in CI, Task A3.)
- [ ] Step 5: commit.

### Task A3: CI builds the client for `desktop-latest`; master is built off-CI

**Files:** Modify `.github/workflows/desktop.yml`; Modify `Makefile` (add `desktop-master` local build target using the existing `desktop/paytience.spec`); Create `desktop/client.json` (holds `server_url`, overrideable at build via env).
**Interfaces:** CI packages `desktop/paytience_client.spec` and publishes the zip to `desktop-latest`. The owner's master build is produced locally with `make desktop-master` (uses the full `paytience.spec`) and is never uploaded to `desktop-latest`.

- [ ] Step 1: edit `desktop.yml` Package step to use `desktop/paytience_client.spec`; keep the `desktop-latest` release step. Inject `server_url` into `client.json` from a workflow input/secret.
- [ ] Step 2: add `desktop-master` make target: `pyinstaller --noconfirm desktop/paytience.spec` (local, full engine).
- [ ] Step 3: a workflow-lint check (`actionlint` if available, else `python -c` YAML parse) passes.
- [ ] Step 4: commit. (End-to-end CI build verified by running the workflow after merge.)

### Task A4: Master build never auto-updates to the client

**Files:** Modify `backend/app/updater.py`; Test `backend/tests/test_updater_channel.py`
**Interfaces:** Add an update guard: the updater checks a build channel/flag (e.g. `Settings.mode == "full"` with a `master` marker in `version.json`, or env `PAYTIENCE_UPDATE_CHANNEL=none`) and returns "no update" for a master build even when `desktop-latest` is newer. The client build (`mode=client`) updates normally.

- [ ] Step 1: failing test — `test_master_build_declines_client_release` (master marker → `check_update()` returns None/"up to date" even with a newer remote), `test_client_build_accepts_update` (client marker → accepts).
- [ ] Step 2: run → FAIL.
- [ ] Step 3: implement the channel guard in the existing update-decision function (keep the existing commit/built-after logic for the client path).
- [ ] Step 4: run → PASS.
- [ ] Step 5: commit.

### Task A5: Force update at login (no login unless on the required version)

**Files:** Modify the login flow (`backend/app/api/routes.py` login route + `frontend/src/pages/Login.tsx`); Test `backend/tests/test_force_update.py`
**Interfaces:** The server exposes a `min_client_version` (owner-set; from the `desktop-latest` build stamp or a config value). On login/activate, if the caller's build is older than `min_client_version`, the server refuses with a distinct `426 UPGRADE_REQUIRED` + message, and the Login screen shows "Update required" with the Update action instead of letting them in. The owner's master build (channel master) is exempt.

- [ ] Step 1: failing tests — an out-of-date client build is refused at login with UPGRADE_REQUIRED; an up-to-date build logs in; a master build is exempt.
- [ ] Step 2–5: implement, test, commit.

**Note (dev password):** the developer password is the SAME as the AnkhReflect lock (Plan 1 already reuses `app/api/dev.py` `check_password`/`DEV_PASSWORD_HASH`). No separate dev password.

### Task A6: Client UI hides developer-only tabs (owner request 2026-12-07)

**Files:** Modify `frontend/src/components/Layout.tsx` (+ route guards in the router); Test `frontend/src/components/Layout.test.tsx`
**Interfaces:** In the **client** view, hide these nav tabs and block their routes: **Order Flow** (`/orderflow`), **Lab / self-learning** (`/lab`), **Journal & Logs** (`/journal`). In **developer mode** they are shown and work. "Developer mode" = the existing dev lock (`GET /api/dev/ankhreflect` → `unlocked`, same password as AnkhReflect; no separate flag). The engine keeps running server-side regardless — this is UI visibility only.

- [ ] Step 1: failing test — when `/api/dev/ankhreflect` returns `{unlocked:false}`, the rendered nav has no Order Flow / Lab / Journal & Logs links; when `{unlocked:true}`, all appear.
- [ ] Step 2: implement — Layout fetches the dev-unlock state and filters `NAV`; add route guards that redirect the three paths to `/dashboard` when locked.
- [ ] Step 3: run vitest + tsc → green. Commit.

**Note:** Hiding tabs is the visible layer only. A customer could still hit `/api/orderflow`, `/api/journal`, `/api/lab` directly — real restriction is **server-side authorization by tier**, which belongs in Part B (gate those routers for lesser-tier principals).

---

## Part B — Server license gate (secures Part A)

### Task B1: License activation endpoint

**Files:** Create `backend/app/api/license_activate.py`; register in `app/main.py`; Test `backend/tests/test_license_activate.py`
**Interfaces:** `POST /api/license/activate` body `{token}` → `check_license` → on OK, record `active_token_hash = sha256(new session token)` on the row and open an `AuthSession` for a per-license principal → returns `{tier, csrf}`; on not-OK returns 403 with the reason code. Reuses `app.auth.open_session` + `app.license_service.check_license`.

- [ ] Step 1: failing tests — activate OK returns tier+csrf and sets a session cookie; revoked/expired/unknown/bad token → 403 with reason; empty public key → 403 NO_PUBLIC_KEY.
- [ ] Step 2: run → FAIL.
- [ ] Step 3: implement (a per-license `User` row is created/looked up by subject, or a license-principal path; keep it minimal and reuse the session machinery).
- [ ] Step 4: run → PASS.
- [ ] Step 5: commit.

### Task B2: Single active session binding

**Files:** Modify `backend/app/api/license_activate.py`; Test extends `test_license_activate.py`
**Interfaces:** On activate, if `active_token_hash` is already set and its session is still valid, the newest activation **takes over** (old session invalidated) and an audit row records it; configurable later. (Takeover chosen over refuse so a customer isn't locked out by a stale session.)

- [ ] Step 1: failing test — activating twice invalidates the first session (first session's next authed call → 401).
- [ ] Step 2–5: implement, test, commit.

### Task B3: Require an active license for customer access

**Files:** Modify `backend/app/api/deps.py` (or a dependency) + apply to the app's authed routes/UI; Test `backend/tests/test_license_required.py`
**Interfaces:** A `current_principal` that accepts EITHER the owner's username/password session (master) OR an activated-license session (lesser). Unauthenticated/unlicensed → 401. The tier is attached to the principal for later per-tier limits. This does NOT change engine behaviour, only who may reach it.

- [ ] Step 1: failing tests — no session → 401; license session → allowed; revoked-after-activation (session still open) handling documented and tested (revocation takes effect on next session resolve).
- [ ] Step 2–5: implement, test, commit.

### Task B4: Full suite green + operator note update

- [ ] Run full backend suite + changed-file lint/format/mypy. Update `docs/LICENSING.md` with: how to deploy the server, build the client (`server_url`), build the master (`make desktop-master`), and the fact that publishing the client to `desktop-latest` downgrades all full installs except the master. Commit.

---

## Open items for the owner (pre-launch)
- O1. Lucid approval for cloud-server trading (design C2).
- O2. The server URL to bake into the client build (`client.json` / workflow input).
- O3. When to flip `desktop-latest` to the client build — this is the moment existing full installs downgrade on their next update. Owner-timed.
