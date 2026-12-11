# 04 — Final Regression

All commands were executed in this phase, in this workspace, against the running stack
(API `127.0.0.1:8011`, UI `127.0.0.1:5175`). Exit statuses are real. No failure is suppressed and no
suite was re-run for a better colour.

## Backend

| # | Command | Exit | Passed | Failed | Skipped | Duration | Log |
|---|---|---|---:|---:|---:|---|---|
| 1 | `PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests -q` | **1** | 274 | **1** | 10 | 125.70 s | `logs/pytest_backend_full.txt` |
| 2 | `… -m pytest backend/tests/test_phase12_route_optimizer.py test_phase13_anomaly.py test_phase14_alerts.py test_phase15_eco.py test_phase16_integration.py -q` | 0 | 69 | 0 | 0 | 36.89 s | `logs/pytest_phase12_16.txt` |
| 3 | `… -m pytest test_phase17_hardening.py test_phase17_1_proxy_trust.py test_phase17_1_deployment_config.py test_phase17_1_auth.py -q` | 0 | 30 | 0 | 0 | 7.37 s | `logs/pytest_phase17_17_1.txt` |
| 4 | `… -m pytest backend/tests/test_postgres_integration.py -q -rs` | 0 | 0 | 0 | **8** | 0.06 s | `logs/pytest_postgres.txt` |
| 5 | `… -m pytest backend/tests/test_phase9_schema.py -q -rs` | 0 | 10 | 0 | **2** | 0.88 s | `logs/pytest_phase9_skips.txt` |
| 6 | `… -m alembic -c backend/alembic.ini heads` | 0 | — | — | — | — | `0003_phase12_16_integration (head)` |

### The single failure — accepted Phase 3 limitation

`backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets`

Cause: `reports/phase3/bias_by_cabin.csv` and `reports/phase3/error_by_route.csv` are absent and cannot
be regenerated (the Phase 3 training CSVs no longer exist). Accepted under the previously approved
Option D. The test was **not** edited, skipped, weakened or removed, and no model metadata was fabricated.

### The 10 skips — PostgreSQL, unverified

- 8 × `backend/tests/test_postgres_integration.py` — `TEST_POSTGRES_URL is not set (no PostgreSQL
  server available)`.
- 2 × `backend/tests/test_phase9_schema.py` (lines 297, 360) — same reason.

No other test skipped. See `01_POSTGRESQL_TEST_RESULTS.md`.

## Frontend

| # | Command | Exit | Passed | Failed | Duration | Log |
|---|---|---|---:|---:|---|---|
| 7 | `cd frontend && npm run test:run` | 0 | 64 (11 files) | 0 | — | `logs/frontend_unit.txt` |
| 8 | `cd frontend && npm run typecheck` | 0 | — | 0 | — | `logs/frontend_typecheck.txt` |
| 9 | `cd frontend && npm run build` | 0 | — | 0 | 962 ms | `logs/frontend_build.txt` |
| 10 | `cd qa && npm ci --no-audit --no-fund` | 0 | 4 packages (lockfile) | — | 2 s | `logs/npm_ci_qa.txt` |
| 11 | `cd qa && npx playwright test` | 0 | 14 | 0 | 47.4 s | `logs/e2e.txt` |

**E2E was re-run in this phase** (not cited from Phase 17.1): 14 passed, including "every required page
is reachable from the sidebar and survives a refresh" and both responsive projects.

`qa/node_modules` had been pruned from the workspace; it was restored from `package-lock.json` with
`npm ci` (exit 0) before the run. Playwright browser binaries were already present.

## Security and dependency scans

| # | Command | Exit | Result | Log |
|---|---|---|---|---|
| 12 | `artifacts/phase_17/venv_audit/Scripts/python.exe -m bandit -r backend/app -c pyproject.toml -f txt` | 0 | Bandit 1.9.4: **0 High / 0 Medium / 0 Low / 0 Undefined** | `logs/bandit.txt` |
| 13 | `… -m pip_audit --path .venv/Lib/site-packages` | 0 | pip-audit 2.10.1: no known vulnerabilities | `logs/pip_audit_env.txt` |
| 14 | `… -m pip_audit -r backend/requirements.txt` | 0 | no known vulnerabilities | `logs/pip_audit_requirements.txt` |
| 15 | `cd frontend && npm audit --omit=dev` | 0 | **found 0 vulnerabilities** | `logs/npm_audit_frontend.txt` |
| 16 | `cd qa && npm audit` | 0 | **found 0 vulnerabilities** | `logs/npm_audit_qa.txt` |

`npm audit` failed with a registry endpoint error in Phase 17.1. It succeeded in both trees this phase,
which **closes that Phase 17.1 limitation**. No dependency was installed or changed except restoring
`node_modules` from the committed lockfiles.

## Application-level checks

| # | Check | Exit | Result | Log |
|---|---|---|---|---|
| 17 | `python artifacts/phase_17_1/smoke_routes.py --base http://127.0.0.1:8011` | 0 | 24 route checks, 0 failures | `logs/smoke_routes.txt` |
| 18 | Canonical prediction (`POST /api/v1/predict`) | 0 | ₹3390.58, band ₹1519.43–₹5261.73 | `logs/prediction.txt` |
| 19 | `sha256sum models/phase3/best_model.joblib` | 0 | `da384bc6…16bf6f4` (expected) | `logs/model_sha256.txt` |
| 20 | `curl /ready`, `/health` | 0 | 200, 200 | inline |

## Not executed

| Item | Why |
|---|---|
| PostgreSQL tests (8 + 2) | No server, no client, no container runtime, install not authorised |
| PostgreSQL backup/restore drill | same |
| Docker/Compose build and run | No runtime; deployment prohibited |
| Redis limiter tests | No Redis; feature not implemented |
| TLS / Caddy / edge headers | No runtime; no certificate may be acquired |
| `pytest tests` (root Phase 2/3 suite) | Still cannot collect: `ModuleNotFoundError: No module named 'pandera'` (pre-existing, separate environment) |

## Honest summary

Green: 69 Phase 12–16 tests, 30 Phase 17/17.1 tests, 64 frontend unit tests, typecheck, build, 14 E2E
tests, 24-route smoke, Bandit, both pip-audit modes, both npm audits, model hash, Alembic head.

Red/pending: 1 accepted Phase 3 test failure; 10 PostgreSQL skips; root suite collection error.

Nothing was re-run to erase a failure, and no assertion or threshold was altered.
