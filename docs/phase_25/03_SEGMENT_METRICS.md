# Phase 25 — Segment Metrics

Computed in `backend/app/ml/reliability/metrics.py`, applied by `build.py` to the **test split**
of the recorded Phase 3 model (45,033 rows). Calibration is separate and validation-only.

## Per-segment fields

| Field | Definition |
| --- | --- |
| `n` | rows in this segment's test partition |
| `mae` | mean absolute error, ₹ |
| `rmse` | root mean squared error, ₹ |
| `median_abs_error` | median absolute error, ₹ |
| `p90_abs_error` | 90th percentile absolute error, ₹ |
| `mean_residual` | mean(predicted − actual), ₹; positive = over-prediction |
| `median_residual` | median(predicted − actual), ₹ |
| `underprediction_pct` | share of rows with residual < 0 |
| `overprediction_pct` | share of rows with residual > 0 |
| `coverage_pct` | share of rows inside the served 80 % cabin interval |
| `mean_interval_width` | mean served interval width, ₹ |
| `bias_ratio` | `|mean_residual| / mae` (0 = unbiased, 1 = pure level error) |
| `evidence_status` | insufficient / limited / moderate / strong |
| `reliability_status` | acceptable / weak |
| `reliability_category` | HIGH / MODERATE / LOW / INSUFFICIENT_EVIDENCE |

Every field is derived from recorded rows; there is no synthetic filling. When a segment has
no interval evidence the coverage fields are `null` rather than 0.

## Corpus-level result (test split)

| n | MAE | RMSE | Median AE | P90 AE | Mean residual | Coverage | Mean width |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 45,033 | ₹2,613.2787 | ₹4,739.3159 | ₹1,098.3967 | ₹7,186.82 | +₹297.7814 | 81.92 % | ₹8,571.59 |

## Reliability classification of the 30 directional routes

| Class | Count |
| --- | --- |
| supported (≥ 30 rows) | 30 |
| insufficient evidence | 0 |
| limited evidence (30–99 rows) | 0 |
| weak (MAE > 1.5 × global MAE) | 4 |

Weak routes (all four are flagged in `overview.json` and on the dashboard):

| Route | n | MAE | Bias | Coverage |
| --- | --- | --- | --- | --- |
| Hyderabad→Bangalore | 1,450 | ₹10,503.19 | +₹10,170.18 | 32.76 % |
| Chennai→Bangalore | 1,135 | ₹5,084.27 | +₹870.99 | 68.37 % |
| Chennai→Hyderabad | 485 | ₹4,173.05 | +₹2,060.62 | 64.95 % |
| Delhi→Kolkata | 1,804 | ₹4,038.63 | +₹30.08 | 69.07 % |

Note Delhi→Kolkata: its MAE is high but its bias is almost zero, i.e. dispersion rather than a
level error — the opposite pattern to Hyderabad→Bangalore (see the phase report).

## Cabin-level result

| Cabin | n | MAE | Coverage (80 %) | Half-width |
| --- | --- | --- | --- | --- |
| Economy | 31,607 | ₹1,203.68 | 83.42 % | ₹1,871.09 |
| Business | 13,426 | ₹5,931.71 | 78.39 % | ₹9,970.41 |

Business error is ~4.9× Economy error on this corpus, which is why a single global width was
rejected in Phase 3 (43.92 % Business coverage) and Mondrian widths are kept.

## How to reproduce

```bash
PYTHONPATH=. PYTHONIOENCODING=utf-8 ./.venv/Scripts/python.exe backend/scripts/phase25/run_phase25.py
```

Writes `artifacts/phase_25/segments/*.json`, `routes.csv`, `overview.json`, `calibration.json`,
`ood_profile.json`, `hyderabad_bangalore.json`, `route_model_research.json`,
`route_calibration_research.json`, `evidence_version.json`, `baseline.json`.
