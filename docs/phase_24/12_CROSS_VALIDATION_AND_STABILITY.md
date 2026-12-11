# Phase 24 — Cross-validation and stability

Cross-validation here is a **stability check on the training partition**, not a second model-selection
round: it never touches validation or test, and its folds are not independent test sets.

## 1. Protocol

* `GroupKFold(n_splits=3)` grouped by `itinerary_group_id`, so whole itineraries stay in one fold.
* Sample: a fixed 60,000-row subsample of the training partition (seed 42).
* Runs for the two strongest single models (the frozen winner and its nearest finalist).

## 2. Results

| Model | Fold 1 | Fold 2 | Fold 3 | Mean MAE | Std |
| --- | ---: | ---: | ---: | ---: | ---: |
| Random Forest (`max_samples=0.7`) | 2,784.90 | 2,831.80 | 2,760.28 | **2,792.33** | 29.67 |
| Random Forest (`leaf_8`) | 2,786.71 | 2,834.52 | 2,748.08 | **2,789.77** | 35.36 |

Note the reversal: on the single validation split `max_samples=0.7` wins by 9.72 INR, but across grouped
folds `leaf_8` is 2.56 INR *better* on the mean. Both differences are far smaller than one standard
deviation of the fold scores.

## 3. What this means for the selection

* The two candidates are **statistically indistinguishable** on this evidence. Preferring one over the other
  is a coin flip dressed as a decision.
* The reported validation gain of 13.64 INR over the baseline is of the same magnitude as the fold noise
  (±30 INR), so the honest claim is: *the candidate is at least as good as the baseline and may be slightly
  better on typical fares; the study cannot prove a real improvement.*
* The test reversal (MAE better, RMSE/R² worse) is consistent with that picture.

## 4. Screening → finalist rank stability

| Candidate | Screen rank | Screen Val MAE | Final Val MAE | Finalist |
| --- | ---: | ---: | ---: | --- |
| random_forest_leaf_8 | 1 | 2,776.53 | 2,769.27 | yes |
| random_forest_max_samples_0.7 | 2 | 2,777.65 | 2,759.55 | yes |
| random_forest_trees_200 | 3 | 2,784.87 | — | no |
| random_forest_baseline | 4 | 2,787.19 | — | no |
| hist_gradient_boosting_lr_0.05_iter_600 | 5 | 2,799.81 | 2,799.67 | yes |
| hist_gradient_boosting_leaf_40 | 6 | 2,801.48 | 2,769.44 | yes |
| random_forest_mf_0.7 | 7 | 2,836.80 | — | no |
| random_forest_mf_0.2 | 8 | 2,840.66 | — | no |
| hist_gradient_boosting_base | 9 | 2,840.95 | — | no |
| gradient_boosting_depth_4 | 10 | 2,859.14 | 2,823.76 | yes |
| hist_gradient_boosting_depth_6 | 11 | 2,861.73 | — | no |
| extra_trees_baseline | 14 | 2,881.45 | 2,861.23 | yes |

Observations:

* The top of the board is stable (Random Forest first, HistGradientBoosting third).
* Individual HistGradientBoosting configurations move a lot: `leaf_40` improved 32.04 INR with full data and
  overtook `lr_0.05_iter_600`. Screening on 60k rows under-estimates boosting performance relative to
  bagging.
* No candidate moved by more than ~1.2 % of its MAE between screening and the full refit, so the screening
  stage is fit for *sizing*, not for fine ranking.

## 5. Evidence

`artifacts/phase_24/cross_validation.json` (fold scores, mean, std, rows, seed),
`artifacts/phase_24/leaderboard.json` → `rank_movement`, and the screening/finalist records under
`models/phase24/experiments/`.
