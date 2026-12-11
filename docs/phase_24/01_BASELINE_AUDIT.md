# Phase 24 — Baseline audit

Everything below was verified before any Phase 24 experiment ran, and re-verified by
`verify_active_model()` before and after every experiment.

## 1. Active model artifact

| Property | Value |
| --- | --- |
| Path | `models/phase3/best_model.joblib` |
| SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Bytes | 8,153,468 |
| Status after Phase 24 | unchanged (hash re-checked around every experiment) |

`verify_active_model()` raises `Phase24Error` on any drift, and `assert_isolated_path()` refuses to write
to the Phase 3 path at all. Both are covered by tests.

## 2. Recorded Phase 3 contract

`models/phase3/model_metadata.json` records `n_estimators=100, max_depth=12, max_features=0.4,
min_samples_leaf=2, random_state=42`, 20 features, and:

| split | MAE | RMSE | R² | MAPE | bias |
| --- | ---: | ---: | ---: | ---: | ---: |
| validation | 2,773.1972 | 5,270.3738 | 0.948543 | 17.1025 | −442.7263 |
| test | 2,613.2787 | 4,739.3159 | 0.953121 | 17.6457 | +297.7814 |

Reported fit 102.5 s (n_jobs=2), inference 5.866 ms / 1000 rows.

## 3. Dataset and split reconstruction

`pyarrow` is not installed, so Phase 2's parquet export cannot be read. The feature table is rebuilt
**in memory by calling the original Phase 2 functions** — `cleaning.clean_dataset`,
`build_features.build_feature_dataset`, `leakage_checks.make_splits` — with no rule, feature definition
or seed re-implemented.

| Check | Result |
| --- | --- |
| File | `data/raw/kaggle_flight_price_prediction_2022.csv`, 24,683,279 bytes |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` (matches manifest) |
| Rows | 300,153 (0 removed by cleaning) |
| Feature columns | 42; model features 20 (13 numeric + 7 categorical); 75 after preprocessing |
| Split | train 210,116 / validation 45,004 / test 45,033 |
| Group overlap | 0 / 0 / 0 — group-disjoint by `itinerary_group_id` |
| Leakage audit | 0 failures, 1 pre-existing warning (`temporal_ordering`, no date column) |
| Cache | `artifacts/phase_24/cache/prepared_phase24.joblib` (6.1 MB, joblib, ~12 s rebuild) |

## 4. Reproduction audit (must pass before anything else)

The Phase 3 configuration was re-fit on the full training partition by the Phase 24 runner. Its test
evaluation is a **reproduction audit of an already-published frozen model**, not a selection signal; the
baseline is ineligible for selection.

| Metric | Phase 3 record | Phase 24 re-fit | Δ | Tolerance | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Test MAE | 2,613.2787 | 2,613.2787 | 0.0000 | ±1.0 INR | PASS |
| Test RMSE | 4,739.3159 | 4,739.3159 | 0.0000 | ±1.0 INR | PASS |
| Test R² | 0.953121 | 0.953121 | 0.000000 | ±0.0005 | PASS |
| Validation MAE | 2,773.1972 | 2,773.1972 | 0.0000 | — | matches |

The documented weak segment also reproduces exactly: Hyderabad→Bangalore, all cabins, test, n=1,450,
MAE 10,503.1901, bias +10,170.1763 (Phase 3 published 10,503.19 / +10,170.18).

Evidence: `artifacts/phase_24/baseline_reproduction.json`,
`artifacts/phase_24/prepare.json`, `models/phase24/experiments/p24_baseline_*/`.

## 5. Environment

Python 3.14.7, numpy 2.5.5, pandas 2.3.3, scikit-learn 1.9.1, joblib 1.6.0, 12 logical CPUs,
`PHASE24_JOBS=8`. **NOT AVAILABLE:** xgboost, lightgbm, catboost, optuna, pyarrow, psutil, matplotlib,
pandera.
