# Phase 17.2 — Executive Summary

**Status: COMPLETE WITH LIMITATIONS.**

This phase was verification only. No source file was modified, no deployment or infrastructure action
was taken, no Git command was run, and the Phase 3 model is byte-identical.

## The one question this phase existed to answer

> Can the 10 PostgreSQL tests and the PostgreSQL backup/restore drill now be executed?

**No.** PostgreSQL 16 is still not available in this environment, and installing it is explicitly not
authorised by this phase ("Do not install or launch external infrastructure without authorization").

| Probe | Result |
|---|---|
| `psql`, `pg_ctl`, `initdb`, `postgres`, `pg_dump`, `pg_restore`, `pg_isready` | all MISSING |
| `docker`, `docker-compose` | MISSING (no container runtime for `postgres:16-alpine`) |
| `C:\Program Files\PostgreSQL` | does not exist |
| Windows services matching `postgres|pgsql` | none |
| Listening ports 5432 / 5433 / 55432 | none |
| Python embedded-server helpers (`pgserver`, `testing.postgresql`) | absent (`psycopg2` client is present but is not a server) |

Consequences, stated without softening:

- **The 10 PostgreSQL tests did not run.** 8 skip in `test_postgres_integration.py`, 2 in
  `test_phase9_schema.py`; all with `TEST_POSTGRES_URL is not set (no PostgreSQL server available)`.
- **The PostgreSQL backup/restore drill was not executed.** Only the scripts' shell syntax is verified.
  The only executed recovery drill remains the Phase 17.1 SQLite drill on disposable data.

## Everything else was re-verified and passed

| Check | Result | Exit |
|---|---|---|
| Full backend suite | 274 passed, 10 skipped, **1 failed** (accepted Phase 3 assertion) | 1 |
| Phase 12–16 suites | 69 passed | 0 |
| Phase 17 hardening + Phase 17.1 suites | 30 passed | 0 |
| PostgreSQL integration file alone | 8 skipped (no server) | 0 |
| Phase 9 schema suite | 10 passed, 2 skipped (PostgreSQL-only) | 0 |
| Frontend unit | 64 passed / 11 files | 0 |
| TypeScript typecheck | clean | 0 |
| Production build | clean, 962 ms | 0 |
| Playwright E2E (**rerun this phase**) | 14 passed, 47.4 s | 0 |
| Route smoke | 24/24 × 200 | 0 |
| Bandit 1.9.4 | 0 High / 0 Medium / 0 Low | 0 |
| pip-audit 2.10.1 (installed env) | no known vulnerabilities | 0 |
| pip-audit (`-r backend/requirements.txt`) | no known vulnerabilities | 0 |
| npm audit (frontend and qa) | **0 vulnerabilities** — now resolves | 0 / 0 |
| Model SHA-256 | unchanged | — |
| Alembic head | `0003_phase12_16_integration` | 0 |

Two Phase 17.1 limitations closed this phase: **npm audit now completes** for both trees (0
vulnerabilities), and **E2E was genuinely re-run** rather than cited.

## The accepted failure is unchanged and still visible

`backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` fails because
`reports/phase3/bias_by_cabin.csv` and `reports/phase3/error_by_route.csv` are missing and cannot be
regenerated. It was not edited, skipped or weakened, and no metadata was fabricated.

## What would change the status

A disposable PostgreSQL 16. The exact commands are ready in `01_POSTGRESQL_TEST_RESULTS.md` and
`03_POSTGRESQL_BACKUP_RESTORE_DRILL.md`; they need either a container runtime or authorisation to
install a local server, and a disposable database only — never the application database.

## Deliverables

`docs/phase_17_2/00`–`07` (this set) and `artifacts/phase_17_2/` (probe, test, scan, audit, smoke,
model and prediction evidence). All Phase 17 and 17.1 evidence is untouched.
