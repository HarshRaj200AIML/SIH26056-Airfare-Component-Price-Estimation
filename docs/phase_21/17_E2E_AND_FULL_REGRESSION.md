# 17 — E2E and Full Regression

## Exact commands and observed exit codes

Run date: 2026-11-28. All commands were executed in the workspace; no Git command was used.

| Command | Exit | Observed result | Log |
|---|---:|---|---|
| `python -m pytest backend/tests -q` | **1** | 384 passed, 10 skipped, 1 known failure | `logs/backend_full.log` |
| `python -m pytest backend/tests/test_phase18_batch.py -q` | **0** | 37 passed | `logs/phase18_backend.log` |
| `python -m pytest backend/tests/test_phase19_explanations.py -q` | **0** | 35 passed | `logs/phase19_backend.log` |
| `python -m pytest backend/tests/test_phase20_optimization.py -q` | **0** | 17 passed | `logs/phase20_backend.log` |
| `python -m pytest backend/tests/test_phase21_model_evaluation.py -q` | **0** | 21 passed | `logs/phase21_backend.log` |
| `cd frontend && npm run typecheck` | **0** | clean | `logs/frontend_typecheck.log` |
| `cd frontend && npm run test:run` | **0** | 82 passed / 13 files | `logs/frontend_tests.log` |
| `cd frontend && npm run build` | **0** | production build, 523 ms | `logs/frontend_build.log` |
| `cd qa && npx playwright test` | **0** | **20 passed** | `logs/playwright_full.log` |
| `python -m bandit -q -r backend/app` | **0** | 0 findings | `logs/bandit.log` |
| `python -m pip_audit -r requirements.txt --format json` | **1** | 8 pre-existing advisories | `logs/pip_audit.log` |
| `cd frontend && npm audit --omit=dev --json` | **0** | 0 vulnerabilities | `logs/npm_audit_prod.json` |
| `python artifacts/phase_20/scripts/06_final_integrity.py` | **0** | 11/11 checks | `logs/phase20_integrity.log` |
| `python artifacts/phase_21/verify_dashboard.py` | **0** | all checks true | `logs/dashboard_verification.log` |

The aggregate status list is `logs/status.txt`. The dedicated Phase 21 suite and the Phase 20 integrity script were rerun after the consolidated pass, both exit 0 (`phase21_backend.log`, `phase20_integrity.log`), and the independent dashboard verification (including model hash, active status and metric values) passed in the final run.

## Playwright suite

All 20 tests passed in 48.2 s:

1. Batch CSV journey.
2. Batch XLSX journey.
3. Phase 19 grounded explanation journey.
4. Phase 19 empty/batch-reachability journey.
5. Prediction → results → explainability.
6. Incomplete prediction form rejection.
7. History listing.
8. Buy/wait advice.
9. Fare calendar.
10. Route optimizer.
11. Anomaly detection.
12. Smart alerts lifecycle.
13. Eco intelligence.
14. Model information/status.
15. Every sidebar page reachable and survives refresh (now includes `/model-evaluation`).
16. **Phase 21 dashboard real-backend journey** (active model, five models, HGB experimental, selection guards, route search for Hyderabad, Economy regression, residual evidence, experiment history, dataset facts).
17. Phase 18/19 reachability after dashboard addition.
18. Tablet no-horizontal-overflow (now includes `/model-evaluation`).
19. Mobile navigation drawer.
20. Mobile forms/overflow.

The dashboard journey uses the real FastAPI process through the Vite proxy; no MSW/interception is used. It also captures `artifacts/phase_21/e2e_model_evaluation.png`.

## Known full-suite failure

`backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` fails for the same pre-existing Phase 20 reason documented in `16_BACKEND_AND_FRONTEND_TESTS.md`: missing legacy `reports/phase3/bias_by_cabin.csv` and `error_by_route.csv`. It is not related to Phase 21 and was not “fixed” by altering the test or faking weaknesses.

## Phase 20 artifact integrity

`06_final_integrity.py` output:

```json
{
  "checks": {
    "original_hash_unchanged": true,
    "original_size_unchanged": true,
    "original_feature_schema_unchanged": true,
    "original_canonical_estimate_unchanged": true,
    "original_canonical_lower_unchanged": true,
    "original_canonical_upper_unchanged": true,
    "original_pipeline_steps": true,
    "dataset_fingerprint_present": true,
    "selection_is_locked": true,
    "candidate_hashes_match_metadata": true,
    "selected_is_valid": true
  },
  "passed": true
}
```

Model SHA verification in the final run: `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`, size `8,153,468` bytes (`logs/model_sha.txt`, `logs/dashboard_verification.log`).

## Independent metric verification

`verify_dashboard.py` queried the running API and compared it to `model_comparison.csv`. All 33 checks returned true, including:

- active model `original_random_forest`;
- HGB `experimental` and `approved: false`;
- five models;
- all five test MAE/RMSE/R² values matching the CSV;
- 30 route rows, 6 airline rows, 2 cabin rows;
- Economy regression +4.6898%;
- 45,033 residual rows, 5 percentile rows, 10 price deciles;
- 300,153 dataset rows and 64-character fingerprint;
- original model SHA and size unchanged.

## Not performed

PostgreSQL, Redis, Docker and Caddy were unavailable and were not started. No deployment or cloud configuration was performed. No Git command was run.
