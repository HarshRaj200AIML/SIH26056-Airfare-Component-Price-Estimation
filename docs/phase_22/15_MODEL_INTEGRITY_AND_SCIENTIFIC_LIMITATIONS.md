# Phase 22 — 15 Model Integrity and Scientific Limitations

## Integrity before and after all checks

| Item | Expected | Final |
|---|---|---|
| Original model SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` | identical |
| Original model size | 8,153,468 bytes | identical |
| Canonical prediction | ₹3,390.58 | ₹3,390.58 |
| Canonical interval | ₹1,519.43–₹5,261.73 | identical |
| Test MAE / RMSE / R² | 2,613.2787 / 4,739.3159 / 0.953121 | identical |
| rf_tuned / extra_trees / gradient_boosting / hist_gradient_boosting hashes | recorded Phase 20 values | all identical |
| Phase 20 `model_comparison.csv` | `6c674c57…` | identical |
| Phase 20 `selection.json` selection | `original_random_forest` | unchanged |
| Phase 21 evidence JSONs | 10 recorded hashes | unchanged |

Evidence: `artifacts/phase_22/evidence/model_integrity.json`, `baseline_hashes.txt`,
`canonical_prediction.txt`, `logs/phase21_reverification.log`.

No model was retrained, fine-tuned, replaced or activated. HistGradientBoosting remains
**EXPERIMENTAL / NOT APPROVED**.

## Scientific limitations preserved verbatim in behaviour

1. The corpus has no original booking timestamps.
2. `days_left` is the published booking window, not a booking timestamp.
3. No weekday, month, season, holiday or festival effect is modelled.
4. No live ticket prices are used or returned.
5. No real-time airline availability or inventory is claimed.
6. Predictions are estimates, not guaranteed fares.
7. Conformal intervals are empirical error bands with no guaranteed coverage for future data.
8. An anomaly is a statistical deviation, **not fraud** and not a probability.
9. Alternative routes are model estimates, not guaranteed bookable itineraries.
10. Eco emissions are estimates from documented factors, with stated assumptions.
11. Hyderabad–Bangalore Business is a documented weak segment (MAE ₹10,503.19, bias +₹10,170.18,
    n=1,450) and is now always disclosed by `/model-info`.
12. R² is explained variance on one holdout split, **not** prediction accuracy.
13. No 99% accuracy claim exists anywhere; MDAPE is 11.77% for the active model and P90 absolute
    error is ₹7,186.82.

## Why HGB was not activated (unchanged)

HGB improves aggregate test MAE (₹2,581.32 vs ₹2,613.28) and R² (0.956472 vs 0.953121) but is worse on
MDAPE (13.2325% vs 11.7669%), P90 error (₹7,507.69 vs ₹7,186.82), mean bias (+₹368.45 vs +₹297.78),
Economy error (+4.69%) and four of six airlines, and it did not clear the pre-registered validation
guards. Aggregate improvement alone is not sufficient evidence for replacement.

## Honesty note

No metric in this report was recomputed from a new training run. Every value is either read from the
frozen Phase 20 artifacts, re-measured from the served model at request time (canonical prediction,
latency), or taken from a test suite run recorded in `artifacts/phase_22/logs/`.
