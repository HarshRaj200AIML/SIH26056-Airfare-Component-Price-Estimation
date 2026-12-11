# Phase 24 — Model families and availability

## 1. Availability matrix

`registry.optional_availability()` probes imports at runtime and records the exact failure. Nothing was
installed.

| Library | Status | Reason recorded |
| --- | --- | --- |
| scikit-learn 1.9.1 | **AVAILABLE** | — (RandomForest, ExtraTrees, HistGradientBoosting, GradientBoosting) |
| xgboost | **NOT AVAILABLE** | not installed in this environment |
| lightgbm | **NOT AVAILABLE** | not installed in this environment |
| catboost | **NOT AVAILABLE** | not installed in this environment |
| optuna | **NOT AVAILABLE** | not installed in this environment |

Consequences, stated plainly:

* The study evaluates **four scikit-learn families**. XGBoost/LightGBM/CatBoost results do not exist in
  Phase 24 and no numbers are borrowed from Phase 3's historical runs to stand in for them.
* Hyperparameter optimisation uses a **deterministic bounded grid**, not Optuna. The method string in every
  artifact says so.
* Installation was not attempted: the environment ad-hoc policy for this task requires approval, and the
  request was to record NOT AVAILABLE rather than install. (Python 3.14 wheels for these libraries are also
  not broadly available yet.)

## 2. Families and their search spaces

All families reuse the Phase 3 preprocessing pipeline (median/most-frequent imputation, one-hot encoding,
no numeric scaling — trees are scale-invariant).

### Random Forest (bagging) — 8 candidates

Base: `n_estimators=100, max_depth=12, max_features=0.4, min_samples_leaf=2`.

One-factor variations around the Phase 3 configuration: `trees_200`, `depth_20`, `depth_none` (with
`min_samples_leaf=4`), `mf_0.7`, `mf_0.2`, `leaf_8`, `max_samples_0.7`. Single-factor changes keep the
attribution of any difference unambiguous.

### Extra Trees (bagging) — 5 candidates

Base: same capacity as the Phase 3 Random Forest. Variations: `depth_none`, `mf_0.7`, `trees_200`,
`split_8` (`max_depth=16, max_features=0.5, min_samples_split=8`).

### HistGradientBoosting (histogram boosting) — 6 candidates

Base: `learning_rate=0.1, max_iter=300, max_leaf_nodes=31, min_samples_leaf=20, l2=0.0`.
Variations: `lr_0.05_iter_600`, `leaves_63`, `leaves_15_l2` (`l2=1.0`), `leaf_40`, `depth_6`.

**Implementation note.** `HistGradientBoostingRegressor` rejects sparse input, and the Phase 3
preprocessor emits a sparse one-hot block. For this family only, `runner.build_model` sets
`prep__cat__onehot__sparse_output=False`. The transformed feature set is identical (same 75 columns, same
categories); only the matrix storage differs. The Phase 3 module and contract are untouched.

### Gradient Boosting (exact, sklearn) — 5 candidates

Base: `n_estimators=120, max_depth=3, learning_rate=0.1, subsample=0.8`.
Variations: `depth_4`, `lr_0.05_iter_300`, `subsample_1`, `leaf_20` (`n_estimators=150,
min_samples_leaf=20`).

## 3. Why these families

* They are the same algorithm class the project already trusts (tree ensembles), so a difference is
  attributable to capacity/regularisation rather than a paradigm change.
* They are all available, deterministic given a seed, and fast enough for a repeatable study on one host.
* The boosting families test the hypothesis that the residual bias on premium/route segments is a
  bias–variance problem rather than a missing feature (the feature set is fixed by Phase 3 and was not
  extended here).

## 4. What is deliberately not tried

* No feature engineering additions — Phase 24 is a model/hyperparameter study under the frozen Phase 3
  feature contract.
* No target transforms beyond identity (Phase 3 already documented a log-target run whose validation
  performance lost to the identity model).
* No neural networks, kernel methods or stacking meta-learners: they are outside the stated scope and would
  add dependencies that are not installed.
