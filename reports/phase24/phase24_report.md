# Phase 24 — Model research report

Generated: 2026-12-02T17:15:23+00:00  
Status: **experimental**. The active model is unchanged (`sha256 da384bc6d5e99c77…`).

## Frozen candidate

- Experiment: `p24_frozen_random_forest_random_forest_max_samples_0.7_06f5b5d3`
- Model: Random Forest (max_samples_0.7) (random_forest)

| split | n | MAE | RMSE | R² | MAPE % | MdAPE % | P90 | bias |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| validation | 45004 | 2,759.55 | 5,266.67 | 0.948616 | 17.07 | 11.79 | 7,466.29 | -442.90 |
| test | 45033 | 2,604.84 | 4,770.10 | 0.952510 | 17.69 | 11.84 | 7,158.02 | 333.68 |

## Phase 3 baseline re-fit

| split | MAE | RMSE | R² | bias |
| --- | --- | --- | --- | --- |
| validation | 2,773.20 | 5,270.37 | 0.948543 | -442.73 |
| test | 2,613.28 | 4,739.32 | 0.953121 | 297.78 |

## Improvement vs baseline

- validation MAE: -13.64 INR (0.49 %)
- test MAE: -8.44 INR (0.32 %)
- Negative deltas mean the frozen candidate is better on that split.

## Hyderabad–Bangalore (all cabins)

Definition: test split, route Hyderabad→Bangalore, all cabins (the documented Phase 3 segment).
- frozen: n=1450, MAE 10,944.69, bias 10,622.14
- baseline re-fit: n=1450, MAE 10,503.19, bias 10,170.18
- Phase 3 reference: n=1450, MAE 10,503.19, bias 10,170.18 (the re-fit reproduces it, which is the audit)
- the frozen candidate still over-predicts this segment by 10,622.14 INR on average.
- Business-only slice of the same route (no published Phase 3 figure): n=979, MAE 15,717.79, bias 15,588.03

## Screening → finalist stability

| candidate | family | screen rank | screen val MAE | final val MAE | finalist |
| --- | --- | --- | --- | --- | --- |
| random_forest_leaf_8 | random_forest | 1 | 2,776.53 | 2,769.27 | yes |
| random_forest_max_samples_0.7 | random_forest | 2 | 2,777.65 | 2,759.55 | yes |
| random_forest_trees_200 | random_forest | 3 | 2,784.87 | n/a | no |
| random_forest_baseline | random_forest | 4 | 2,787.19 | n/a | no |
| hist_gradient_boosting_lr_0.05_iter_600 | hist_gradient_boosting | 5 | 2,799.81 | 2,799.67 | yes |
| hist_gradient_boosting_leaf_40 | hist_gradient_boosting | 6 | 2,801.48 | 2,769.44 | yes |
| random_forest_mf_0.7 | random_forest | 7 | 2,836.80 | n/a | no |
| random_forest_mf_0.2 | random_forest | 8 | 2,840.66 | n/a | no |
| hist_gradient_boosting_base | hist_gradient_boosting | 9 | 2,840.95 | n/a | no |
| gradient_boosting_depth_4 | gradient_boosting | 10 | 2,859.14 | 2,823.76 | yes |
| hist_gradient_boosting_depth_6 | hist_gradient_boosting | 11 | 2,861.73 | n/a | no |
| random_forest_depth_20 | random_forest | 12 | 2,870.14 | n/a | no |
| hist_gradient_boosting_leaves_63 | hist_gradient_boosting | 13 | 2,876.06 | n/a | no |
| extra_trees_baseline | extra_trees | 14 | 2,881.45 | 2,861.23 | yes |
| extra_trees_split_8 | extra_trees | 15 | 2,884.31 | 2,864.63 | yes |
| extra_trees_trees_200 | extra_trees | 16 | 2,886.46 | n/a | no |
| hist_gradient_boosting_leaves_15_l2 | hist_gradient_boosting | 17 | 2,888.01 | n/a | no |
| extra_trees_mf_0.7 | extra_trees | 18 | 2,894.95 | n/a | no |
| gradient_boosting_lr_0.05_iter_300 | gradient_boosting | 19 | 2,924.18 | 2,928.28 | yes |
| gradient_boosting_leaf_20 | gradient_boosting | 20 | 2,930.41 | n/a | no |
| random_forest_depth_none | random_forest | 21 | 2,931.65 | n/a | no |
| gradient_boosting_base | gradient_boosting | 22 | 2,954.76 | n/a | no |
| gradient_boosting_subsample_1 | gradient_boosting | 23 | 2,955.65 | n/a | no |
| extra_trees_depth_none | extra_trees | 24 | 2,987.07 | n/a | no |

## Largest absolute bias (frozen candidate, test)

| dimension | group | n | frozen MAE | frozen bias | MAE delta vs baseline |
| --- | --- | --- | --- | --- | --- |
| route | Hyderabad-Bangalore | 1450 | 10,944.69 | 10,622.14 | 441.50 |
| source | Hyderabad | 6343 | 4,124.20 | 2,784.22 | 57.54 |
| route | Chennai-Hyderabad | 485 | 4,061.42 | 1,935.20 | -111.63 |
| destination | Bangalore | 8800 | 4,089.74 | 1,931.28 | 66.09 |
| route | Bangalore-Chennai | 1474 | 2,894.82 | -1,653.02 | -36.99 |
| days_left_group | 0-3 | 1569 | 4,427.56 | -1,542.35 | -2.03 |
| route | Hyderabad-Chennai | 769 | 2,211.94 | 1,464.66 | -35.52 |
| route | Delhi-Chennai | 1432 | 2,152.72 | -1,123.05 | -39.04 |

## Optimization method

- deterministic bounded grid (Optuna not installed); grid sizes {'random_forest': 8, 'extra_trees': 5, 'hist_gradient_boosting': 6, 'gradient_boosting': 5}.
- screening on 60,000 training / 15,000 validation rows; finalists refit on the full 210,116-row training partition.
- selection rule: lowest validation MAE, tie-break validation RMSE; test read once, after freeze.
- no candidate was promoted; Phase 3 remains the active model.
