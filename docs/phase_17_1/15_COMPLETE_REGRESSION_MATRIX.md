# 15 — Complete Regression Matrix

Every command below was executed in this phase, after all code changes, against the restarted API and
the existing UI. Exit statuses are the real ones (`$?`, or `PIPESTATUS[0]` where output was filtered).
No failing suite is presented as passing.

## Backend

| # | Command | Exit | Passed | Failed | Skipped | Duration | Log |
|---|---|---|---:|---:|---:|---|---|
| 1 | `PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests -q` | **1** | 274 | **1** | 10 | 48.42 s | `artifacts/phase_17_1/logs/pytest_backend.txt` |
| 2 | `… -m pytest backend/tests/test_phase17_1_proxy_trust.py -q` | 0 | 11 | 0 | 0 | (in #1) | same |
| 3 | `… -m pytest backend/tests/test_phase17_1_deployment_config.py -q` | 0 | 9 | 0 | 0 | (in #1) | same |
| 4 | `… -m pytest backend/tests/test_phase17_1_auth.py -q` | 0 | 6 | 0 | 0 | (in #1) | same |
| 5 | `… -m pytest backend/tests/test_postgres_integration.py` | — | 0 | 0 | **10** | — | skipped: `TEST_POSTGRES_URL is not set (no PostgreSQL server available)` |
| 6 | `… -m pytest tests -q` (root Phase 2/3 suite) | **2** | — | — | — | 2.25 s | `artifacts/phase_17_1/logs/pytest_root_suite.txt` — collection error: `ModuleNotFoundError: No module named 'pandera'` |
| 7 | `… -m alembic -c backend/alembic.ini heads` | 0 | — | — | — | — | `0003_phase12_16_integration (head)` |

Suite composition inside #1: Phase 4–8 baseline tests, Phase 9 schema, Phase 10 advice, Phase 11
calendar, Phase 12 optimizer, Phase 13 anomaly, Phase 14 alerts, Phase 15 eco, Phase 16 integration,
Phase 17 hardening (4 tests) and the 26 new Phase 17.1 tests.

### The one failure — accepted limitation, unchanged

`backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets`

- Cause: `reports/phase3/bias_by_cabin.csv` and `reports/phase3/error_by_route.csv` do not exist
  (Phase 3 artefacts cannot be regenerated — the training CSVs are gone). Accepted under the previously
  approved Option D.
- The test was **not**   edited, skipped, weakened or parametrised away. No model metadata was altered to
  simulate the files. See risk 7 in `16_REMAINING_RISKS.md`.

### The 10 skips — PostgreSQL, unverified

Exact reason string: `TEST_POSTGRES_URL is not set (no PostgreSQL server available)`. They remain
classified as **unverified**, not "passed". See `04_POSTGRESQL_VERIFICATION.md`.

## Frontend and E2E

| # | Command | Exit | Passed | Failed | Skipped | Duration | Log |
|---|---|---|---:|---:|---:|---|---|
| 8 | `cd frontend && npm run test:run` | 0 | 64 | 0 | 0 | 19.09 s | `…/frontend_unit.txt` |
| 9 | `cd frontend && npm run typecheck` | 0 | — | 0 | — | — | `…/frontend_typecheck.txt` |
| 10 | `cd frontend && npm run build` | 0 | — | 0 | — | 0.805 s | `…/frontend_build.txt` |
| 11 | `cd qa && npx playwright test` | 0 | 14 | 0 | 0 | 47.7 s | `…/e2e.txt` |

## Security and dependencies

| # | Command | Exit | Result | Log |
|---|---|---|---|---|
| 12 | `artifacts/phase_17/venv_audit/Scripts/python.exe -m bandit -r backend/app -c pyproject.toml -f txt` | 0 | 0 High / 0 Medium / 0 Low / 0 Undefined | `…/bandit_after.txt` |
| 13 | `… -m pip_audit --path .venv/Lib/site-packages` | 0 | no known vulnerabilities | `…/pip_audit_after.txt` |
| 14 | `… -m pip_audit -r backend/requirements.txt` | 0 | no known vulnerabilities (**resolves this session**) | `…/pip_audit_requirements.txt` |
| 15 | `cd frontend && npm audit --omit=dev` | **1** | `audit endpoint returned an error` — **not obtained** | `…/npm_audit_frontend.txt` |
| 16 | `cd qa && npm audit` | **1** | same | `…/npm_audit_qa.txt` |
| 17 | installed-vs-lock comparison (Python) | 0 | 4 drifts: fastapi, sqlalchemy, numpy, pandas | `…/dependency_consistency.txt` |

## Infrastructure and configuration

| # | Check | Exit | Result | Log / evidence |
|---|---|---|---|---|
| 18 | `yaml.safe_load` on 3 workflows + 3 Compose files | 0 | all parse | command output in this phase |
| 19 | `bash -n deploy/bootstrap-host.sh` | 0 | clean | — |
| 20 | `bash -n deploy/scripts/pg-backup.sh` | 0 | clean | — |
| 21 | `bash -n deploy/scripts/pg-restore.sh` | 0 | clean | — |
| 22 | `preflight_production_env.py` good fixture | 0 | 0 failures, 0 warnings | `…/preflight_proxy_ok.txt` |
| 23 | `preflight_production_env.py` wildcard proxy | **1** | 1 failure (wildcard) | `…/preflight_proxy_wildcard.txt` |
| 24 | `preflight_production_env.py` invalid proxy | **1** | 1 failure (not an IP/CIDR) | `…/preflight_proxy_invalid.txt` |
| 25 | `preflight_production_env.py` Phase 17 good fixture | 0 | 0 failures, 1 warning (`TRUSTED_PROXY_IPS` unset) | `…/preflight_recheck.txt` |
| 26 | `smoke_routes.py` (24 route checks) | 0 | 24 × 200 | `…/smoke_routes.txt` |
| 27 | `backup_restore_drill.py` (SQLite, disposable) | 0 | PASS | `…/backup_restore_drill.txt` |
| 28 | `alembic upgrade head` on SQLite (inside fixtures/drill) | 0 | 0001→0002→0003 | `…/backup_restore_drill.txt` |
| 29 | `alembic upgrade head` on PostgreSQL | — | **Not run** — no server | `04` |
| 30 | Compose/build execution | — | **Not run** — no Docker; prohibited | `02`, `08` |
| 31 | Redis limiter tests | — | **Not run** — no Redis, no implementation | `06` |

## Performance

| # | Command | Exit | Result | Log |
|---|---|---|---|---|
| 32 | `bench_phase17.py --base http://127.0.0.1:8011` (run 1) | 0 | all 200; 8-client run 23×200 + 1×429 | `…/bench_phase17_1.txt` |
| 33 | same (run 2) | 0 | same shape, higher latency | `…/bench_phase17_1_run2.txt` |
| 34 | `profile_optimizer_phase17.py` | 0 | 54 `ModelService.predict` calls; 7.584 s cumulative | `…/profile_optimizer_phase17_1.txt` |

## Environment restore after the recorded runs

| # | Command | Exit | Result | Log |
|---|---|---|---|---|
| 35 | `cd frontend && npm ci --no-audit --no-fund` | 0 | 243 packages installed from `package-lock.json` (the tree had been pruned between turns) | `…/npm_ci_frontend.txt` |
| 36 | `cd frontend && npm run test:run` (restored tree) | 0 | 64 passed | `…/frontend_unit_after_reinstall.txt` |

This does not change any result above; it restores the workspace to a runnable state and confirms the
committed lockfile still produces a passing tree.

## Honest summary

- **Green:** frontend unit/typecheck/build, E2E, all 26 new tests, route smoke, Bandit, both pip-audit
  modes, SQLite migration + backup/restore drill, preflight fixtures, YAML/bash syntax.
- **Red, expected and pre-existing:** 1 backend test (accepted Phase 3 limitation), root suite
  collection (missing `pandera`), `npm audit` (registry endpoint error).
- **Not executed:** PostgreSQL, Redis, Docker/Compose run, TLS/edge, real reverse proxy.
- No suite was re-run to obtain a different colour, and no failure was suppressed.
