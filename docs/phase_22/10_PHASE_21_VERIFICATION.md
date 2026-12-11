# Phase 22 — 10 Phase 21 Verification (Model Evaluation Dashboard)

## Automated evidence

`backend/tests/test_phase21_model_evaluation.py`: **21 passed**, exit 0.

## Independent re-verification

The Phase 21 verifier was re-run unchanged against the live API and Phase 20 source files:

```
./.venv/Scripts/python.exe artifacts/phase_21/verify_dashboard.py   → exit 0
logs/phase21_reverification.log
```

It confirmed: active model is `original_random_forest` and approved; HGB is `experimental` and not
approved; five models; every model’s test MAE/RMSE/R² matches `model_comparison.csv` exactly;
30 route rows; 6 airline rows; 2 cabin rows; Economy regression 4.6898%; residuals 45,033 test rows;
raw residual charts unavailable; five experiments; five percentile rows; ten price deciles; dataset
300,153 rows / 45,033 test rows / 64-char fingerprint; model hash and size unchanged.

## Live endpoint verification (Journey E)

All nine read-only endpoints returned 200:

`/overview`, `/models`, `/comparison`, `/routes`, `/airlines`, `/cabins`, `/residuals`,
`/experiments`, `/limitations`.

| Requirement | Result |
|---|---|
| `/model-evaluation` frontend route | serves the SPA shell and renders live |
| Five-model comparison | 5 models listed |
| Active / experimental status | original RF active+approved; HGB experimental+not approved |
| Route analysis | 30 routes, documented weak segment flagged |
| Airline analysis | 6 airlines |
| Cabin analysis | 2 cabins, Economy +4.6898% |
| Residual limitations | `histogram_available` / `actual_vs_predicted_available` false, explained |
| Experiment history | 5 experiments |
| Dataset limitations | `days_left` limitation and others present |
| Metric source traceability | values equal `model_comparison.csv` digits |

## No model loading or training

`ModelEvaluationService` reads only small JSON/CSV files under `artifacts/phase_20`; it never opens a
`.joblib`, never imports scikit-learn and never trains. Confirmed by source inspection and by the
endpoint latencies (3.7–8.8 ms median), which are inconsistent with model loading.

## UI

Screenshot `artifacts/phase_22/evidence/model_evaluation_desktop.png` shows the live dashboard:
“Original Random Forest is the currently active model”, test MAE ₹2,613, R² 0.953121, 4 experimental
candidates, HGB marked **NOT APPROVED · EXPERIMENTAL**, and the Phase 20 source badge.

Playwright test 16 asserts the same content against the real backend; test 17 confirms the Phase 18
and 19 pages remain reachable. Phase 21 evidence files retain their recorded hashes
(`artifacts/phase_22/evidence/baseline_hashes.txt`).
