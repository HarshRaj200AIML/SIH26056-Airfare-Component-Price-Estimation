# 02 — Phase 20 Source Artifact Audit

Phase 20 is the sole source of dashboard metrics. The dashboard reads only small descriptive files; it does not load a `.joblib` candidate or the 95 MB raw feature table.

## Files used by the service

| Evidence file | Size (bytes) | Fields used |
|---|---:|---|
| `model_comparison.csv` | 710 | CV/validation/test metrics, RMSE, R², MDAPE, P90, bias, fit time, artifact size |
| `segment_metrics.csv` | 26,546 | Route/airline/cabin rows for the active model and all candidates |
| `metadata/selection.json` | 2,597 | Selected model, retain flag, rule, guards, candidate eligibility |
| `metadata/test_results.json` | 6,275 | Recorded test result fields and selection context |
| `metadata/residuals.json` | 12,153 | Aggregate residual metrics, price deciles, weak segment |
| `metadata/cv_baseline.json` | 705 | Baseline group-CV mean and standard deviation |
| `metadata/canonical_candidates.json` | 505 | Canonical itinerary prediction per model |
| `metadata/<candidate>.json` | per candidate | Best params, validation metrics, CV, timings, search summary |
| `baseline/baseline.json` | — | Baseline params, validation report |
| `data/dataset_audit.json` | 11,710 | Row/column counts, split, fingerprint, cleaning |
| `evidence/performance.json` | 2,419 | Recorded 1-row/1,000-row latency and load time |

## Integrity values observed

- Original model SHA-256: `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`
- Original model size: 8,153,468 bytes
- `selection.json` SHA-256: `2050db0af6e2cb7d949536aee7b46556dca50c6aa2fe3e34f2253f5c5694fab2`
- `model_comparison.csv` SHA-256: `6c674c576737fc400b79bab0d95987c75ea904f6785d6d07df2a703fec6d5d74`
- Dataset fingerprint: `e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b`
- Dataset rows: 300,153; test rows: 45,033; group overlap: none.

Hashes and the integrity command output are preserved in `artifacts/phase_21/logs/phase20_hashes.txt` and `artifacts/phase_21/logs/phase20_integrity.log`.

## Integrity check

`artifacts/phase_20/scripts/06_final_integrity.py` was run, not edited:

```text
phase20_integrity=0
passed: true
checks: 11/11 true
```

The 11 checks cover original hash, original size, feature schema, canonical estimate/interval, pipeline steps, dataset fingerprint presence, locked selection, candidate hashes, and valid selected model.

## Read policy

`ModelEvaluationService`:

- resolves only known relative artifact names under `Settings.phase20_artifacts_dir`;
- accepts no user-supplied file path;
- caches the parsed evidence once per process behind a lock;
- raises `EvaluationDataUnavailableError` (HTTP 503) if a required artifact cannot be read;
- never imports `joblib`, never calls `load()`, never calls `fit()` or `predict()`.

Pytest `test_dashboard_never_loads_a_model_or_trains` monkeypatches `joblib.load` to raise and calls every dashboard endpoint successfully.

## What is not present

Phase 20 saved aggregate residual metrics and actual-price-decile errors, but not per-row residuals or per-row actual/predicted values. The API therefore returns:

- `histogram_available: false` with a reason;
- `actual_vs_predicted_available: false` with a reason.

No synthetic residual record is created.
