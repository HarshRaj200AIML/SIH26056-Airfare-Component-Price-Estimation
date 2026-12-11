# Phase 20 — Hyperparameter Search

## Protocol

- Search: `RandomizedSearchCV`, `scoring="neg_mean_absolute_error"`, `refit=False`.
- CV: `GroupKFold(3)` by `itinerary_group_id`, seed 42.
- Search data: deterministic training-only subsample (45,000 rows; 60,000 for HGB).
- Parameters are pipeline parameters and therefore use the `model__` prefix.
- Every sampled configuration, its mean and standard deviation of CV MAE, and the winner are stored
  in `artifacts/phase_20/metadata/search_<model>.json`.

## Search results

| Candidate | Iterations | Rows | Best parameters | Best CV MAE | Search time |
|---|---:|---:|---|---:|---:|
| `rf_tuned` | 5 | 45,000 | 200 trees, depth 12, max_features 0.7, leaf 8, split 5, bootstrap false | ₹2,776.1841 | 1,021.23 s |
| `extra_trees` | 3 | 45,000 | 100 trees, depth 12, max_features 0.7, leaf 8 | ₹2,825.0959 | 154.07 s |
| `gradient_boosting` | 3 | 45,000 | 200 trees, lr 0.05, depth 5, subsample 1.0, leaf 2 | ₹2,783.5565 | 110.31 s |
| `hist_gradient_boosting` | 8 | 60,000 | 300 iters, lr 0.03, 63 leaves, leaf 50, L2 1.0 | ₹2,734.5806 | 123.77 s |
| **baseline** (no search) | — | 45,000 | Phase 3 configuration | **₹2,729.9470** | 45.96 s |

Total search wall time was about **23.5 minutes**. The RF search alone was 1,021 s because unbounded
`bootstrap=false` forests with 200 trees and `max_features=0.7` are expensive on 30,000-row folds.
After that measurement the ET/GB budgets were reduced from 5 to 3 configurations. This is a budget
change only: no search was scored on validation or test, and the selection rule is unchanged.

## Sampled configurations (mean ± std CV MAE)

### RandomForest (`rf_tuned`)

| Rank | Configuration summary | CV MAE |
|---:|---|---:|
| 1 | 200 trees, depth 12, mf 0.7, leaf 8, split 5, no bootstrap | 2,776.18 ± 41.03 |
| 2 | 100 trees, depth 20, mf 0.5, leaf 2, split 10, no bootstrap | 2,848.96 ± 109.97 |
| 3 | 100 trees, depth 20, mf 0.4, leaf 1, split 2, no bootstrap | 2,869.65 ± 106.77 |
| 4 | 200 trees, depth 20, mf 0.7, leaf 2, split 5, no bootstrap | 2,921.13 ± 106.96 |
| 5 | 150 trees, depth 20, mf 0.7, leaf 2, split 2, no bootstrap | 2,928.37 ± 120.10 |

All five sampled RF configurations were worse than the baseline CV MAE. The search did not find a
better RF region within this budget.

### ExtraTrees

| Rank | Configuration summary | CV MAE |
|---:|---|---:|
| 1 | 100 trees, depth 12, mf 0.7, leaf 8 | 2,825.10 ± 14.36 |
| 2 | 100 trees, depth 10, mf 0.5, leaf 1 | 2,853.01 ± 24.69 |
| 3 | 100 trees, depth 10, mf 0.3, leaf 4 | 3,018.18 ± 42.37 |

### GradientBoosting

| Rank | Configuration summary | CV MAE |
|---:|---|---:|
| 1 | 200 trees, lr 0.05, depth 5, subsample 1.0, leaf 2 | 2,783.56 ± 40.02 |
| 2 | 200 trees, lr 0.03, depth 3, subsample 0.6, leaf 1 | 3,088.81 ± 43.54 |
| 3 | 200 trees, lr 0.03, depth 3, subsample 0.6, leaf 4 | 3,089.62 ± 45.70 |

### HistGradientBoosting

| Rank | Configuration summary | CV MAE |
|---:|---|---:|
| 1 | 300 iters, lr 0.03, 63 leaves, leaf 50, L2 1.0 | 2,734.58 ± 26.54 |
| 2–8 | remaining sampled configurations | worse (see JSON) |

HGB came closest to the baseline CV (0.17% worse), but its search took only 124 s because histogram
binning is cheap.

## Search-space coverage and limitations

- The spaces are deliberately bounded (3–4 values per parameter) and sampled, not exhaustive.
- Five RF samples cannot cover the full space; a better RF region may exist outside the sample.
- ET/GB searches were budget-limited to three samples after the RF timing result.
- No search used the validation or test partitions.
- No XGBoost/LightGBM/CatBoost search was run because those libraries are not installed.
- Search runtime is environment-specific and not a production benchmark.

## Conclusion

Hyperparameter tuning did not produce a configuration that beats the baseline on CV. The strongest
CV result is the HistGradientBoosting configuration at ₹2,734.58, still 0.17% worse than the
baseline's ₹2,729.95.
