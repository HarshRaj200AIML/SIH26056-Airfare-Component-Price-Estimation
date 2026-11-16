# Model Card — Airfare Price Estimation (Phase 3)

**Model name:** `phase3-random-forest-v1`
**Version:** `phase3-v1.0.0`
**Date:** 2026-11-15
**Project:** SIH 2026 · SIH26056 · Airfare Component — Price Estimation
**Owner:** Phase 3 ML pipeline (`src/`)
**Artefact:** `models/phase3/best_model.joblib` (8.3 MB)

---

## 1. Objective

Estimate a domestic airfare (in INR) from itinerary attributes known *before* purchase: cabin class,
airline, origin, destination, duration, number of stops and the booking window (`days_left`).

The purpose is a **price-estimation and planning aid** for a hackathon prototype: comparing routes,
understanding fare levels, and sanity-checking a quoted fare. It is not a pricing engine and it does
not quote fares.

## 2. Dataset

| Item | Value |
|---|---|
| Source | Phase 2 audited feature table (`data/features/feature_dataset.parquet`) |
| Underlying corpus | Public Indian domestic flight-fare dataset, licence **CC0: Public Domain** (see `SOURCES.md`, `data/manifests/dataset_manifest.json`) |
| Rows | 300,153 (published 300,261; 108 removed by Phase 2 cleaning gates) |
| Raw columns | 12 → 42 engineered (27 in the Phase 2 allowlist) |
| Airlines | 6 |
| Directional routes | 30 |
| Booking windows | `days_left` ∈ [1, 49], 49 distinct values |
| Cabin classes | Economy (206,666), Business (93,487) |
| Missing cells | 0 |
| Duplicates | 0 exact; 305 itineraries show conflicting fares (noise floor) |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |

**Critical data limitation.** The corpus contains **no genuine departure date and no original booking
timestamp**. `days_left` is a relative booking window as published. No weekday, month, season, holiday
or event feature exists or was created; treating a reconstructed booking date as an observation would
be fabrication, and nothing in this model is claimed about calendar effects.

## 3. Features used (20)

**Numerical (13):** `days_left`, `duration_minutes`, `total_stops`, `is_nonstop`,
`departure_hour_proxy`, `arrival_hour_proxy`, `departure_slot_ordinal`, `arrival_slot_ordinal`,
`is_red_eye`, `is_early_departure`, `is_low_cost`, `duration_per_stop`, `is_metro_pair`.

**Categorical (7):** `airline` (6), `class` (2), `source_city` (6), `destination_city` (6),
`route_id` (30), `departure_slot` (6), `arrival_slot` (6).

After preprocessing: **75** encoded columns (13 numeric + 62 one-hot, `handle_unknown="ignore"`).

**Excluded deliberately:** `flight` (an identifier with 1,561 levels and the split group key), `route`
and `route_unordered` (same information as `route_id`), `duration_hours` (duplicate of
`duration_minutes`), `booking_window_category` and `lead_time_group` (binned copies of `days_left`),
`is_same_city` (constant), every `audit_*` / `flag_*` column, and all target-derived outlier flags.

**Target:** `price` (INR), modelled on its identity scale.

## 4. Training methodology

* Algorithm: `RandomForestRegressor` inside a single scikit-learn `Pipeline`
  (`ColumnTransformer` → `SimpleImputer(median)` for numerics, `SimpleImputer(most_frequent)` +
  `OneHotEncoder(handle_unknown="ignore")` for categoricals → Random Forest).
* No feature scaling (trees are scale-invariant); scaling is used only for the linear baselines.
* Hyperparameters: `n_estimators=100`, `max_depth=12`, `max_features=0.4`, `min_samples_leaf=2`,
  `bootstrap=True`, `random_state=42`.
* Chosen by `RandomizedSearchCV` (2 configurations × 3 group folds on a 25,000-row training subsample,
  scored by MAE), then refit on the **full** 210,116-row training partition.
* Fit time: **102.5 s** on 2 vCPU. Prediction: **5.87 ms per 1,000 rows**.
* Seed: `42` throughout. Search log: `data/phase3/tuning/random_forest.json`.

## 5. Validation methodology

* Split: Phase 2's persisted **group-disjoint** 70/15/15 split on `itinerary_group_id`; every
  observation of one itinerary is confined to a single partition.
* Cross-validation: `GroupKFold(3)` on the training partition, itinerary-disjoint.
* The test partition was not used for tuning, preprocessing choices or selection. Selection ranked
  candidates by validation MAE; the test set was scored once per candidate.
* What this measures: generalisation to **unseen itineraries in the same corpus**. It does not measure
  forward-in-time generalisation, which the data cannot support.

## 6. Test metrics (45,033 rows, measured once)

| Metric | Value |
|---|---:|
| MAE | **₹2,613.28** |
| RMSE | ₹4,739.32 |
| R² | 0.9531 |
| MAPE | 17.65% |
| MdAPE | **11.77%** |
| p90 absolute error | ₹7,186.82 |
| Mean bias (pred − actual) | +₹297.78 |
| Median absolute error | ₹1,098.40 |
| Within ±10% of actual | 44.83% of rows |
| Within ±20% of actual | 66.71% of rows |
| Validation MAE / R² | ₹2,773.20 / 0.9485 |

Baseline context (same split): median Dummy MAE ₹15,223.35 (R² −0.3136); Linear Regression MAE
₹4,683.64; Lasso MAE ₹4,597.93; LightGBM MAE ₹2,596.22. The selected model cuts MAE by **82.8%**
against the median dummy and **43.2%** against the best linear model.

## 7. Prediction uncertainty

* Method: **split conformal prediction**, absolute residuals, calibrated on the **validation** split
  (45,004 rows), evaluated on the **test** split.
* **Mondrian-calibrated by cabin**, because a single global width is badly miscalibrated here: with one
  global half-width of ₹3,644.04, Business coverage was 43.92% and Economy 94.40% at a nominal 80%.
* Per-cabin widths: **Business ₹9,971.65** (coverage 78.39%), **Economy ₹1,871.15** (coverage 83.42%).
  Overall empirical coverage **81.92%** at nominal 80%.
* Assumption: exchangeability between calibration and test rows. This holds for a random group-disjoint
  split of one corpus; it does **not** hold across a time shift, so no temporal guarantee is implied.

Intervals express **model error on this corpus**, not a guaranteed airfare range and not an airline's
price range. They must be presented to users with that wording.

## 8. Explainability

Permutation importance (5 repeats, 6,000 test rows) and SHAP (`TreeExplainer`, 2,000 rows) agree on the
top six: `class` (77.3% / 65.3% of total), `days_left` (6.0% / 5.7%), `airline` (3.9% / 7.3%),
`duration_minutes` (3.1% / 3.5%), `is_low_cost` (2.1% / 5.2%), `route_id` (1.4% / 2.8%). Time-of-day
features contribute negligibly; `is_metro_pair` is constant.

Importance is **predictive attribution, not causation**. See `EXPLAINABILITY_REPORT.md`.

## 9. Known limitations

1. **No departure date.** No calendar, weekday, seasonal or holiday effects are learned or claimed.
2. **No booking timestamp.** `days_left` is used exactly as published; no observation-time effects.
3. **No future-date generalisation.** The model is a cross-sectional fit to one corpus; fares change
   with revenue management, fuel, competition and events that are not features here.
4. **One market, one window.** Six Indian metros, a single collection period. Results do not transfer
   without revalidation.
5. **Segment weakness.** Business fares are over-predicted (bias +₹957); Hyderabad–Bangalore is a clear
   failure (MAE ₹10,503, bias +₹10,170).
6. **Irreducible noise.** 305 itineraries show different fares at identical published conditions.
7. **No unseen-category extrapolation.** Unknown airlines/cities are rejected at inference; a new city
   or carrier requires retraining.
8. **Subsample tuning.** Best configurations were searched on 25k–50k rows, not 210,116.
9. **Not a live price.** Nothing here reflects real-time inventory or current airline pricing.

## 10. Data bias considerations

* **Coverage bias.** Only six metros and six carriers. Tier-2/3 routes, regional carriers and connecting
  itineraries through other hubs are absent or under-represented.
* **Fare-level imbalance.** Economy is 69% of rows but Business 31%; absolute errors scale with fare
  level, which is why intervals are calibrated per cabin.
* **Route imbalance.** Route group sizes range from a few hundred to ~1,800 test rows; the largest
  errors concentrate on the sparsest, most expensive route.
* **Survivorship / selection.** Only fares that were observed are present; withdrawn or sold-out price
  points are invisible.
* **No demographic data** is used, and none should be added for pricing.
* **Proxy features.** `is_low_cost` and `departure_hour_proxy` are derived heuristics, not authoritative
  attributes.

## 11. Intended use

* Educational and hackathon demonstration of an end-to-end, leakage-controlled fare-estimation pipeline.
* Route and cabin fare-level comparison, and sanity-checking a quoted fare **with** a human in the loop.
* Reporting an estimate together with its conformal interval and the model's known error profile.

## 12. Out-of-scope use

* Live quoting, dynamic pricing, or any decision where an inaccurate fare causes financial loss.
* Revenue management or competitive pricing decisions by an airline.
* Any claim of real-time accuracy, guaranteed fare ranges, or future-price prediction.
* Extrapolating to unserved cities, airlines or markets without retraining and revalidation.
* Personalised pricing or any use of protected or demographic attributes.
* Safety-critical or regulatory decisions.

## 13. Deployment considerations

* The serialised **Pipeline** carries preprocessing, so serving cannot drift from training. Load
  `models/phase3/best_model.joblib`; never re-implement feature encoding by hand.
* Use `src/inference/predict.py` (`FarePredictor`), which validates the 7 required fields, rejects
  out-of-support numbers and unknown categories with typed error codes, and reuses the Phase 2 feature
  builders.
* Optional `departure_slot` / `arrival_slot` default to `Morning` / `Afternoon`; the response lists
  those assumptions in `warnings` so they are never silent.
* Memory footprint is modest (8.3 MB model, ~75 float features); CPU-only, no GPU, sub-10 ms per
  1,000 predictions — comfortable behind a FastAPI endpoint.
* Log rejected inputs by error code; monitor the distribution of `days_left`, `class` and route against
  the training schema to detect drift.
* Never present `interval_lower`/`interval_upper` without the "model-error bounds, not a guaranteed
  fare" wording.
* Retrain when the corpus changes materially (new carriers, routes, year); re-run conformal calibration
  on the new validation split and re-measure coverage before serving intervals.

## 14. Reproduction

```bash
./.venv/bin/python -m src.models.train --model random_forest --tune
./.venv/bin/python -m src.models.select
./.venv/bin/python -m src.evaluation.analyze
./.venv/bin/python -m src.evaluation.uncertainty
./.venv/bin/python -m src.explainability.importance
./.venv/bin/python -m src.explainability.shap_explain
./.venv/bin/python -m pytest tests -q
```

Full sequence, timings and environment caveats: `PHASE3_FINAL_REPORT.md`.
