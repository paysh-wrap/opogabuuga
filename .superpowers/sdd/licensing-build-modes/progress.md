# SDD ledger — plan: docs/superpowers/plans/2026-12-07-licensing-build-modes.md
Spec: docs/superpowers/specs/2026-12-07-code-protection-licensing-design.md
Execution: inline implementation by controller (holds recon context) + Opus 5.5 review agent (user: "opus 5.5 agent just for review").
Branch: ccr-b8332166-7u3hki (based on origin/ccr-da1df75f-kd32k3). NOT pushed (branch strategy pending user).
Ruling: skip git worktree — dedicated non-main branch in an isolated cloud container is sufficient isolation. Cost if wrong: minimal (no shared workspace).
Ruling: tier strings {master,lesser}; mode strings {full,client} per plan.

## Baseline
Baseline: 17 auth tests pass; 1829 tests total; venv at .venv (core deps only, no TradingAgents/VT).

## Rulings from recon
- Task 1: put GET /mode on the EXISTING `app/api/system.py` router (prefix /api/system), not a new licensing_api.py — avoids a duplicate /api/system router. Same endpoint path as planned.
- Task 5: REUSE existing developer-password lock in `app/api/dev.py` (check_password, DEV_PASSWORD_HASH argon2 hash baked in source, RateLimiter, audit) instead of a new DB-settable devauth.py. More spec-compliant (design said "reuses the AnkhReflect developer-password pattern"). Add a reusable `check_password`/`require_dev` guard; CLI `dev-set-password` becomes `dev-hash` (prints an argon2 hash to paste into the source constant when rebuilding). Cost if wrong: dev password isn't runtime-settable, but that's correct for a build-baked master gate.

## Tasks
Task 1: complete (commit d69b5ec, tests 4/4, ruff+mypy clean)
Task 2: complete (commit f9a8c2f, tests 6/6, ruff+mypy clean)
CAVEAT: installed ruff is newer than the repo was linted with (pyproject pins only ruff>=0.6); `ruff check app tests` shows ~145 pre-existing findings and `ruff format --check` wants 28 pre-existing files reformatted — version drift, NOT this work. There is no lint/test CI (only .github/workflows/desktop.yml). Gate used here: each CHANGED file passes `ruff check`, `ruff format --check`, and `mypy` individually. Do not reformat untouched files.
Task 3: complete (commit a98fa1b, model 2/2 + migrations 3/3 green, changed files lint/format/mypy clean)
