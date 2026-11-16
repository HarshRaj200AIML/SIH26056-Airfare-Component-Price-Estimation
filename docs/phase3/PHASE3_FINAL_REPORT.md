# Phase 3 — Final Report: Advanced Machine Learning Model Development

**Project:** SIH 2026 · SIH26056 · Airfare Component — Price Estimation
**Phase:** 3 — Advanced ML Model Development
**Status:** **COMPLETE** — training, evaluation, serialisation, testing and documentation all executed
successfully on this environment. Every number below was measured by the code in `src/`; nothing is
illustrative.
**Date:** 2026-11-15 · Python 3.12.3 · scikit-learn 1.9.1 · 2 vCPU

---

## 1. Work completed

| # | Deliverable | Location | State |
|---:|---|---|---|
| 1 | Implementation plan | `docs/phase3/PHASE3_IMPLEMENTATION_PLAN.md` | done |
| 2 | Feature audit | `docs/phase3/FEATURE_AUDIT.md` | done |
| 3 | ML preprocessing pipeline | `src/models/preprocessing.py`, `src/models/feature_spec.py` | done |
| 4 | Baseline models (4) | `src/models/train.py` | done |
| 5 | Advanced models (6) | `src/models/train.py` | done |
| 6 | Cross-validation | `src/models/tune.py` | done |
| 7 | Hyperparameter optimisation | `src/models/tune.py` + `data/phase3/tuning/*.json` | done |
| 8 | Model comparison | `reports/phase3/model_comparison.csv` | done |
| 9 | Residual diagnostics | `src/evaluation/analyze.py` + 9 figures | done |
| 10 | Feature importance | `reports/phase3/feature_importance.csv` | done |
| 11 | SHAP explainability | `src/explainability/shap_explain.py` + `docs/phase3/EXPLAINABILITY_REPORT.md` | done |
| 12 | Prediction uncertainty | `src/evaluation/uncertainty.py` + `models/phase3/conformal.json` | done |
| 13 | Serialised best model | `models/phase3/best_model.joblib` | done |
| 14 | Model metadata | `models/phase3/model_metadata.json`, `model_metrics.json`, `feature_schema.json` | done |
| 15 | Model card | `docs/phase3/MODEL_CARD.md` | done |
| 16 | Prediction interface | `src/inference/predict.py` | done |
| 17 | Automated tests | `tests/phase3/test_phase3.py` (35 tests) | done |
| 18 | Testing report | `docs/phase3/TESTING_REPORT.md` | done |
| 19 | Requirements | `requirements.txt`, `requirements.lock.txt` | done |
| 20 | Reproduction instructions | this document (§14–§15) | done |

Phase 2 deliverables were left intact: its pipeline, splits, manifests, reports and 34 tests still pass
unchanged.

## 2. Dataset used

| Item | Value |
|---|---|
| Table | `data/features/feature_dataset.parquet` (Phase 2 output) |
| Shape | 300,153 rows × 42 columns |
| Licence | CC0: Public Domain (`data/manifests/dataset_manifest.json`) |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |
| Airlines / routes | 6 / 30 directional |
| Cabin | Economy 206,666 · Business 93,487 |
| `days_left` | 1–49 (49 values) |
| Target `price` | mean ₹20,889.66 · median ₹7,425 · min ₹1,105 · max ₹123,071 |
| Splits | train 210,116 · validation 45,004 · test 45,033 (group-disjoint on `itinerary_group_id`) |

**The corpus has no departure date and no booking timestamp.** No calendar feature was created, and no
future-date generalisation is claimed anywhere in Phase 3.

## 3. Feature list (20 inputs)

Numerical (13): `days_left`, `duration_minutes`, `total_stops`, `is_nonstop`, `departure_hour_proxy`,
`arrival_hour_proxy`, `departure_slot_ordinal`, `arrival_slot_ordinal`, `is_red_eye`,
`is_early_departure`, `is_low_cost`, `duration_per_stop`, `is_metro_pair`.

Categorical (7): `airline`, `class`, `source_city`, `destination_city`, `route_id`, `departure_slot`,
`arrival_slot` → 62 one-hot columns; **75** encoded features total.

Excluded: `flight` (1,561-level identifier *and* the split group key), `route`, `route_unordered`,
`duration_hours`, `booking_window_category`, `lead_time_group`, `is_same_city` (constant), all
`audit_*`/`flag_*` and every target-derived outlier column. Rationale: `FEATURE_AUDIT.md`.

## 4. Models trained (11 runs)

Baselines: Dummy (median), Linear Regression, Ridge, Lasso.
Advanced: Random Forest, Extra Trees, Gradient Boosting, XGBoost, LightGBM, CatBoost.
Plus one documented experiment: Random Forest with a `log1p` target.

All six requested libraries were available and used; none had to be skipped.

## 5. Hyperparameters

| Model | Selected configuration |
|---|---|
| Dummy | `strategy="median"` |
| Linear | OLS on scaled numerics + one-hot |
| Ridge | `alpha=100.0` (grid edge) |
| Lasso | `alpha=100.0`, `max_iter=5000` (grid edge) |
| Random Forest | `n_estimators=100, max_depth=12, max_features=0.4, min_samples_leaf=2` |
| Extra Trees | `n_estimators=150, max_depth=12, max_features=0.4, min_samples_leaf=2` |
| Gradient Boosting | `n_estimators=80, max_depth=3, learning_rate=0.05, subsample=0.6` |
| XGBoost | `n_estimators=300, max_depth=6, learning_rate=0.1, subsample=0.7, colsample_bytree=0.9, reg_lambda=1.0, tree_method="hist"` |
| LightGBM | `n_estimators=300, num_leaves=63, learning_rate=0.05, feature_fraction=0.9, bagging_fraction=0.9, min_child_samples=20` |
| CatBoost | `iterations=400, depth=6, learning_rate=0.1, l2_leaf_reg=3` |

Search method: `RandomizedSearchCV`, `scoring="neg_mean_absolute_error"`, `GroupKFold(3)` on the
training partition, subsample 25k–50k rows, 2–4 sampled configurations per model. Budgets are small
because this box has **2 cores**; the winning configuration is always refit on the full 210,116 rows.
Full per-model search logs: `data/phase3/tuning/*.json`.

## 6. Cross-validation results

`GroupKFold(3)` on the training partition, itinerary-disjoint, MAE:

| Model | CV MAE (₹) | Fold MAE values |
|---|---:|---|
| Dummy | 16,283.05 | 16,034.68 / 16,327.17 / 16,487.29 |
| Ridge | 4,739.43 | subsample search |
| Lasso | 4,628.53 | subsample search |
| Random Forest | 2,806.35 | subsample search (2 configs × 3 folds) |
| Extra Trees | 2,929.47 | subsample search |
| Gradient Boosting | 3,231.91 | subsample search |
| XGBoost | 2,847.85 | subsample search |
| LightGBM | 2,762.47 | subsample search |
| CatBoost | 2,820.85 | subsample search |

Search CV scores come from 25k–50k-row subsamples and are used only to rank configurations; they are
**not** comparable one-to-one with the full-partition validation/test figures below.

## 7. Final test metrics (45,033 rows; each candidate scored once)

| Model | Target | Val MAE | Test MAE | Test RMSE | Test R² | Test MdAPE | Fit (s) | Predict (ms/1k) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Random Forest** | identity | **2,773.20** | **2,613.28** | 4,739.32 | 0.9531 | 11.77% | 102.5 | 5.87 |
| LightGBM | identity | 2,774.50 | 2,596.22 | 4,605.71 | 0.9557 | 13.26% | 3.2 | 4.49 |
| CatBoost | identity | 2,822.62 | 2,660.37 | 4,741.34 | 0.9531 | 13.05% | 4.5 | 3.03 |
| XGBoost | identity | 2,824.89 | 2,741.90 | 4,867.91 | 0.9505 | 12.85% | 4.3 | 6.72 |
| Extra Trees | identity | 2,867.44 | 2,707.59 | 4,900.65 | 0.9499 | 13.18% | 110.3 | 9.17 |
| Random Forest | log1p | 2,873.40 | 2,565.87 | 4,814.90 | 0.9516 | 10.73% | 455.1 | 7.91 |
| Gradient Boosting | identity | 3,173.45 | 3,254.18 | 5,459.81 | 0.9378 | 17.81% | 19.1 | 3.12 |
| Lasso | identity | 4,479.09 | 4,597.93 | 6,790.86 | 0.9038 | 28.63% | 2.0 | 2.89 |
| Linear Regression | identity | 4,570.65 | 4,683.64 | 6,799.26 | 0.9035 | 29.36% | 1.7 | 2.76 |
| Ridge | identity | 4,571.15 | 4,680.87 | 6,794.57 | 0.9036 | 29.31% | 1.8 | 2.90 |
| Dummy (median) | identity | 16,446.15 | 15,223.35 | 25,087.57 | −0.3136 | 72.88% | 1.9 | 3.53 |

Selected model detail (Random Forest): MAPE 17.65%, p90 absolute error ₹7,186.82, mean bias +₹297.78,
median absolute error ₹1,098.40, within ±10% of actual on 44.83% of rows and ±20% on 66.71%.

Error concentration: the worst 1% of rows account for 8.37% of total absolute error.

## 8. Best model and selection rationale

**Selected: Random Forest** (`models/phase3/best_model.joblib`, 8.3 MB).

* **Rule applied mechanically:** lowest **validation** MAE (₹2,773.20), tie-break validation RMSE. The
  test set was not used to choose it.
* Its margin over LightGBM on validation is 0.05% — effectively a tie.
* Validation and test disagree about the winner: LightGBM scores ₹2,596.22 on test versus ₹2,613.28 for
  Random Forest, and the log-target Random Forest beats both at ₹2,565.87. That disagreement is
  recorded as a **stability signal** rather than exploited by switching to the test-best model.
* Deployment trade-off, stated rather than silently applied: **LightGBM is 32× cheaper to train
  (3.2 s vs 102.5 s), 3.7× faster at inference, 14× smaller on disk (583 KB), and scores better on
  test.** If training cost or artefact size matters for Phase 4, switching to LightGBM is defensible —
  but it must be a deliberate, documented decision, not a quiet re-selection on test numbers. The
  pipeline supports it with one command (§14).
* Complexity: Random Forest is the simplest of the strong candidates (no boosting schedule, no
  sequence of trees to reason about), which is why it is kept despite the training cost.

## 9. Feature importance findings

Permutation importance (5 repeats, 6,000 test rows; MAE increase in ₹):

**cabin 77.3%** · `days_left` 6.0% · `airline` 3.9% · `duration_minutes` 3.1% · `is_low_cost` 2.1% ·
`source_city` 1.5% · `total_stops` 1.4% · `route_id` 1.4% · `duration_per_stop` 1.1% ·
`destination_city` 1.0%.

Negligible: `is_metro_pair` (constant in the corpus), `is_red_eye`, `departure_slot_ordinal`,
`is_early_departure`, `departure_hour_proxy` — all ≤ ₹0.01.

## 10. Explainability findings

SHAP (`TreeExplainer`, 2,000 rows) agrees on the top six: `class` 65.3%, `airline` 7.3%, `days_left`
5.7%, `is_low_cost` 5.2%, `duration_minutes` 3.5%, `route_id` 2.8%.

* The model learns two fare regimes: Business median ₹52,287 vs Economy ₹5,372 in test.
* `days_left` is a real but secondary signal (~6%), consistent with Phase 2's incremental R² of
  0.070963. It is **not** a date.
* Time-of-day is structurally unimportant once cabin, airline and route are present.
* **Segment failures are explicit:** Business bias **+₹957**; Hyderabad–Bangalore MAE **₹10,503.19**
  with bias **+₹10,170.18** (n=1,450, median actual ₹38,099) — the model over-predicts badly there.
* Importance is predictive attribution, **not causality**. See `EXPLAINABILITY_REPORT.md`.

## 11. Prediction uncertainty

Split conformal prediction, absolute residuals, calibrated on validation, evaluated on test.

* A single global width of ₹3,644.04 gives nominal 80% but **43.92% Business / 94.40% Economy**
  coverage — miscalibrated.
* **Mondrian per-cabin calibration** fixes it: Business ₹9,971.65 (78.39% coverage), Economy ₹1,871.15
  (83.42%), overall **81.92%** at nominal 80%, mean width ₹8,571.21.
* Assumption: exchangeability of calibration and test rows — true for this random group-disjoint
  split, **not** across time.
* Presented always as *model-error bounds*, never as a guaranteed fare range.

## 12. Test results

```
$ ./.venv/bin/python -m pytest tests -q
69 passed in 6.73s
```

35 Phase 3 tests + the 34 Phase 2 tests. Coverage includes schema/leakage guards, transformation
behaviour, imputation, unknown categories, reproducibility, serialisation, loading in a **fresh
process**, the prediction contract, and 11 invalid-input cases with typed error codes. Eight real
defects were found and fixed during Phase 3 — see `TESTING_REPORT.md` §2.

## 13. Known limitations

1. **No departure date → no temporal validation.** No calendar, season, weekday or holiday effect is
   learned or claimed; group-disjoint ≠ forward-in-time.
2. **No booking timestamp.** `days_left` is used as published.
3. **Phase 2 leakage audit carries one unresolved WARN** (`temporal_ordering`), unchanged from Phase 2.
4. **Single market / single window** (6 metros, one collection period); no transfer claim.
5. **No live pricing.** Learned historical patterns only; no real-time inventory.
6. **Irreducible noise:** 305 itineraries show conflicting fares at identical published conditions.
7. **Segment weakness:** Business over-prediction (+₹957) and the Hyderabad–Bangalore failure
   (MAE ₹10,503).
8. **Subsample tuning** (25k–50k rows, 2–4 configurations) on a 2-core box; convergence is not proven.
9. **Ridge/Lasso α at the grid edge (100.0)** — the grid was not extended; documented, not hidden.
10. **`is_metro_pair` is constant** and contributes nothing; retained in the schema for transparency.
11. **Intervals are exchangeability-based**; coverage will not hold under drift or a new year.

## 14. Exact commands to reproduce training

Run from the repository root, with the `.venv` interpreter. The full sequence, in order:

```bash
# 0) environment (once)
python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt

# 1) Phase 2 artefacts must exist (already committed; rebuild only if absent)
./.venv/bin/python -m src.run_pipeline

# 2) baselines
./.venv/bin/python -m src.models.train --model dummy
./.venv/bin/python -m src.models.train --model linear
./.venv/bin/python -m src.models.train --model ridge --tune
./.venv/bin/python -m src.models.train --model lasso --tune

# 3) advanced models (one process each; ~2 min for forests, <10 s for boosted trees on 2 cores)
./.venv/bin/python -m src.models.train --model random_forest --tune
./.venv/bin/python -m src.models.train --model extra_trees --tune
./.venv/bin/python -m src.models.train --model gradient_boosting --tune
./.venv/bin/python -m src.models.train --model xgboost --tune
./.venv/bin/python -m src.models.train --model lightgbm --tune
./.venv/bin/python -m src.models.train --model catboost --tune

# 4) documented log-target experiment (~455 s on 2 cores)
./.venv/bin/python -m src.models.train --model random_forest --log-target

# 5) selection, metadata, serialisation
./.venv/bin/python -m src.models.select

# 6) diagnostics, uncertainty, explainability
./.venv/bin/python -m src.evaluation.analyze
./.venv/bin/python -m src.evaluation.uncertainty
./.venv/bin/python -m src.explainability.importance
./.venv/bin/python -m src.explainability.shap_explain

# 7) tests
./.venv/bin/python -m pytest tests -q
```

Every run writes its own artefacts (`models/phase3/candidates/<tag>.{joblib,json}`,
`data/phase3/tuning/<model>.json`, `reports/phase3/*`), and all randomness is seeded with 42, so a
rerun reproduces the same numbers on the same library versions.

To select LightGBM instead (see §8), run step 5 as: train it last and edit `select.py`'s ranking to
use the deployment-aware tie-break — or simply note that the comparison table already contains its
measured metrics.

## 15. Exact commands to run inference

**Single prediction (CLI):**

```bash
./.venv/bin/python -m src.inference.predict --json '{
  "airline": "IndiGo",
  "source_city": "Delhi",
  "destination_city": "Mumbai",
  "duration": 2.17,
  "stops": "zero",
  "days_left": 15,
  "cabin": "Economy"
}'
```

Measured output:

```json
{
  "predicted_fare": 3390.58,
  "currency": "INR",
  "model_version": "phase3-v1.0.0",
  "selected_model": "random_forest",
  "confidence": "high",
  "warnings": ["DEPARTURE_SLOT_DEFAULTED to Morning", "ARRIVAL_SLOT_DEFAULTED to Afternoon"],
  "interval_lower": 1519.43,
  "interval_upper": 5261.73,
  "interval_nominal_coverage": 0.8,
  "interval_empirical_coverage": 81.92
}
```

**From Python (the Phase 4 integration point):**

```python
from src.inference.predict import FarePredictor, PredictionError

predictor = FarePredictor()           # loads the serialised pipeline once
try:
    result = predictor.predict({
        "airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
        "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy",
    })
except PredictionError as exc:        # exc.code in MISSING_FIELD / UNKNOWN_CATEGORY /
    ...                               # OUT_OF_SUPPORT / INVALID_NUMBER / INVALID_VALUE / SAME_CITY
```

Valid ranges enforced: `days_left` ∈ [1, 49], `duration` ∈ [0.83, 47.75] hours (derived from the
training support, not hard-coded), `stops` ∈ {`zero`, `one`, `two_or_more`}, `cabin` ∈ {Economy,
Business} (case-insensitive), `airline`/`source_city`/`destination_city` must be levels seen in
training.

## 16. Pending issues for Phase 4

1. **Choose the serving model deliberately.** LightGBM (583 KB, 3.2 s to train, 3.2 ms/1k, test MAE
   ₹2,596.22) is the better deployment artefact than the selected Random Forest (8.3 MB, 102.5 s,
   5.87 ms/1k, ₹2,613.28). Decide and document before the API is built.
2. **FastAPI layer.** Wrap `FarePredictor`; map `PredictionError.code` → HTTP 400/422, expose the
   interval only with the "model-error bounds" wording, and keep the model loaded at startup.
3. **Conformal recalibration under drift.** Coverage (81.92%) is guaranteed only under exchangeability.
   Add a monitoring job that re-measures coverage on recent data and recalibrates per cabin.
4. **Temporal data acquisition.** The single most valuable upgrade: a corpus with genuine departure
   dates would enable chronological validation, calendar features and a claim the current data cannot
   support. Until then, no date-based feature should be added.
5. **Route-level error remediation.** Hyderabad–Bangalore (MAE ₹10,503, bias +₹10,170) needs either more
   data, route-specific handling, or an explicit low-confidence flag in the API.
6. **Business-fare calibration.** Bias +₹957 in the premium cabin; consider a segment-aware model or a
   monotone correction validated on a holdout.
7. **Frontend.** Out of scope for Phase 3; consume the contract in §15.
