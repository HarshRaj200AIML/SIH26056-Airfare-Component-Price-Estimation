# Phase 24 — Frozen candidate

## 1. Selection

Rule: lowest **validation** MAE, tie-break validation RMSE, over the eight finalists and the one ensemble.
The test split was not consulted. Ranking (validation):

| # | Candidate | Val MAE | Val RMSE | Stage |
| ---: | --- | ---: | ---: | --- |
| 1 | Random Forest (`max_samples=0.7`) | 2,759.5547 | 5,266.6694 | final |
| 2 | Weighted ensemble (RF max_samples + RF leaf_8) | 2,759.5547 | 5,266.6694 | ensemble |
| 3 | Random Forest (`leaf_8`) | 2,769.2725 | 5,294.9212 | final |
| 4 | HistGradientBoosting (`leaf_40`) | 2,769.4351 | 5,148.3792 | final |
| 5 | HistGradientBoosting (`lr_0.05_iter_600`) | 2,799.6745 | 5,178.6565 | final |
| 6 | Gradient Boosting (`depth_4`) | 2,823.7612 | — | final |
| 7 | Extra Trees (`baseline`) | 2,861.2284 | — | final |
| 8 | Extra Trees (`split_8`) | 2,864.6338 | — | final |
| 9 | Gradient Boosting (`lr_0.05_iter_300`) | 2,928.2810 | — | final |

The ensemble tied the finalist exactly (it had collapsed to that member), so the finalist is frozen.
Frozen experiment: `p24_frozen_random_forest_random_forest_max_samples_0.7_06f5b5d3`.

## 2. Validation

| n | MAE | RMSE | R² | MAPE | MdAPE | P90 | bias |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 45,004 | 2,759.55 | 5,266.67 | 0.948616 | 17.07 % | 11.79 % | 7,466.29 | −442.90 |

Additional recorded values: median absolute error 1,164.11; P95 11,268.36; P99 24,068.17; max 58,825.16;
under-prediction 47.3 %; over-prediction 52.7 %; exact hits 0.

## 3. Test — the single post-freeze evaluation

| n | MAE | RMSE | R² | MAPE | MdAPE | P90 | bias |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 45,033 | 2,604.84 | 4,770.10 | 0.952510 | 17.69 % | 11.84 % | 7,158.02 | +333.68 |

Additional: median absolute error 1,080.35; P95 12,141.69; P99 17,229.42; max 52,190.80; under-prediction
40.9 %; over-prediction 59.1 %.

## 4. Comparison with the baseline

| Metric | Baseline (Phase 3 re-fit) | Frozen candidate | Delta | Verdict |
| --- | ---: | ---: | ---: | --- |
| Validation MAE | 2,773.1972 | 2,759.5547 | −13.6425 (−0.492 %) | better |
| Validation RMSE | 5,270.3738 | 5,266.6694 | −3.7044 | better (marginal) |
| Validation R² | 0.948543 | 0.948616 | +0.000073 | better (marginal) |
| Test MAE | 2,613.2787 | 2,604.8380 | −8.4407 (−0.323 %) | better |
| Test RMSE | 4,739.3159 | 4,770.0993 | **+30.7834** | **worse** |
| Test R² | 0.953121 | 0.952510 | **−0.000611** | **worse** |
| Test bias | +297.7814 | +333.6810 | +35.8996 | slightly more optimistic |

**Read this honestly:** the candidate wins on absolute error (MAE) on both splits but loses on squared error
(RMSE/R²) on test, because it makes a few larger mistakes in the expensive tail while being slightly better
on the typical fare. A 0.3 % MAE gain is inside the run-to-run variation implied by the CV fold spread
(±30–35 INR), so this is **not** evidence that the candidate is a better model — it is evidence that the
Phase 3 configuration is already at the plateau for this feature set.

## 5. Cost profile

| Property | Value |
| --- | --- |
| Fit time (210,116 rows, 8 threads) | 54.35 s |
| Inference | 0.0378 ms / 1000 rows |
| Artifact | `models/phase24/experiments/p24_frozen_.../model.joblib`, 7,680,319 bytes |
| Companion files | `manifest.json`, `metrics.json`, `record.json` |

The artifact is labelled `experimental_not_active`. It is not referenced by `ModelService`, the prediction
endpoints, the conformal interval calibration or any frontend prediction path.

## 6. Evidence

`artifacts/phase_24/frozen_choice.json`, `artifacts/phase_24/comparison.csv` (frozen row),
`artifacts/phase_24/segments/*.csv`, `reports/phase24/phase24_report.md`.
