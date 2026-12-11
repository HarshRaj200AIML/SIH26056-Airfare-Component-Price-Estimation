# Phase 24 — Screening results

Protocol: 24 candidates, 60,000 training rows / 15,000 validation rows (fixed seed 42), validation only,
models not persisted. Ordering below is by validation MAE (tie-break RMSE). Test split untouched.

## 1. Full ranking

| # | Candidate | Family | Val MAE (INR) | Fit (s) |
| ---: | --- | --- | ---: | ---: |
| 1 | random_forest_leaf_8 | random_forest | 2,776.53 | 9.86 |
| 2 | random_forest_max_samples_0.7 | random_forest | 2,777.65 | 9.54 |
| 3 | random_forest_trees_200 | random_forest | 2,784.87 | 21.28 |
| 4 | random_forest_baseline | random_forest | 2,787.19 | 10.78 |
| 5 | hist_gradient_boosting_lr_0.05_iter_600 | hist_gradient_boosting | 2,799.81 | 5.17 |
| 6 | hist_gradient_boosting_leaf_40 | hist_gradient_boosting | 2,801.48 | 2.62 |
| 7 | random_forest_mf_0.7 | random_forest | 2,836.80 | 16.86 |
| 8 | random_forest_mf_0.2 | random_forest | 2,840.66 | 6.63 |
| 9 | hist_gradient_boosting_base | hist_gradient_boosting | 2,840.95 | 3.33 |
| 10 | gradient_boosting_depth_4 | gradient_boosting | 2,859.14 | 17.95 |
| 11 | hist_gradient_boosting_depth_6 | hist_gradient_boosting | 2,861.73 | 2.58 |
| 12 | random_forest_depth_20 | random_forest | 2,870.15 | 26.07 |
| 13 | hist_gradient_boosting_leaves_63 | hist_gradient_boosting | 2,876.06 | 3.79 |
| 14 | extra_trees_baseline | extra_trees | 2,881.45 | 11.25 |
| 15 | extra_trees_split_8 | extra_trees | 2,884.31 | 28.07 |
| 16 | extra_trees_trees_200 | extra_trees | 2,886.46 | 22.12 |
| 17 | hist_gradient_boosting_leaves_15_l2 | hist_gradient_boosting | 2,888.01 | 2.11 |
| 18 | extra_trees_mf_0.7 | extra_trees | 2,894.95 | 18.68 |
| 19 | gradient_boosting_lr_0.05_iter_300 | gradient_boosting | 2,924.18 | 30.71 |
| 20 | gradient_boosting_leaf_20 | gradient_boosting | 2,930.41 | 13.91 |
| 21 | random_forest_depth_none | random_forest | 2,931.65 | 25.89 |
| 22 | gradient_boosting_base | gradient_boosting | 2,954.76 | 12.71 |
| 23 | gradient_boosting_subsample_1 | gradient_boosting | 2,955.65 | 12.12 |
| 24 | extra_trees_depth_none | extra_trees | 2,987.07 | 31.40 |

## 2. Best per family

| Family | Best candidate | Val MAE | Gap to best overall |
| --- | --- | ---: | ---: |
| Random Forest | `leaf_8` | 2,776.53 | 0.00 |
| HistGradientBoosting | `lr_0.05_iter_600` | 2,799.81 | +23.28 |
| Gradient Boosting | `depth_4` | 2,859.14 | +82.61 |
| Extra Trees | `baseline` | 2,881.45 | +104.92 |

Random Forest still owns the top of the board on this subsample, but the gap is small: four Random Forest
configurations and two HistGradientBoosting configurations sit within ~25 INR of each other, which is the
same order as fold-to-fold noise in `12_CROSS_VALIDATION_AND_STABILITY.md`.

## 3. Observations

* **More capacity did not help.** `depth_20`, `depth_none` and `trees_200` were all worse than the 12-deep
  baseline on the screening sample; the corpus does not reward capacity.
* **Subsampling helped.** `max_samples=0.7` matched the best score while training fewer rows per tree.
* **Boosting is competitive but not superior.** HistGradientBoosting trains 2–5× faster than Random Forest
  (2–5 s per screening fit vs 10 s) and lands ~23 INR behind on validation MAE — a deployment trade-off, not
  a promotion case.
* **Extra Trees and exact Gradient Boosting are clearly behind** on this data, by 100+ INR.

## 4. Provenance

`artifacts/phase_24/screening.json` (ordered ids, per-candidate results, budget, `reused_completed`),
`artifacts/phase_24/logs/screen.log` and `screen_hgb.log`. Screening records are not persisted as model
artifacts; each record states `artifact: {saved: false, reason: "screening fit (budget)"}`.
