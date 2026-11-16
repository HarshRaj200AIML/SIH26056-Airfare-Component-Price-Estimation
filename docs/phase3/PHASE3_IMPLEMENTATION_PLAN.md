# Phase 3 — Implementation Plan

**Project:** SIH26056 · Airfare Component – Price Estimation
**Phase:** 3 — Advanced Machine Learning Model Development
**Status:** plan written after auditing the Phase 1/2 artefacts (see §1). No result in this document is a metric; all numbers come from the verified data files.

---

## 1. What already exists (audited, not assumed)

| Artefact | Verified content |
|---|---|
| `data/features/feature_dataset.parquet` | 300,153 × 42; split column present; 0 missing cells |
| `data/features/feature_allowlist.csv` | **27** columns (the Phase 2 docs said 36 — corrected) |
| `data/splits/{train,validation,test}.parquet` | 210,116 / 45,004 / 45,033 rows + row-id hashes in manifests |
| `data/processed/cleaned_flights.parquet` | 300,153 × 22, quality flags retained |
| `data/processed/outlier_flags.parquet` | 300,153 × 11, `outlier_class` labels |
| `src/features/build_features.py` | single feature builder shared by train and serve |
| `src/validation/leakage_checks.py` | group-disjoint split + 7 leakage checks |
| `docs/*.md` | Phase 1 design set, Phase 2 data documents |

Data facts re-verified for Phase 3: 6 airlines · 30 directional routes · `days_left` 1–49 (49 distinct) · cabins Economy 206,666 / Business 93,487 · target `price` min 1,105 / median 7,425 / max 123,071.

**Hard constraint carried from Phase 2:** there is no `departure_date` and no booking timestamp. Therefore Phase 3
does **not** model calendar effects, does **not** claim temporal generalisation, and treats `days_left` as the
only booking-window information that exists.

## 2. Objectives

1. A leakage-free, reproducible scikit-learn pipeline (preprocessing + estimator as one object).
2. Baselines (Dummy, OLS, Ridge, Lasso) and six advanced learners (RF, Extra Trees, Gradient Boosting, XGBoost, CatBoost, LightGBM) evaluated on one fixed protocol.
3. Bounded hyperparameter search that never touches the test split.
4. Consolidated comparison table with MAE / RMSE / R² / MdAPE / p90 error / timings.
5. Diagnostics, permutation + built-in importance, SHAP explanations.
6. A conformal prediction interval with empirically measured coverage (not an invented confidence).
7. One serialised best model + metadata + schema + model card + prediction interface + tests.

## 3. Evaluation protocol (frozen before any training)

| Item | Decision |
|---|---|
| Splits | Phase 2 persisted assignment reused verbatim: 210,116 / 45,004 / 45,033 (group-disjoint by `itinerary_group_id` = flight + route + cabin) |
| Groups | One scheduled service. Disjointness means no service is scored on itself. It measures **within-market generalisation to unseen services**, *not* future-date generalisation |
| CV | `GroupKFold(3)` on the training partition only, grouped by `itinerary_group_id` |
| Selection metric | Validation MAE (₹) primary, RMSE tie-break; test evaluated **once** for the selected models |
| Test usage | Reported once per model; never used for tuning or feature decisions |
| Seed | 42 everywhere (`random_state` / `seed`), documented per model |
| Leakage guard | Preprocessing inside the pipeline ⇒ fitted per fold; no target/frequency encoding outside folds; `assert_no_target_leakage` retained |

## 4. Feature decisions

Full rationale in `docs/phase3/FEATURE_AUDIT.md`. Summary: 13 numeric + 7 categorical = **20 model inputs**.
Excluded: `flight` (1,561-value identifier), `route`/`route_unordered` (duplicate of `route_id`),
`duration_hours` (duplicate of `duration_minutes`), `booking_window_category`/`lead_time_group` (redundant
binnings of `days_left`), `is_same_city` (constant), every `audit_*`/`flag_*` column, and all price-derived
diagnostics.

## 5. Target handling

Primary runs train on **raw `price`** so MAE is directly optimised in rupees. A documented experiment (E6)
retrains the winning family on `log1p(price)` and reports both raw-unit and log metrics, because fare is
right-skewed (skew 1.06) and multiplicative. No decision is made from log-space metrics alone.

## 6. Compute budget

The sandbox enforces a 5-minute wall clock per command, so:

- hyperparameter search runs `RandomizedSearchCV(n_iter=8, cv=3)` on a **60,000-row subsample of train** (documented, deterministic);
- the winning configuration is **refit on the full 210,116-row training partition**;
- each model is trained in its own process and writes `models/phase3/candidates/<model>.json`;
- sklearn `GradientBoostingRegressor` is the slowest exact-boosting implementation; it is run with a bounded
  configuration and its timing is reported like every other model.

## 7. Work packages

| # | Package | Output |
|---|---|---|
| P1 | Feature spec + preprocessing pipeline | `src/models/feature_spec.py`, `preprocessing.py` |
| P2 | Baseline trainers | `models/phase3/candidates/*.json` |
| P3 | Advanced trainers | same |
| P4 | Tuning | `models/phase3/tuning/<model>.json` |
| P5 | Evaluation + diagnostics | `reports/phase3/model_comparison.csv`, figures |
| P6 | Explainability | `reports/phase3/feature_importance.csv`, SHAP figures |
| P7 | Uncertainty | conformal interval + coverage report |
| P8 | Selection + serialisation | `models/phase3/best_model.joblib`, metadata/schema/metrics |
| P9 | Inference contract | `src/inference/predict.py` |
| P10 | Tests + docs | `tests/phase3/`, `docs/phase3/*` |

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Business-class fares dominate error scale | Report MAE overall **and** per cabin; never report only aggregate |
| 305 itineraries with conflicting prices (Phase 2) set a noise floor | State it next to the metrics; do not chase it |
| Tuning overfits a 45k validation set | Bounded search space, 3-fold group CV, single configuration per family |
| SHAP on 300k rows is expensive | Explain on a fixed 2,000-row test sample, seed recorded |
| Conformal coverage assumption (exchangeability) | Group-disjoint random split makes it plausible; stated explicitly, and the measured coverage is published whatever it is |
| Time budget per command | Per-model processes + subsampled search; resumable from saved JSON |

## 9. Definition of done

All ten work packages executed, tests green, metrics computed from real runs, model card and final report
written, and every command needed for reproduction listed in `docs/phase3/PHASE3_FINAL_REPORT.md`.
