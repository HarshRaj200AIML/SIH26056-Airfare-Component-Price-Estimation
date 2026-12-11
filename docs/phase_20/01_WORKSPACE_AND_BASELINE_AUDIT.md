# Phase 20 — Workspace and Baseline Audit

## Workspace

`C:\Users\harsh\.freebuff\worktrees\25f26004\1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33`

Read-only inspection covered the dataset, Phase 2 pipeline, Phase 3 training/selection code and
metadata, the model artifact, the Phase 4 prediction service/schema, and the Phase 18/19 integrations.
No Git, deployment, cloud, paid service or Phase 21 work was used.

## Protected baseline

| Property | Value |
|---|---|
| Artifact | `models/phase3/best_model.joblib` |
| Size | 8,153,468 bytes |
| SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Version | `phase3-v1.0.0` |
| Algorithm | `RandomForestRegressor` |
| Target transform | identity |
| Params | `n_estimators=100`, `max_depth=12`, `max_features=0.4`, `min_samples_leaf=2`, `random_state=42` |
| Pipeline | `prep` → `model` |
| Feature order | 13 numeric + 7 categorical (20 source features) |
| Transformed columns | 75 |
| Validation rows | 45,004 |
| Test rows | 45,033 |
| Recorded validation MAE / RMSE / R² | ₹2,773.1972 / ₹5,270.3738 / 0.948543 |
| Recorded test MAE / RMSE / R² | ₹2,613.2787 / ₹4,739.3159 / 0.953121 |
| Canonical estimate | ₹3,390.58 |
| Canonical interval | ₹1,519.43 – ₹5,261.73 |

All baseline checks in `artifacts/phase_20/baseline/baseline.json` passed: hash, size, feature order,
75 transformed columns, canonical point estimate and both interval bounds, plus the recorded metrics.

## Preprocessing

The baseline pipeline is a scikit-learn `Pipeline` of:

1. `SimpleImputer(strategy="median")` on numeric features;
2. `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore")` on categorical
   features;
3. `RandomForestRegressor`.

Numeric scaling is not applied (trees are scale-invariant). The `ColumnTransformer` drops undeclared
columns and uses `sparse_threshold=0.3`. All candidate pipelines use the same transformations and the
same feature order. HistGradientBoosting alone is given a dense copy of the same transformed values
because it rejects sparse input; no value changes.

## Critical workspace finding: missing derived data artifacts

`data/features/feature_dataset.parquet` and `data/splits/*.parquet` referenced by Phase 3 are **not
present** in this workspace. Only the immutable raw CSV and Phase 3 model/metadata remain. The Phase 3
candidate `.joblib` files are also absent; only their metric JSON remains.

Phase 20 therefore reconstructed the derived dataset with the project's unchanged, deterministic
functions:

```
cleaning.clean_dataset(raw, config) → features.build_feature_dataset(cleaned)
→ leakage_checks.make_splits(feature_df, config)  [group_random, seed 42]
```

The reconstruction is validated two ways:

1. split counts exactly match Phase 3 metadata: **210,116 / 45,004 / 45,033**;
2. the original model's reconstructed validation and test metrics match Phase 3 to 4 decimals
   (see `artifacts/phase_20/baseline/split_verification.json`).

That is strong evidence the split is the original Phase 3 split, not merely a similar one. The raw
dataset itself was not modified, and the reconstruction was written only under
`artifacts/phase_20/data/`.

## Phase 18 / Phase 19 integration audit

- The active predictor is loaded once by `ModelService` from `models/phase3`; Phase 20 does not change
  that path, the model version or the serving code.
- Phase 18 batch prediction consumes the same `FarePredictor`; no Phase 18 file is modified.
- Phase 19 explanations build a `shap.TreeExplainer` on `pipeline.named_steps["model"]` and aggregate
  75 transformed columns back to the 20 source features. Candidate SHAP support is tested separately;
  the active Phase 19 engine is untouched.
- Candidate artifacts live only under `artifacts/phase_20/models/` and cannot be loaded accidentally by
  the API, which reads `models/phase3/best_model.joblib`.

## Environment

| Item | Value |
|---|---|
| Python | 3.14.7 |
| scikit-learn | 1.9.1 |
| pandas | 2.3.3 |
| numpy | 2.5.5 |
| SHAP | 0.54.1 |
| joblib | 1.6.0 |
| Visible CPUs | 12 (bounded fits use `n_jobs=2`) |
| XGBoost / LightGBM / CatBoost | **not installed** |
| pyarrow / fastparquet | **not installed** (dataset stored as pickle) |

XGBoost, LightGBM and CatBoost were therefore not re-run; no dependency was installed for Phase 20.
Phase 3's historical metrics for those libraries remain recorded in `models/phase3/model_metrics.json`
but are not treated as Phase 20 experimental results.
