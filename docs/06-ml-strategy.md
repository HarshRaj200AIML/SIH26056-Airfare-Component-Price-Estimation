# 06 — Machine Learning Strategy (Task 6)

**No model is declared best here.** This document fixes the *protocol* so that a comparison is fair,
and lists what each candidate is expected to offer, with the caveat that expectations are hypotheses
to be tested.

## 6.1 Framing

- **Task:** supervised regression, single target `fare_price` (numeric, INR, positive, right-skewed).
- **Modelling target choice:** train on `log1p(fare_price)` and invert with `expm1` for reporting.
  Rationale: fares are multiplicative (cabin multiplier, route multiplier, booking-window multiplier),
  the residual distribution is heavy-tailed, and MAE/RMSE in log space penalises *relative* error,
  which is what matters across ₹3,000 and ₹40,000 fares. **Both raw-target and log-target runs will be
  reported**, because the choice changes the error profile: log-target optimises relative error and
  will look worse in raw MAE on expensive tickets.
- **Evaluation unit:** one row = one (itinerary, capture/booking-window) decision point.
- **Baselines that must be beaten:** (a) global median fare; (b) route median fare; (c)
  route × cabin median fare; (d) route × cabin × `days_left`-bucket median. If gradient boosting
  cannot beat (d) on MAE, the honest conclusion is that the problem is mostly an aggregation problem
  and the report must say so.

## 6.2 Candidate models

| Model | Why it may be useful here | Advantages | Disadvantages / risks | Encoding |
|---|---|---|---|---|
| **Linear Regression (OLS)** | Interpretable reference; tests whether fare is largely additive in the engineered features | Fast, coefficients in ₹ units are explainable, strong baseline | Violates linearity for high-cardinality route/airline; sensitive to multicollinearity (duration ↔ distance ↔ stops); no interactions unless engineered | One-hot (limited cardinality) + numeric scaling |
| **Ridge (L2)** | Stabilises OLS when route/airline one-hot creates collinearity | Cheap, handles many correlated dummies, closed-form, no feature selection instability | Shrinks all coefficients; still linear; no automatic interactions | One-hot + `StandardScaler` |
| **Lasso (L1)** | Automatic feature selection when many derived features are redundant | Sparse, interpretable, drops noise features | Unstable selection with correlated features; can zero out a genuinely useful route dummy | One-hot + scaling; tune α by time-series CV |
| **Random Forest** | Captures non-linearity and interactions (e.g. business class × short haul) without heavy tuning | Robust to outliers, handles mixed types, gives impurity + permutation importance, minimal preprocessing | Cannot extrapolate beyond training range (bad for unseen future price levels); large memory for 300k × many trees; impurity importance biased toward high-cardinality features | Ordinal/one-hot; native categorical unsupported in sklearn |
| **Extra Trees** | Adds randomness ⇒ lower variance on noisy scraped data | Fast, strong on noisy tabular data, less overfitting than RF on some corpora | Slightly higher bias; same extrapolation limitation | Same as RF |
| **Gradient Boosting (sklearn HGBR)** | Strong accuracy with no external dependency; good default | Handles mixed data, monotone constraints available, native categorical support in recent sklearn | Slower to tune; sensitive to learning rate/depth; no GPU | Native categorical or ordinal |
| **XGBoost** | Usually the accuracy leader on tabular regression; strong regularisation | Fast histogram algorithm, handles missing values natively, built-in early stopping, well-documented | Many hyperparameters; needs careful CV to avoid overfitting a small temporal split; extrapolation limits | `enable_categorical=True` or one-hot |
| **CatBoost** | Handles high-cardinality categoricals (route, airline, flight) with ordered target statistics | Excellent categorical handling out of the box, ordered boosting reduces target leakage, strong defaults | Slower training; larger artefacts; ordered target statistics still need fold discipline | Native (`cat_features`) |
| **LightGBM** | Fastest on large row counts; leaf-wise growth | Very fast, low memory, native categoricals, good with 300k+ rows | Leaf-wise growth overfits small data; needs `min_data_in_leaf` tuning; categorical splits can overfit rare routes | Native categorical |

**Deliberately excluded from the core comparison:** neural networks / MLP / TabNet / transformers.
Rationale: no evidence they beat GBDTs at this data scale, they add tuning and reproducibility cost,
and they obscure per-feature attribution. Revisit only in Phase 4 as a documented experiment.

## 6.3 Encoding strategy

| Feature type | Strategy | Reason |
|---|---|---|
| Low-cardinality nominal (`airline` 6, `cabin` 2, `stops` 3, `dep_time_slot` 6, `arr_time_slot` 6) | One-hot for linear models; native categorical for CatBoost/LightGBM/XGBoost | Keeps the linear baseline honest, avoids arbitrary ordinality |
| Route (`source-destination`, ≤ 30 pairs in the reference corpus) | One-hot for linear; native categorical for GBDT; **out-of-fold target encoding** as a diagnostic | Direct effect and interactions with cabin/booking window |
| High-cardinality (`flight_number`) | **Excluded from v1 features** (identifier-like, unstable across time); if added later, hashing or CatBoost ordered target statistics | Prevents memorising a flight's historical price level |
| Ordinal (`stops`) | Keep numeric when the model can use monotonicity; one-hot for linear | Monotone assumption is defensible for stops |
| Cyclical (`dow`, `month`, `dep_hour`) | sin/cos pairs for linear; integers for trees | Avoids fake ordinality of Monday=0 < Sunday=6 |
| Numeric (`duration_minutes`, `distance_km`, `days_left`) | `StandardScaler`/`QuantileTransformer` for linear; untouched for trees | Linear models need comparable scales; trees are scale-invariant |
| Missing values | Explicit `is_missing_<feature>` indicator + model-native handling (XGBoost/LightGBM) or median imputation for linear | Missingness itself can carry signal; never silently drop rows without reporting the count |

**Target-encoding discipline:** fits only on training folds, smoothed (`(Σy + k·global_mean)/(n + k)`),
out-of-fold for the training matrix, and reused unchanged at inference from the saved artefact.

## 6.4 Numerical preprocessing

1. Convert `duration` (hours or "2h 50m") to integer minutes; reject ≤ 0.
2. Parse/derive `days_left` as an integer ≥ 0; clip to the observed training range and set
   `extrapolation_risk` rather than silently extrapolating.
3. Compute `distance_km` by haversine from airport coordinates (fallback: city centroid).
4. Log-transform the target, not the features, in v1 (keeps feature attributions readable).
5. Cap/winsorise fare outliers **only if** documented — and never remove legitimate business-class
   fares; instead report metrics per cabin.

## 6.5 Feature engineering candidates (each must justify itself empirically)

- `days_left` and `log1p(days_left)`; `days_left` bucketed (0–3, 4–7, 8–14, 15–30, 31–60, 60+).
- `is_weekend_departure`, `dow_sin/cos`, `month_sin/cos`.
- `is_festival_window` (Indian holiday calendar), `days_to_nearest_holiday`.
- `route_is_metro_metro`, `route_distance_km`, `stops_x_duration`, `duration_per_1000km`.
- `is_red_eye` (departure 00:00–05:00), `is_business_hours_departure`.
- `airline_is_lcc` (a curated flag — must be justified against the actual carrier list).
- Route-level historical aggregates (`route_median_fare_by_days_bucket`) — **only out-of-fold**, and
  flagged as the highest-leakage-risk group of features.
- Interaction terms for linear models only (`cabin × days_left`), documented as such.

Each engineered feature is logged in a feature-provenance table with: name, formula, source columns,
availability at prediction time, and ablation result.

## 6.6 Chronological split

```
sort by departure_date (tie-break: booking/days_left, then record hash)
  ├── train        : earliest 70% of departure dates
  ├── validation   : next 15%  (hyperparameter selection, early stopping)
  └── test         : latest 15% (touched once; metrics published as-is)
```

Rules:
- Split on **departure_date**, never on row index or random seed.
- Enforce **group disjointness** on `route+airline+flight_number+departure_date`.
- Additionally report a **leave-one-month-out** backtest (train on months 1–2, test month 3) to expose
  seasonality sensitivity, since the reference corpus spans only ~7 weeks of departures.
- Report the exact cut dates in the model card and in every metrics table.

## 6.7 Cross-validation

- **Primary:** `TimeSeriesSplit` (5 folds, expanding window) on the training portion only, ordered by
  departure_date.
- **Secondary:** `GroupKFold` grouped by itinerary to check that the model is not memorising
  itineraries (used as a diagnostic, not for the headline number).
- Hyperparameter search: random/grid search over a documented, bounded space; selection metric = MAE
  in the original currency units (with RMSE as a tie-breaker); the search budget (n trials) and the
  winning config are recorded for reproducibility.
- **Never** shuffle. **Never** fit scalers/encoders outside a fold.

## 6.8 Leakage prevention checklist (enforced in code)

1. `fare_price` never appears in `X` (asserted by an allowlist of feature names, not a denylist).
2. Encoders/scalers fitted on train folds only, persisted with the model.
3. Group-disjoint splits asserted programmatically (raises if any group appears in two splits).
4. No feature may be derived from a later capture of the same itinerary.
5. Test set read once; the prediction file is hash-recorded before metrics are computed.
6. Feature provenance table reviewed before any new feature is merged.

## 6.9 Metrics

| Metric | Definition | Why | Reporting rule |
|---|---|---|---|
| **MAE** | mean |ŷ − y| | Primary: directly interpretable in ₹, robust to outliers | Headline metric; also reported per cabin and per route tier |
| **RMSE** | √mean (ŷ − y)² | Penalises large errors, which are the costly ones for a traveller | Always reported next to MAE; RMSE ≫ MAE ⇒ heavy tail |
| **R²** | 1 − SS_res/SS_tot | Share of fare variance explained; comparability with literature | Report with the caveat that R² is inflated when the split is random or the corpus has a narrow booking-window mix |
| **MAPE** | mean |(ŷ − y)/y| · 100 | Relative error across fare magnitudes | Report, but flag it: unstable when fares are small; pair with sMAPE or MdAPE |
| **MdAPE / p90 abs error** | median and 90th-percentile absolute percentage error | "How bad is a bad case?" | Report p90 error because users experience the tail, not the mean |
| **Interval coverage** | share of test rows inside [lower, upper] | Honesty of uncertainty (NFR-028) | Nominal vs empirical coverage published side by side |
| **Baseline delta** | MAE improvement over baseline (d) | Proves the model adds value beyond aggregation | Mandatory in the results table |

Metrics are reported **in the original currency**, with the log-space metrics shown separately when a
log target is used, and always with n, the date range, and the model version.

## 6.10 Model selection strategy

1. Rank candidates by **validation MAE** (currency units), with RMSE as the tie-break.
2. Require the winner to beat baseline (d) by a **material** margin; define "material" *before*
   looking at results (proposal: ≥ 10% MAE reduction), to avoid post-hoc storytelling.
3. Confirm on the held-out test set once; publish all candidates' test metrics, not only the winner.
4. Prefer the **simpler** model when test MAE is within 2% of the best (Occam tie-break) — a linear
   model that is nearly as good is a better engineering choice for explainability and latency.
5. Check operational constraints: artefact size, p95 inference latency (NFR-001), SHAP runtime.
6. Write a **model card**: data period, features, metrics, baselines, per-segment errors, calibration,
   known limitations (corpus period, market, binned times), intended and non-intended uses.
7. Register the artefact + encoder + feature list + metrics JSON as one immutable version; serving
   reads only from the registry.

## 6.11 Experiments to run in Phase 2 (pre-registered)

| # | Experiment | Question answered |
|---|---|---|
| E1 | Baselines (a)–(d) | What does "no learning" achieve? |
| E2 | Ridge/Lasso on one-hot features | Is fare mostly additive? |
| E3 | RF vs ExtraTrees | Does extra randomness help on noisy scraped data? |
| E4 | XGBoost / LightGBM / CatBoost with native categoricals | Accuracy ceiling on this corpus |
| E5 | **Ablation: with vs without `days_left`** | How much of the signal is the booking window? (directly answers the problem statement's feasibility question) |
| E6 | Raw vs log target | Error profile trade-off in ₹ |
| E7 | Time-series CV vs random CV | Quantifies the optimism of random splitting (expected: large gap) |
| E8 | Cold-start handling (hold out entire routes) | Error on unseen routes, and whether the fallback interval is honest |
| E9 | SHAP stability across folds | Is the explanation trustworthy or noise? |

## 6.12 Explicit non-claims

- No claim that any model will reach a particular MAE or R².
- No claim of real-time accuracy: the corpus is a 2022 snapshot.
- No claim that SHAP values are causal. They are local attribution of the model's output, not of
  airline pricing.
