# 03 — Metric Source Traceability

No dashboard value is recalculated from raw data. Every number maps to a Phase 20 field. The backend only parses, selects and shapes evidence.

## Model-level mapping

| API field | Source | Notes |
|---|---|---|
| `cv_mae` | `model_comparison.csv:cv_mae` | Grouped CV mean |
| `cv_mae_std` | `cv_baseline.json` for baseline; candidate metadata `cv.cv_mae_std` | Standard deviation |
| `validation_mae` | `model_comparison.csv:validation_mae` | Selection validation split |
| `validation_rmse` | `baseline.json:reported_validation.rmse`; candidate metadata `validation_metrics.rmse` | Validation only |
| `test_mae` | `model_comparison.csv:test_mae` | Independent test split |
| `test_rmse` | `model_comparison.csv:test_rmse` | Independent test split |
| `test_r2` | `model_comparison.csv:test_r2` | Explained variance |
| `test_mdape_pct` | `model_comparison.csv:test_mdape_pct` | Median APE |
| `test_p90_abs_error` | `model_comparison.csv:test_p90_abs_error` | 90th percentile absolute error |
| `test_bias` | `model_comparison.csv:test_bias` | Mean error, positive = over-prediction |
| `fit_seconds` | `model_comparison.csv:fit_seconds` | Recorded training time |
| `artifact_bytes` | `model_comparison.csv:artifact_bytes` | Recorded artifact size |
| `canonical_prediction` | `canonical_candidates.json:predictions` | Recorded canonical itinerary result |
| `status` / `approved` | `selection.json:selected` | Only the selected key is active |

## Recorded comparison values

| Key | CV MAE | Validation MAE | Test MAE | Test RMSE | Test R² |
|---|---:|---:|---:|---:|---:|
| `original_random_forest` | 2,729.9470 | 2,773.1972 | 2,613.2787 | 4,739.3159 | 0.953121 |
| `hist_gradient_boosting` | 2,734.5806 | 2,773.0754 | 2,581.3181 | 4,566.7847 | 0.956472 |
| `extra_trees` | 2,825.0959 | 2,897.0003 | 2,681.2669 | 4,832.0450 | 0.951268 |
| `rf_tuned` | 2,776.1841 | 2,863.1521 | 2,690.2909 | 4,828.0558 | 0.951349 |
| `gradient_boosting` | 2,783.5565 | 2,771.2510 | 2,758.9342 | 4,852.9969 | 0.950845 |

The dedicated backend test `test_metrics_match_phase20_source_evidence` reads `model_comparison.csv` and asserts every model's CV, validation and test values with `pytest.approx`.

## Segment mapping

`segment_metrics.csv` rows are keyed by `model`, `segment` (`route_id`, `airline`, `class`) and `level`. The service intersects the active model and selected candidate by level and computes only the difference and percentage difference between the two recorded MAEs. The displayed MAEs themselves are untouched source values.

- Route rows: 30 intersecting recorded routes.
- Airline rows: 6 intersecting airlines.
- Cabin rows: 2 intersecting cabins.
- No missing route, airline or cabin is inferred.

## Selection mapping

| Guard | Source field | Rule |
|---|---|---|
| Validation MAE improvement | `selection.json:candidates[].val_improvement_pct` | at least +0.25% |
| CV MAE delta | `selection.json:candidates[].cv_delta_pct` | no more than 0.5% worse |
| Validation RMSE delta | `selection.json:candidates[].rmse_delta_pct` | no more than 2.0% worse |
| Train–validation gap | `selection.json:candidates[].gap_ratio` | no more than 2.0× baseline |

The service exposes each candidate's recorded fields and `eligible` flag. It never promotes a candidate based on test metrics alone.

## Residual mapping

- Aggregate fields (`median_absolute_error`, `p90_abs_error`, `abs_error_p95`, `abs_error_p99`, `bias_mean_error`) come from `metadata/residuals.json:by_model`.
- Price-decile rows come from `error_by_actual_price_decile` (5 models × 10 deciles).
- Hyderabad–Bangalore Business rows come from `weak_segment_hyderabad_bangalore_business`.
- Raw per-row residual data is absent; the API says so instead of inventing a distribution.

## Dataset mapping

Rows, raw columns, model features, transformed feature count, split counts, group overlap, cleaning counts and fingerprint come from `data/dataset_audit.json`. No count is hardcoded in the UI.

## API evidence snapshots

Full JSON responses captured from the running local API are in `artifacts/phase_21/evidence/`:

- `overview.json`, `models.json`, `comparison.json`
- `routes.json`, `airlines.json`, `cabins.json`
- `residuals.json`, `experiments.json`, `limitations.json`

The benchmark script also independently asserts active model, five models, 30 routes and +4.6898% Economy delta (`artifacts/phase_21/logs/performance.json`).
