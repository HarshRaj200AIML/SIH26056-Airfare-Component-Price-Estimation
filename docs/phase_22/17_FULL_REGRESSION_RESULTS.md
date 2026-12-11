# Phase 22 — 17 Full Regression Results

Every command below was run in this phase. Counts and exit codes are copied from the logs named.
`artifacts/phase_22/logs/status.txt` is the machine-readable index.

## Backend

| Suite | Command | Passed | Failed | Skipped | Exit | Log |
|---|---|---:|---:|---:|---:|---|
| Full (before fix) | `python -m pytest backend/tests -q` | 384 | 1 | 10 | 1 | `backend_full.log` |
| Full (after fix) | `python -m pytest backend/tests -q` | **385** | **0** | 10 | **0** | `backend_full_after_fix.log` |
| Model loading | `pytest backend/tests/test_model_loading.py -q` | 9 | 0 | 0 | 0 | `test_model_loading_after_fix.log` |
| Phase 18 | `pytest backend/tests/test_phase18_batch.py -q` | 37 | 0 | 0 | 0 | `test_phase18_batch.log` |
| Phase 19 | `pytest backend/tests/test_phase19_explanations.py -q` | 35 | 0 | 0 | 0 | `test_phase19_explanations.log` |
| Phase 20 | `pytest backend/tests/test_phase20_optimization.py -q` | 17 | 0 | 0 | 0 | `test_phase20_optimization.log` |
| Phase 21 | `pytest backend/tests/test_phase21_model_evaluation.py -q` | 21 | 0 | 0 | 0 | `test_phase21_model_evaluation.log` |
| Phase 10 | `pytest backend/tests/test_phase10_advice.py -q` | 25 | 0 | 0 | 0 | `test_phase10_advice.log` |
| Phase 11 | `pytest backend/tests/test_phase11_fare_calendar.py -q` | 21 | 0 | 0 | 0 | `test_phase11_fare_calendar.log` |
| Phase 12 | `pytest backend/tests/test_phase12_route_optimizer.py -q` | 17 | 0 | 0 | 0 | `test_phase12_route_optimizer.log` |
| Phase 13 | `pytest backend/tests/test_phase13_anomaly.py -q` | 14 | 0 | 0 | 0 | `test_phase13_anomaly.log` |
| Phase 14 | `pytest backend/tests/test_phase14_alerts.py -q` | 16 | 0 | 0 | 0 | `test_phase14_alerts.log` |
| Phase 15 | `pytest backend/tests/test_phase15_eco.py -q` | 14 | 0 | 0 | 0 | `test_phase15_eco.log` |
| Phase 16 | `pytest backend/tests/test_phase16_integration.py -q` | 8 | 0 | 0 | 0 | `test_phase16_integration.log` |
| Phase 17 | `pytest backend/tests/test_phase17_hardening.py -q` | 4 | 0 | 0 | 0 | `test_phase17_hardening.log` |
| Phase 17.1 auth | `pytest backend/tests/test_phase17_1_auth.py -q` | 6 | 0 | 0 | 0 | `test_phase17_1_auth.log` |
| Phase 17.1 proxy | `pytest backend/tests/test_phase17_1_proxy_trust.py -q` | 11 | 0 | 0 | 0 | `test_phase17_1_proxy_trust.log` |
| Phase 17.1 config | `pytest backend/tests/test_phase17_1_deployment_config.py -q` | 9 | 0 | 0 | 0 | `test_phase17_1_deployment_config.log` |

The 10 skips are all PostgreSQL-gated: 2 in `test_phase9_schema.py` and 8 in
`test_postgres_integration.py`, each reporting `TEST_POSTGRES_URL is not set (no PostgreSQL server
available)`. They are environment skips, not disabled tests.

## Frontend

| Check | Command | Result | Exit | Log |
|---|---|---|---:|---|
| Unit/component | `cd frontend && npx vitest run` | 82 passed / 13 files | 0 | `frontend_tests.log` |
| Typecheck | `npx tsc -b --noEmit` | clean | 0 | `typecheck.log` |
| Build | `npm run build` | clean, 43 assets | 0 | `build.log` |

## End-to-end

| Check | Command | Result | Exit | Log |
|---|---|---|---:|---|
| Playwright | `cd qa && npx playwright test` | **20 passed**, workers 1, real backend | 0 | `playwright.log` |

Coverage: prediction, explanation, batch, advice, calendar, optimizer, anomaly, alerts, eco, model
info, sidebar reachability + refresh, model evaluation, Phase 18/19 reachability, tablet and mobile
responsive checks.

## Security

| Check | Result | Exit | Log |
|---|---|---:|---|
| Bandit | 0 findings / 11,382 LOC | 0 | `bandit.log`, `bandit.json` |
| pip-audit runtime | 0 vulnerabilities | 0 | `pip_audit.log` |
| pip-audit lockfile | 4 advisories (black) | 1 | `pip_audit_lock.log` |
| npm audit production | 0 vulnerabilities | 0 | `npm_audit.log` |

## Integrity and evidence

| Check | Result | Exit | File |
|---|---|---:|---|
| Phase 21 independent verifier | `passed: true` | 0 | `phase21_reverification.log` |
| Model + candidates + selection | 11/11 true | — | `evidence/model_integrity.json` |
| Phase 20 / Phase 21 file hashes | unchanged | — | `evidence/baseline_hashes.txt` |
| Live journeys A–E | 69/69 | 0 | `journeys.log`, `evidence/journeys.json` |
| Latency benchmark | all 200 | 0 | `benchmark.log`, `evidence/performance.json` |

## Interpretation

The only non-zero exits in the whole phase are `pip_audit_lock` (black advisories, documented) and
the deliberate *before-fix* backend run retained as evidence of the defect. After the fix the full
backend suite is green.
