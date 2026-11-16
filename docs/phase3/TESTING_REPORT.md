# Phase 3 — Testing Report

**Project:** SIH 2026 / SIH26056 — Airfare Component, Price Estimation
**Suite:** `tests/phase3/test_phase3.py` (35 tests) + the Phase 2 suite (34 tests)
**Result:** **69 passed, 0 failed** in 6.73 s — measured, not projected.

```
$ ./.venv/bin/python -m pytest tests -q
.....................................................................    [100%]
69 passed in 6.73s
```

Environment: Python 3.12.3, `.venv`, pandas 3.1.1, numpy 2.5.4, scikit-learn 1.9.1, xgboost 3.4.1,
lightgbm 4.7.0, catboost 1.2.10, shap 0.54.1, 2 vCPU.

---

## 1. What is covered

### 1.1 Data schema validation

| Test | Verifies |
|---|---|
| `test_feature_lists_are_disjoint_and_complete` | `MODEL_FEATURES` = 13 numeric + 7 categorical, no overlap |
| `test_target_is_not_a_model_input` | `price` never appears among inputs |
| `test_forbidden_features_are_excluded` | No identifier / audit / flag / target-derived column and no split-group key `itinerary_group_id` in the model inputs |
| `test_audit_reports_expected_counts` | `audit_features()` reports 20 features |
| `test_split_assignments_are_persisted_and_disjoint` | Splits are exactly `{train, validation, test}` and share **no** `itinerary_group_id` |
| `test_no_departure_date_columns_exist` | No fabricated calendar feature (`departure_date`, `season`, `weekday`, `month`, `holiday`) exists in the feature table |

### 1.2 Feature transformations and leakage

| Test | Verifies |
|---|---|
| `test_preprocessor_fits_only_on_given_rows` | Fitted category levels come only from the rows passed in — no global/held-out state |
| `test_unknown_category_encodes_to_zeros` | `handle_unknown="ignore"` serves an unseen airline instead of raising |
| `test_missing_values_are_imputed` | `NaN` numeric and `None` categorical are imputed; output is finite `float64` |
| `test_scaling_only_for_linear_models` | `StandardScaler` present for Ridge, absent for tree pipelines |
| `test_log_target_regressor_roundtrip` | `log1p` wrapper trains in log space, predicts in INR, positive and correctly scaled |

### 1.3 Metrics correctness

| Test | Verifies |
|---|---|
| `test_metrics_known_values` | MAE / RMSE / bias match hand-computed values on a 3-row case |
| `test_mape_guarded_against_zero_actuals` | Zero actuals produce no `ZeroDivisionError` |

### 1.4 Model training, serialisation and loading

| Test | Verifies |
|---|---|
| `test_training_is_seed_reproducible` | Two fits with `random_state=42` give identical predictions |
| `test_best_model_artefacts_exist` | `best_model.joblib`, `model_metadata.json`, `model_metrics.json`, `feature_schema.json` all present |
| `test_saved_pipeline_loads_and_predicts` | The persisted Pipeline predicts from constructed inference features |
| `test_model_loads_in_a_fresh_process` | A **separate interpreter** loads the artefact and returns a positive fare (guards against accidental in-process state) |
| `test_metadata_matches_saved_model` | Metadata describes the artefact actually on disk |

### 1.5 Prediction contract and error handling

| Test | Verifies |
|---|---|
| `test_prediction_returns_contract_fields` | Response carries fare, currency, version, inputs, warnings; interval brackets the point estimate |
| `test_module_level_predict_helper` | `predict()` convenience wrapper works |
| `test_cabin_changes_are_served` | `"business"` alias normalises and changes the prediction |
| `test_deterministic_predictions` | Repeated calls on identical input return the identical fare |
| `test_invalid_inputs_raise_actionable_errors` (11 cases) | `OUT_OF_SUPPORT` (`days_left` 0 and 400; `duration` −1 and 500), `UNKNOWN_CATEGORY` (airline, cabin, city), `SAME_CITY`, `INVALID_VALUE` (bad stops), `INVALID_NUMBER` (non-numeric `days_left`), `MISSING_FIELD` |
| `test_error_payload_is_serialisable` | Typed errors convert to JSON for an API layer |
| `test_non_object_payload_rejected` | A non-dict payload raises `PredictionError` |

## 2. Defects found and fixed during Phase 3

Every one of these was caught by execution or by these tests — none were assumed away.

| # | Defect | Effect | Fix |
|---|---|---|---|
| 1 | `RandomizedSearchCV` received a one-shot generator as `cv` | Folds consumed after the first candidate; search results unreliable | Splits materialised as an explicit list (`src/models/tune.py`) |
| 2 | `LogTargetRegressor` did not subclass `BaseEstimator` | `Pipeline.predict` raised `AttributeError: no __sklearn_tags__` on sklearn 1.9 | Inherits `RegressorMixin, BaseEstimator`, stores `estimator_` |
| 3 | Conformal coverage used `groupby(...).groups` (original parquet labels) to index a 45k array | `IndexError` | Uses `groupby(...).indices` (positional) |
| 4 | Single global conformal width | Business coverage 43.9% / Economy 94.4% at nominal 80% | Mondrian calibration by cabin → 78.4% / 83.4% |
| 5 | `build_features` concatenated `days_left` twice | `narwhals DuplicateError` on every prediction | Overlapping derived columns dropped before concat |
| 6 | SHAP could not explain the pipeline output | `UFuncTypeError … isnan … dtype('O')` | Sparse output densified and cast to `float64` before explaining |
| 7 | Search budgets sized for many cores on a 2-core box | One forest search exceeded the 5-minute command limit | Per-family budgets + depth-bounded forests; documented in `EVALUATION_STRATEGY.md` §4 |
| 8 | `select.py` labelled the log-target variant identically to its identity counterpart | Ambiguous comparison table | Label suffixed `(log1p target)` |

Four initially failing tests were themselves wrong (sparse `np.asarray` in an assertion, an unfitted
`ColumnTransformer` attribute, a rounding tolerance, and a substring assertion on metadata). Those were
corrected in the tests, not by weakening the code — the underlying behaviour was already right.

## 3. What is deliberately not tested

* **No test asserts a specific metric value** (e.g. "MAE must be 2,613.28"). Pinned scores hide
  regressions and rot with library upgrades. Metrics live in `model_metrics.json` and are reported in
  the docs.
* **No live-airline comparison.** There is no ground truth feed; nothing here claims live accuracy.
* **No FastAPI/HTTP layer.** Phase 3 stops at the callable contract; transport tests belong to Phase 4.
* **No concurrency/load test.** Throughput is measured (5.87 ms per 1,000 rows) but not under parallel
  load.

## 4. How to run

```bash
# everything
./.venv/bin/python -m pytest tests -q

# Phase 3 only
./.venv/bin/python -m pytest tests/phase3 -q

# with per-test detail
./.venv/bin/python -m pytest tests/phase3 -v
```

## 5. Notes on stability

Two tests are intentionally slow-ish but bounded: `test_model_loads_in_a_fresh_process` spawns a new
interpreter and loads the 8.3 MB artefact (≈2 s). Everything else uses small samples (≤2,000 rows) or
the saved model, which keeps the whole suite under 7 s and safe to run on every change.
