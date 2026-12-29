# Licensing + Build Modes (Foundation) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give Paytience a signed per-user license system and a FULL/CLIENT build-mode flag, plus a developer-password gate — the foundation the thin-client split and forced-downgrade build on.

**Architecture:** Pure Ed25519 sign/verify of a small license payload (private key lives only on the owner's server/CLI, never shipped). Issued licenses are recorded in a `licenses` table so they can be revoked and (later) bound to one active session. A process `mode` setting (`full`|`client`) tells the app which tier it is running as; a developer password (Argon2 hash, stored in `app_settings`) gates master/developer capabilities. This plan ships the primitives + CLI + a read-only mode endpoint; enforcement wiring (gating routes by mode, client activation/session binding) is Plan 2.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.0 (`Mapped`), pydantic-settings, `cryptography>=43` (Ed25519), `argon2-cffi`, Alembic, pytest.

**Spec:** `docs/superpowers/specs/2026-12-07-code-protection-licensing-design.md`

## Global Constraints

- Time comes from the injected `Clock` (`app.clock.Clock`); pure modules do no I/O and read no wall clock. (CLAUDE.md)
- Passwords are never persisted; store Argon2 hashes only. The developer password follows this rule. (CLAUDE.md §1.2)
- No secrets in the repo or in any shipped client. The license **private** key exists only as a server/CLI env var (`PAYTIENCE_LICENSE_PRIVATE_KEY`); only the **public** key (`PAYTIENCE_LICENSE_PUBLIC_KEY`) may ship. (design NG4/§8.2)
- Fail closed: any malformed/expired/revoked/unknown license, or a missing public key, yields "not valid" — never "valid by default". (design AG3)
- Follow existing patterns: crypto in `app/crypto.py` style, CLI dispatch in `app/cli.py:main`, models in `app/models/__init__.py` with `_Row`, migrations in `backend/alembic/versions/` using `op.batch_alter_table`, settings in `app/settings.py` with `PAYTIENCE_` env prefix. (design C3)
- License `tier` ∈ {`master`, `lesser`}; app `mode` ∈ {`full`, `client`}. A `master` license authorizes `full`; a `lesser` license authorizes `client`. Use these exact strings.
- No trading-logic files (`engine/`, `risk/`, `management/`, `phases/`) are touched by this plan. (design NG4, AG1)

## Review Focus

- **Tampered signature** — a token whose payload was edited after signing must be rejected (`BAD_SIGNATURE`), not parsed as valid. Covered in Task 2.
- **Wrong signing key** — a token validly signed by an attacker's key, verified against the owner's public key, must be rejected. Covered in Task 2.
- **Revoked-but-unexpired** — a token with a good signature and future expiry whose `key_id` is marked revoked must be rejected (`REVOKED`). Covered in Task 4.
- **Missing public key** — `check_license` with an empty public key must return `NO_PUBLIC_KEY` and `ok=False`, never raise or pass. Covered in Task 4.
- **Dev password unset** — when no developer-password hash is stored, `verify_dev_password` returns `False` (dev features stay locked), and does so with constant-ish time (argon2 dummy verify). Covered in Task 5.

---

### Task 1: Build-mode setting + read-only mode endpoint

**Files:**
- Modify: `backend/app/settings.py` (add `mode`, `license_public_key` fields)
- Modify: `backend/app/main.py` (set `app.state.mode`; include new router)
- Create: `backend/app/api/licensing_api.py` (mode readout router)
- Test: `backend/tests/test_mode_setting.py`

**Interfaces:**
- Consumes: `app.settings.Settings`, `app.main.create_app`.
- Produces: `Settings.mode: str` (default `"full"`), `Settings.license_public_key: str` (default `""`); HTTP `GET /api/system/mode` → `{"mode": "full"|"client", "licensed": bool}` where `licensed` is `bool(license_public_key)` (placeholder until Plan 2 activation). Router object name `router` in `licensing_api.py`.

- [ ] **Step 1: Write the failing test**

```python
# test_mode_setting.py
def test_mode_defaults_to_full():
    assert get_settings.__wrapped__().mode == "full"  # bypass lru_cache

def test_mode_endpoint_reports_mode(client_full):  # client_full: TestClient over create_app with mode="full"
    r = client_full.get("/api/system/mode")
    assert r.status_code == 200
    assert r.json()["mode"] == "full"

def test_mode_endpoint_reports_client(client_client):  # mode="client"
    assert client_client.get("/api/system/mode").json()["mode"] == "client"
```

- [ ] **Step 2: Run to verify it fails** — `cd backend && pytest tests/test_mode_setting.py -v` → FAIL (no `mode`, no route).
- [ ] **Step 3: Add `mode: str = "full"` and `license_public_key: str = ""` to `Settings`; set `app.state.mode = settings.mode` in `create_app`; create `licensing_api.py` with `router = APIRouter(prefix="/api/system")` exposing `GET /mode`; include it in `create_app`.** The endpoint reads `request.app.state.mode` and `request.app.state.settings.license_public_key`. No auth required (no secrets exposed).
- [ ] **Step 4: Run to verify it passes** — same command → PASS.
- [ ] **Step 5: Commit** — `git add backend/app/settings.py backend/app/main.py backend/app/api/licensing_api.py backend/tests/test_mode_setting.py && git commit -m "feat(license): FULL/CLIENT build-mode setting + /api/system/mode"`

---

### Task 2: Ed25519 license signing & verification (pure)

**Files:**
- Create: `backend/app/licensing.py`
- Test: `backend/tests/test_licensing_crypto.py`

**Interfaces:**
- Consumes: nothing (pure).
- Produces:
  - `class InvalidLicense(Exception)`
  - `@dataclass(frozen=True) class LicensePayload` with fields `key_id: str`, `subject: str`, `tier: str`, `issued_at: datetime`, `expires_at: datetime | None`.
  - `generate_keypair() -> tuple[str, str]` → `(private_b64, public_b64)` (base64 of raw Ed25519 key bytes).
  - `sign_license(private_b64: str, payload: LicensePayload) -> str` → token `"<payload_b64url>.<sig_b64url>"`.
  - `verify_license(public_b64: str, token: str) -> LicensePayload` — raises `InvalidLicense` on malformed token or bad signature. Does **not** check expiry/revocation (Task 4 does, with the clock + DB).
  - Canonical encoding: payload serialized as sorted-key JSON with datetimes as ISO-8601 UTC; signature over those exact bytes.

- [ ] **Step 1: Write the failing test**

```python
# test_licensing_crypto.py
def test_roundtrip_verifies():
    priv, pub = generate_keypair()
    p = LicensePayload("k1", "alice", "lesser", datetime(2026,1,1,tzinfo=UTC), datetime(2027,1,1,tzinfo=UTC))
    assert verify_license(pub, sign_license(priv, p)) == p

def test_tampered_payload_rejected():
    priv, pub = generate_keypair()
    tok = sign_license(priv, LicensePayload("k1","alice","lesser",datetime(2026,1,1,tzinfo=UTC),None))
    body, sig = tok.split(".")
    forged = base64url(b'{"key_id":"k1","subject":"alice","tier":"master",...}') + "." + sig
    with pytest.raises(InvalidLicense):
        verify_license(pub, forged)

def test_wrong_key_rejected():
    priv, _ = generate_keypair(); _, other_pub = generate_keypair()
    tok = sign_license(priv, LicensePayload("k1","a","lesser",datetime(2026,1,1,tzinfo=UTC),None))
    with pytest.raises(InvalidLicense):
        verify_license(other_pub, tok)

def test_garbage_token_rejected():
    _, pub = generate_keypair()
    for junk in ["", "no-dot", "a.b.c", "!!.!!"]:
        with pytest.raises(InvalidLicense):
            verify_license(pub, junk)
```

- [ ] **Step 2: Run to verify it fails** — `pytest tests/test_licensing_crypto.py -v` → FAIL (module missing).
- [ ] **Step 3: Implement `app/licensing.py`** using `cryptography.hazmat.primitives.asymmetric.ed25519`. `verify_license` catches `cryptography.exceptions.InvalidSignature`, `binascii.Error`, `json.JSONDecodeError`, `KeyError`, `ValueError` and re-raises as `InvalidLicense`.
- [ ] **Step 4: Run to verify it passes** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(license): Ed25519 license sign/verify (pure)"`

---

### Task 3: License DB model + migration

**Files:**
- Modify: `backend/app/models/__init__.py` (add `License` after `AuthSession`)
- Create: `backend/alembic/versions/<rev>_licenses.py`
- Test: `backend/tests/test_license_model.py`

**Interfaces:**
- Consumes: `_Row`, `Base`, `UTCDateTime` (from `app.db`).
- Produces: `class License(_Row, Base)` table `licenses` with columns:
  `key_id: str(32) unique`, `subject: str(64)`, `tier: str(8)`, `issued_at: UTCDateTime`, `expires_at: UTCDateTime | None`, `revoked: bool default False (server_default "0")`, `revoked_at: UTCDateTime | None`, `active_token_hash: str(64) | None` (reserved for Plan 2 single-session binding), `note: Text default ""`.

- [ ] **Step 1: Write the failing test**

```python
# test_license_model.py
def test_license_row_persists(session):  # session: fixture over Base.metadata.create_all
    session.add(License(key_id="k1", subject="alice", tier="lesser",
                        issued_at=datetime(2026,1,1,tzinfo=UTC), expires_at=None))
    session.commit()
    row = session.execute(select(License).where(License.key_id=="k1")).scalar_one()
    assert row.revoked is False and row.active_token_hash is None
```

- [ ] **Step 2: Run to verify it fails** — FAIL (no `License`).
- [ ] **Step 3: Add the `License` model; generate a migration** — set `down_revision` to the current head (find via `cd backend && alembic heads`); write `upgrade`/`downgrade` with `op.create_table("licenses", ...)` / `op.drop_table("licenses")` matching the model columns.
- [ ] **Step 4: Run to verify it passes** — `pytest tests/test_license_model.py -v` → PASS; also `alembic upgrade head` on a scratch sqlite db succeeds.
- [ ] **Step 5: Commit** — `git commit -m "feat(license): licenses table + migration"`

---

### Task 4: License check service (signature + DB status + expiry)

**Files:**
- Create: `backend/app/license_service.py`
- Test: `backend/tests/test_license_service.py`

**Interfaces:**
- Consumes: `app.licensing.verify_license`/`InvalidLicense`/`LicensePayload`, `app.models.License`, `app.clock.Clock`.
- Produces:
  - `@dataclass(frozen=True) class LicenseCheck` with `ok: bool`, `tier: str | None`, `key_id: str | None`, `reason: str`.
  - `check_license(s: Session, public_b64: str, token: str, clock: Clock) -> LicenseCheck`.
  - `reason` ∈ {`OK`,`NO_PUBLIC_KEY`,`MALFORMED`,`BAD_SIGNATURE`,`EXPIRED`,`REVOKED`,`UNKNOWN`}. (`MALFORMED`/`BAD_SIGNATURE` both arise from `InvalidLicense`; map both to `BAD_SIGNATURE` for the caller — a single "not authentic" reason — unless the token has no `.`, then `MALFORMED`.)
  - Order: empty `public_b64` → `NO_PUBLIC_KEY`; else `verify_license` (→ authenticity reasons); else look up `key_id` in DB (missing → `UNKNOWN`); `revoked` → `REVOKED`; `expires_at is not None and expires_at <= clock.now()` → `EXPIRED`; else `OK` with tier from the DB row (not the token, so a re-issued/re-tiered key is authoritative).

- [ ] **Step 1: Write the failing test**

```python
# test_license_service.py (uses a FixedClock and the session fixture)
def test_ok_for_valid_unrevoked_unexpired(session, issued):  # issued: helper mints+stores a lesser key
    pub, token, key_id = issued(tier="lesser", expires=datetime(2027,1,1,tzinfo=UTC))
    res = check_license(session, pub, token, FixedClock(datetime(2026,6,1,tzinfo=UTC)))
    assert res == LicenseCheck(True, "lesser", key_id, "OK")

def test_revoked_rejected(session, issued):
    pub, token, key_id = issued(tier="lesser")
    session.execute(update(License).where(License.key_id==key_id).values(revoked=True)); session.commit()
    assert check_license(session, pub, token, FixedClock(NOW)).reason == "REVOKED"

def test_expired_rejected(session, issued):
    pub, token, _ = issued(tier="lesser", expires=datetime(2026,1,1,tzinfo=UTC))
    assert check_license(session, pub, token, FixedClock(datetime(2026,2,1,tzinfo=UTC))).reason == "EXPIRED"

def test_unknown_key_rejected(session, issued_elsewhere):  # signed by correct key but never stored
    pub, token = issued_elsewhere()
    assert check_license(session, pub, token, FixedClock(NOW)).reason == "UNKNOWN"

def test_empty_public_key_fails_closed(session):
    assert check_license(session, "", "anything", FixedClock(NOW)) == LicenseCheck(False, None, None, "NO_PUBLIC_KEY")

def test_bad_signature_fails_closed(session, issued):
    _, token, _ = issued(tier="lesser"); _, wrong_pub = generate_keypair()
    assert check_license(session, wrong_pub, token, FixedClock(NOW)).ok is False
```

- [ ] **Step 2: Run to verify it fails** — FAIL (module missing).
- [ ] **Step 3: Implement `check_license` per the ordering above.**
- [ ] **Step 4: Run to verify it passes** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(license): check_license service (authenticity + revocation + expiry, fail-closed)"`

---

### Task 5: Developer-password store, verify, and guard

**Files:**
- Create: `backend/app/devauth.py`
- Modify: `backend/app/api/deps.py` (add `require_dev` dependency)
- Test: `backend/tests/test_devauth.py`

**Interfaces:**
- Consumes: `argon2.PasswordHasher` (same as `app.auth`), `app.models.AppSetting` + the existing settings helper (`app.automation.state.get_setting/set_setting`) used elsewhere for `app_settings`, `app.api.deps.get_db`.
- Produces:
  - `DEV_PASSWORD_KEY = "dev.password_hash"`
  - `set_dev_password(s: Session, pw: str, clock: Clock) -> None` — stores Argon2 hash under `DEV_PASSWORD_KEY`; enforces min length 12 (reuse `app.auth.hash_password`).
  - `verify_dev_password(s: Session, pw: str) -> bool` — reads the stored hash; if none, run a dummy `PasswordHasher().hash(...)` and return `False`; else argon2 `verify`, return bool. Never raises on a wrong password.
  - `require_dev(request: Request, db: Session = Depends(get_db))` FastAPI dependency — reads header `X-Dev-Password`, returns `None` if `verify_dev_password` true, else `raise HTTPException(403, "developer password required")`.

- [ ] **Step 1: Write the failing test**

```python
# test_devauth.py
def test_unset_returns_false(session):
    assert verify_dev_password(session, "whatever") is False

def test_set_then_verify(session):
    set_dev_password(session, "correct-horse-battery", FixedClock(NOW))
    assert verify_dev_password(session, "correct-horse-battery") is True
    assert verify_dev_password(session, "wrong-password-xxxx") is False

def test_short_password_rejected(session):
    with pytest.raises(ValueError):
        set_dev_password(session, "short", FixedClock(NOW))
```

- [ ] **Step 2: Run to verify it fails** — FAIL.
- [ ] **Step 3: Implement `devauth.py` and add `require_dev` to `deps.py`.**
- [ ] **Step 4: Run to verify it passes** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(license): developer-password store/verify + require_dev guard"`

---

### Task 6: CLI — keypair, issue, revoke, list, dev-set-password

**Files:**
- Modify: `backend/app/cli.py` (new subcommands in `main`; helper functions)
- Modify: `Makefile` (add `license-keypair`, `license-issue`, `dev-password` convenience targets)
- Test: `backend/tests/test_cli_license.py`

**Interfaces:**
- Consumes: `app.licensing.generate_keypair/sign_license/LicensePayload`, `app.license_service`, `app.models.License`, `app.devauth.set_dev_password`, the `_engine()` context + `make_sessionmaker` already in `cli.py`, `os.environ["PAYTIENCE_LICENSE_PRIVATE_KEY"]`.
- Produces new `main(argv)` branches returning `int`:
  - `license-keypair` → prints `PAYTIENCE_LICENSE_PRIVATE_KEY=...` and `PAYTIENCE_LICENSE_PUBLIC_KEY=...` (never writes them to disk).
  - `license-issue SUBJECT [--tier master|lesser] [--days N]` → requires the private key in env; mint `key_id = secrets.token_hex(8)`, `issued_at = SystemClock().now()`, `expires_at = issued_at + N days` (or `None` if `--days` omitted); insert `License` row; print the token on stdout (the only place it is ever shown).
  - `license-revoke KEY_ID` → set `revoked=True, revoked_at=now`; print ok / "no such key".
  - `license-list` → print `key_id  subject  tier  expires  revoked` rows.
  - `dev-set-password` → prompt (reuse `_password()`), call `set_dev_password`.
- Update the module docstring usage line.

- [ ] **Step 1: Write the failing test**

```python
# test_cli_license.py — drive app.cli.main with a temp sqlite DB via PAYTIENCE_DATABASE_URL
def test_keypair_prints_both(capsys):
    assert main(["license-keypair"]) == 0
    out = capsys.readouterr().out
    assert "PAYTIENCE_LICENSE_PRIVATE_KEY=" in out and "PAYTIENCE_LICENSE_PUBLIC_KEY=" in out

def test_issue_then_check_ok(monkeypatch, tmp_db):
    priv, pub = generate_keypair()
    monkeypatch.setenv("PAYTIENCE_LICENSE_PRIVATE_KEY", priv)
    assert main(["license-issue", "alice", "--tier", "lesser", "--days", "30"]) == 0
    token = capsys_last_line()  # the printed token
    with sessionmaker_over(tmp_db)() as s:
        assert check_license(s, pub, token, SystemClock()).reason == "OK"

def test_issue_then_revoke(monkeypatch, tmp_db):
    ...  # issue, capture key_id from license-list, revoke, assert check_license -> REVOKED
```

- [ ] **Step 2: Run to verify it fails** — FAIL.
- [ ] **Step 3: Implement the subcommands.** Argument parsing stays in the hand-rolled style already in `main` (no argparse churn); a small `_parse_flags` helper for `--tier`/`--days` is fine.
- [ ] **Step 4: Run to verify it passes** — PASS; manually: `make license-keypair` prints a pair.
- [ ] **Step 5: Commit** — `git commit -m "feat(license): CLI issue/revoke/list/keypair + dev-set-password"`

---

### Task 7: Full-suite green + docs note

**Files:**
- Modify: `HANDOFF.md` or `docs/` (one short note: how to make a keypair, issue a key, set the dev password; where the private key must live)
- Test: whole backend suite

- [ ] **Step 1:** Run `cd backend && pytest -q` → all pass (new + existing).
- [ ] **Step 2:** Run `ruff check backend && mypy backend/app` → clean (match repo config).
- [ ] **Step 3:** Add the short operator note (no secrets in it).
- [ ] **Step 4: Commit** — `git commit -m "docs(license): operator notes for keypair/issue/dev-password"`

---

## Notes carried to Plan 2 (thin client)

- Gating routes by `app.state.mode` (CLIENT serves no engine/decision endpoints locally; it calls the server).
- `POST /api/license/activate` + single-active-session binding via `License.active_token_hash`.
- The client build ships only `PAYTIENCE_LICENSE_PUBLIC_KEY`; the server holds `PAYTIENCE_LICENSE_PRIVATE_KEY`.
