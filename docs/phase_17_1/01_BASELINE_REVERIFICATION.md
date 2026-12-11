# 01 — Baseline Re-verification

## Scope

Independently re-establish the state Phase 17 handed over, before any change. No Phase 17 report or
artefact was trusted as a source of truth; each item below was re-measured or re-run in this session.

## Baseline

| Item | Measured value | Status |
|---|---|---|
| Workspace root | `/c/Users/harsh/.freebuff/worktrees/25f26004/1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33` | Verified |
| Project identity | SIH26056 airfare estimation (`README.md`, `backend/`, `frontend/`, `models/phase3/`) | Verified |
| Python | 3.14.7 (`./.venv/Scripts/python.exe`) | Verified |
| Node / npm | 26.13.1 / 11.20.0 | Verified |
| Docker / Compose | MISSING | Not available |
| PostgreSQL (`psql`, `pg_ctl`, `initdb`, service) | MISSING, no `postgres` service registered | Not available |
| Redis (`redis-server`, `redis-cli`) | MISSING | Not available |
| Caddy | MISSING | Not available |
| Bandit / pip-audit | MISSING in project venv; present in the throwaway `artifacts/phase_17/venv_audit` | Verified |
| Alembic head | `0003_phase12_16_integration` | Verified |
| Model SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` | Verified |
| Model version metadata | `phase3-v1.0.0`, Random Forest | Verified |
| Running API | `127.0.0.1:8011`, `/ready` 200 | Verified |
| Running UI | `127.0.0.1:5175` (Vite dev server) | Verified |
| Backend suite, pre-change | 248 passed, 10 skipped, 1 failed — read from `artifacts/phase_17/logs/pytest_after_hardening.txt`, not re-run before editing | Verified from log |
| Frontend unit / typecheck / build / E2E | 64 / 0 / 0 / 14 (re-run after the changes: unchanged) | Verified |

Installed runtime versions observed (see `09_DEPENDENCY_AND_ENVIRONMENT_AUDIT.md`): FastAPI 0.165.0,
Starlette 1.10.0, Pydantic 2.14.3, pydantic-settings 2.16.3, SQLAlchemy 2.0.58, Alembic 1.20.1,
psycopg2-binary 2.9.13, pytest 9.2.0, PyYAML 6.0.3.

## Work performed

1. Printed the working directory and confirmed it is the authorised worktree.
2. Enumerated Compose files, workflows and `deploy/` contents by glob rather than assumption.
3. Read the application factory, middleware, configuration and the affected tests.
4. Probed for PostgreSQL on `5432`/`5433` (nothing listening), for a `postgres` Windows service
   (none), and for package managers (`winget` present, `choco`/`scoop` absent).
5. Re-ran the Phase 17 benchmark and route smoke against the pre-existing API process before restarting
   it on the new code.

## Files modified

None. This report records observation only.

## Tests executed

The pre-change backend count is Phase 17's recorded run; the suites below were executed **after** the
Phase 17.1 edits and are reproduced in full in `15_COMPLETE_REGRESSION_MATRIX.md`.

| Command | Exit | Result |
|---|---|---|
| `./.venv/Scripts/python.exe -m pytest backend/tests -q` | 1 | 274 passed, 10 skipped, 1 failed (post-change) |
| `cd frontend && npm run test:run` | 0 | 64 passed |
| `cd frontend && npm run typecheck` | 0 | clean |
| `cd frontend && npm run build` | 0 | clean |
| `cd qa && npx playwright test` | 0 | 14 passed |

## Exact results

The baseline reproduces the Phase 17 handover, including its known failure and skips:

- `backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` fails because
  `reports/phase3/bias_by_cabin.csv` and `reports/phase3/error_by_route.csv` do not exist (accepted
  Option D limitation; not fabricated, not edited out).
- 10 PostgreSQL tests skip with `TEST_POSTGRES_URL is not set (no PostgreSQL server available)`.
- `/` and `/health` returned 200 while the database-backed `/ready` also returned 200, confirming the
  running instance was serving with SQLite persistence.

## Evidence

- `artifacts/phase_17_1/logs/infra_availability.txt` — tool and service probe.
- `artifacts/phase_17_1/logs/pytest_backend.txt` — full pre/normalised backend run.
- `artifacts/phase_17_1/logs/model_sha256_after.txt` — hash (identical before and after; see 10).
- `artifacts/phase_17_1/logs/dependency_consistency.txt` — installed vs lock table.
- `artifacts/phase_17_1/logs/pytest_root_suite.txt` — root suite collection error.

## Limitations

- PostgreSQL/Redis/Docker/Caddy presence was checked on the current machine only.
- `winget` exists, but installing PostgreSQL through it would download from the internet, install
  system-wide and require administrator rights — outside the authorisation for this phase, so it was
  not attempted.
- No Git command was run, so the baseline is stated from files and processes, not from a commit.

## Remaining work

None for this report; the baseline it establishes is consumed by `02`–`17`.
