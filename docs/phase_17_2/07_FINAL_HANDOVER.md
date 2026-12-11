# 07 — Final Handover

**Phase 17.2 status: COMPLETE WITH LIMITATIONS.**

Verification-only phase. No source file was modified, nothing was deployed, no Git command was run, and
the model is byte-identical.

## The direct answers

| Question | Answer |
|---|---|
| Did the PostgreSQL tests actually run? | **No.** 8 + 2 skipped: `TEST_POSTGRES_URL is not set (no PostgreSQL server available)`. PostgreSQL 16 is absent (no binaries, no service, no port, no container runtime). Installing it is not authorised in this phase. |
| Was the PostgreSQL backup/restore drill executed? | **No.** Only `bash -n` syntax. The only executed drill is the Phase 17.1 SQLite drill on disposable data. No PostgreSQL recovery claim is made. |
| Was E2E re-run? | **Yes.** `cd qa && npx playwright test` → **14 passed, 47.4 s, exit 0**, against the running API and UI. |
| Did the model hash stay `da384bc6…16bf6f4`? | **Yes**, before and after. |
| Did any existing feature change? | **No.** No source, test, migration or model file was modified. |

## What passed (exact)

| Check | Result | Exit |
|---|---|---|
| Full backend suite | 274 passed, 10 skipped, 1 failed, 125.70 s | 1 |
| Phase 12–16 suites | 69 passed, 36.89 s | 0 |
| Phase 17 hardening + 17.1 suites | 30 passed, 7.37 s | 0 |
| PostgreSQL integration file | 8 skipped | 0 |
| Phase 9 schema | 10 passed, 2 skipped | 0 |
| Frontend unit | 64 passed / 11 files | 0 |
| TypeScript typecheck | clean | 0 |
| Production build | clean, 962 ms | 0 |
| Playwright E2E | 14 passed, 47.4 s | 0 |
| Route smoke | 24/24 × 200 | 0 |
| Bandit 1.9.4 | 0 High / 0 Medium / 0 Low | 0 |
| pip-audit 2.10.1 (env and `-r`) | no known vulnerabilities | 0 / 0 |
| npm audit (frontend, qa) | 0 vulnerabilities | 0 / 0 |
| Alembic head | `0003_phase12_16_integration` | 0 |
| Canonical prediction | ₹3390.58 (₹1519.43–₹5261.73) | 0 |

## What failed

- `backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` — **accepted Phase 3
  limitation** (missing `reports/phase3/bias_by_cabin.csv`, `error_by_route.csv`; not regenerable, not
  fabricated, test not weakened).
- Root `pytest tests` — collection error, `ModuleNotFoundError: No module named 'pandera'` (pre-existing,
  separate environment).

## What remains unverified

PostgreSQL (all of it): migrations, constraints, `timestamptz`, `NUMERIC`, advisory lock, concurrent
DDL, repository behaviour, backup/restore. Also: Redis limiter, Docker/Compose execution, real reverse
proxy, TLS/Caddy headers, the production deploy workflow on a host, and per-process rate-limit semantics
under multiple workers.

## Files created / modified

- **Created:** `docs/phase_17_2/00`–`07` (8 reports) and `artifacts/phase_17_2/` (`logs/` with probe,
  pytest, scan, audit, smoke, model and prediction evidence; empty `backups/`).
- **Modified:** none — no source, test, migration, script or configuration file was changed.
- **Deleted:** none.
- **Backups:** not required this phase (no file edited). Phase 17 and 17.1 evidence, including
  `artifacts/phase_17_1/backups/`, is untouched.
- **Environment note:** `frontend/node_modules` and `qa/node_modules` had been pruned from the workspace
  between phases. Both were restored from their committed lockfiles with `npm ci` (exit 0) so the
  verification could run; no dependency version was changed.

## Current running state

- API: `http://127.0.0.1:8011` — `/ready` 200, `/health` 200, `/docs` 200.
- UI: `http://127.0.0.1:5175` — 200, `/api` proxy 200.

## Next recommended engineering action

**One action closes the biggest gap and everything else is already green:** obtain authorisation for a
disposable local PostgreSQL 16, then run

```bash
docker run --rm -d --name pg17_2 -e POSTGRES_PASSWORD=disposable_only \
  -e POSTGRES_USER=airfare -e POSTGRES_DB=airfare_test -p 127.0.0.1:55432:5432 postgres:16-alpine
TEST_POSTGRES_URL=postgresql+psycopg2://airfare:disposable_only@127.0.0.1:55432/airfare_test \
  PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests/test_postgres_integration.py \
  backend/tests/test_phase9_schema.py -v
```

then the backup/restore sequence in `03_POSTGRESQL_BACKUP_RESTORE_DRILL.md`. After that, in order:
hashed runtime dependency lock; Redis limiter; frontend image `USER`.

Deployment remains out of scope. Phase 18 was not started.
