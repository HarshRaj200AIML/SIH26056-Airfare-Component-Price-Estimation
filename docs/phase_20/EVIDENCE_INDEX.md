# Phase 20 — Evidence Index

## Exact commands and exit codes

All Python commands use:

```
export PYTHONPATH="." PYTHONIOENCODING=utf-8
```

| Command | Exit | Evidence |
|---|---:|---|
| `python artifacts/phase_20/scripts/00_baseline_audit.py` | 0 | `baseline/baseline.json`, `logs/00_baseline_audit.log` |
| `python artifacts/phase_20/scripts/01_build_dataset.py` | 0 | `data/feature_dataset.pkl`, `data/dataset_audit.json`, `logs/01_build_dataset.log` |
| `python artifacts/phase_20/scripts/02_verify_baseline_split.py` | 0 | `baseline/split_verification.json`, `logs/02_verify_split.log` |
| `python artifacts/phase_20/scripts/03_train_candidates.py` | 0 | `models/`, `metadata/`, `logs/train_remaining.log`, `logs/train_hgb.log` |
| `python artifacts/phase_20/scripts/03_train_candidates.py --resume` | 0 | skip check; `logs/03_resume_check.log` |
| `python artifacts/phase_20/scripts/04_select_and_test.py` | 0 | `metadata/selection.json`, `test_results.json`, `model_comparison.csv`, `segment_metrics.csv`, `logs/select_test.log` |
| `python artifacts/phase_20/scripts/05_shap_compatibility.py` | 0 | `evidence/shap_compatibility.json`, `logs/shap_compatibility.log` |
| `python artifacts/phase_20/scripts/06_final_integrity.py` | 0 | `evidence/final_integrity.json`, `logs/final_integrity.log` |
| `python artifacts/phase_20/scripts/07_benchmark.py` | 0 | `evidence/performance.json`, `logs/benchmark.log` |
| `pytest backend/tests/test_phase20_optimization.py -q` | 0 | 17 passed; `logs/test_phase20.log` |
| `pytest backend/tests -q` | 1 | 363 passed, 10 skipped, 1 known failure; `logs/test_backend_full.log` |
| `pytest backend/tests/test_phase18_batch.py -q` | 0 | 37 passed |
| `pytest backend/tests/test_phase19_explanations.py -q` | 0 | 35 passed |
| `cd frontend && npm run typecheck && npm run test:run && npm run build` | 0 | 72 tests, build pass; `logs/frontend_regression.log` |
| `cd qa && npx playwright test` | 0 | 18 passed; `logs/e2e.log` |
| `python -m bandit -q -r backend/app` | 0 | `evidence/bandit.txt` (0 bytes, 0 findings) |
| `npm audit --omit=dev --json` | 0 | `evidence/npm-audit-prod.json` (0 vulnerabilities) |
| `python -m pip_audit -r requirements.txt --format json` | 1 | `evidence/pip-audit.json` (8 pre-existing entries) |

## Key evidence

| Evidence | What it proves |
|---|---|
| `baseline/baseline.json` | Original hash, size, pipeline, feature order, metrics, canonical prediction, 11 checks |
| `baseline/split_verification.json` | Reconstructed split reproduces Phase 3 validation/test metrics |
| `data/dataset_audit.json` | 300,153 rows, cleaning, outliers, distributions, leakage, split, fingerprint |
| `metadata/cv_baseline.json` | Baseline GroupKFold(3) result |
| `metadata/search_*.json` | Every sampled configuration and search winner |
| `metadata/<candidate>.json` | Parameters, train/validation metrics, CV, timings, hash |
| `metadata/selection.json` | Selection locked before test, eligibility table, winner |
| `metadata/test_results.json` | Independent test metrics for all five models |
| `model_comparison.csv` | Primary and robust comparison table |
| `segment_metrics.csv` | Airline, class, source, destination, route, days, stops segments |
| `metadata/residuals.json` | Percentiles, deciles, weak segment |
| `metadata/overfitting.json` | Train/validation/test gaps |
| `metadata/canonical_candidates.json` | Canonical row per model; only original is served |
| `evidence/shap_compatibility.json` | TreeExplainer and 75→20 reconciliation per model |
| `evidence/final_integrity.json` | 11/11 post-experiment checks |
| `evidence/model_hashes.json` | SHA-256 for models, dataset and key evidence |
| `evidence/performance.json` | Warm latency and load timings |
| `evidence/segment_summary.json` | HGB vs baseline segment win/loss counts |
| `evidence/bandit.txt` | Empty Bandit report |
| `evidence/npm-audit-prod.json` | npm production audit |
| `evidence/pip-audit.json` | pip advisories |

## Identity values

- Original model SHA-256:
  `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`.
- Dataset content fingerprint:
  `e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b`.
- Selection file SHA-256:
  `2050db0af6e2cb7d949536aee7b46556dca50c6aa2fe3e34f2253f5c5694fab2`.
- Original canonical estimate: ₹3,390.58; interval ₹1,519.43–₹5,261.73.

## Reproducibility notes

- The dataset was rebuilt with unchanged Phase 2 functions; its file hash and content fingerprint are
  stable across reruns.
- The seed is 42 for split, sampling, model and search.
- Candidate metadata records `test_rows_used: 0`.
- `selection.json` records `test_split_used: false` and was written before the test slice was read.
- Re-running `03 --resume` after training skips completed candidates in 0.5 s.

## CI fixture bundle

The backend CI workflow restores the reviewed test inputs from
`.github/fixtures/phase20-test-evidence.tar.gz`. It contains the dataset, isolated experimental
candidate models and only the metadata needed by Phase 20/21 tests. It does not contain or replace
the active Phase 3 model, and CI does not retrain candidates.

## Known failure evidence

`test_model_info_has_no_paths_or_secrets` fails because `reports/phase3/bias_by_cabin.csv` and
`reports/phase3/error_by_route.csv` are absent. `ModelService._known_weaknesses()` returns `[]` and the
test expects a Hyderabad weakness. This is pre-existing and not caused by Phase 20. The failure is
visible in `logs/test_backend_full.log` and is documented in
[16_BACKEND_AND_FRONTEND_REGRESSION.md](16_BACKEND_AND_FRONTEND_REGRESSION.md).
