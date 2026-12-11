# Phase 20 — Training Methodology

## Principle

The Phase 3 artefact is the protected baseline. Phase 20 trains candidates on the identical training
partition, with the identical feature contract and preprocessing, and compares them on the identical
validation and test rows. No candidate is activated or written into `models/phase3/`.

## Candidate set

| Key | Algorithm | Rationale |
|---|---|---|
| `original_random_forest` | Phase 3 RandomForest (100, depth 12, max_features 0.4, leaf 2) | protected baseline |
| `rf_tuned` | RandomForest with tuned parameters | tests whether the baseline configuration is under-tuned |
| `extra_trees` | ExtraTreesRegressor | bagging variant with different split randomization |
| `gradient_boosting` | GradientBoostingRegressor | classical boosted trees |
| `hist_gradient_boosting` | HistGradientBoostingRegressor | histogram boosting; fast and strong on tabular data |

XGBoost, LightGBM and CatBoost are **not installed** in the active `.venv`, and Phase 20 did not install
them (the request forbids unnecessary large dependencies and paid services). Their Phase 3 historical
metrics remain metadata, not new experiments.

## Reproducibility

| Item | Value |
|---|---|
| Seed | 42 (split, sampling, model, search) |
| Tuning sample | 45,000 training rows (60,000 for HistGradientBoosting) |
| Sampling | `train.sample(n=..., random_state=42)` |
| CV | `GroupKFold(n_splits=3)` by `itinerary_group_id` |
| Search | `RandomizedSearchCV`, `scoring="neg_mean_absolute_error"`, `n_jobs=1`, `refit=False` |
| Search budget | 5 for RF, 3 for ET/GB, 8 for HGB (RF search alone took 1,021 s) |
| Final refit | full 210,116-row training partition |
| Validation | 45,004 rows, used for selection only |
| Test | 45,033 rows, untouched until selection was locked |

The tuning sample is a deterministic subset of the training partition. It is used only for
cross-validation; the winning configuration is refit on the full training partition. This is the same
pattern Phase 3 used, with a larger sample and more candidates.

## Search spaces

- **RandomForest**: `n_estimators` 100/150/200, `max_depth` 10/12/16/20, `max_features` 0.3/0.4/0.5/0.7,
  `min_samples_leaf` 1/2/4/8, `min_samples_split` 2/5/10, `bootstrap` True/False.
- **ExtraTrees**: `n_estimators` 100/150/200, `max_depth` 10/12/16/20/None,
  `max_features` 0.3/0.4/0.5/0.7, `min_samples_leaf` 1/2/4/8.
- **GradientBoosting**: `n_estimators` 100/150/200, `learning_rate` 0.03/0.05/0.1,
  `max_depth` 3/4/5, `subsample` 0.6/0.8/1.0, `min_samples_leaf` 1/2/4.
- **HistGradientBoosting**: `max_iter` 200/300/400, `learning_rate` 0.03/0.06/0.1,
  `max_leaf_nodes` 31/63/127, `min_samples_leaf` 20/50/100, `l2_regularization` 0.0/0.1/1.0.

The ET and GB budgets were reduced from 5 to 3 after the RF search took 1,021 s; the candidate
set and selection rule were unchanged, and the reduction is recorded in each metadata file.

All spaces are bounded. Search results, including every sampled configuration's mean and standard
deviation of CV MAE, are stored in `artifacts/phase_20/metadata/search_<model>.json`.

## Resource bounds

- `n_jobs=1` inside the search; `n_jobs=2` inside forest fits.
- No GPU, Redis, Celery, Docker or cloud infrastructure.
- HistGradientBoosting uses dense input only because the estimator requires it.
- Search and refit durations are recorded per candidate.

## Overfitting guards

Before selection, every candidate is checked for:

1. validation MAE improvement of at least 0.25% versus baseline;
2. CV MAE no more than 0.5% worse than the baseline CV MAE;
3. validation RMSE no more than 2% worse than baseline;
4. train–validation MAE gap no more than 2× the baseline gap.

A candidate that improves training error but fails these guards is not eligible, regardless of its
test score (which is not consulted at selection time).
