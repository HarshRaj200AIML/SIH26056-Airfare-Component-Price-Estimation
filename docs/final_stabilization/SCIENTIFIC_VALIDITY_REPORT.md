# Scientific validity report (Phase I)

Date: 2026-11-24. Purpose: state, in falsifiable terms, what the model can and cannot support. Numbers are
read from the frozen artefacts (`models/phase3/*.json`, `reports/phase3/*.json`); nothing was retrained and
the model file was not touched
(SHA-256 `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` before and after this cycle).

## 1. Data

| Item | Value |
| --- | --- |
| Corpus | Kaggle *Flight Price Prediction* (Shubham Bathwal, CC0 public domain) |
| Rows × columns | 300,153 × 12 (publisher states 300,261; the 108-row difference is documented, not reconciled) |
| Feature dataset | 300,153 × 42; 20 model features (13 numeric, 7 categorical) |
| Booking window | `days_left` 1–49 — **an ordinal countdown, not a calendar date** |
| Split | group-disjoint by itinerary: 210,116 train / 45,004 validation / 45,033 test, seed 42 |
| CV | `GroupKFold(3)` on itinerary groups |

## 2. Held-out performance (test split, never used for selection)

| Metric | Value |
| --- | --- |
| MAE | ₹2,613.28 |
| RMSE | ₹4,739.32 |
| R² | 0.9531 |
| MAPE | 17.65 % |
| Median absolute error | ₹1,098.40 |
| MdAPE | 11.77 % |
| P90 absolute error | ₹7,186.82 |
| Mean signed error (bias) | +₹297.78 |
| Within ±10 % | 44.83 % of rows |
| Within ±20 % | 66.71 % of rows |
| Share of total error from worst 1 % of rows | 8.37 % |

Validation MAE was ₹2,773.20 (bias −₹442.73). Model chosen by validation MAE; the test winner would have
been `random_forest_log1p`, a disagreement that is reported as a stability signal rather than resolved by
peeking.

## 3. Uncertainty (split conformal, Mondrian by cabin)

| Item | Value |
| --- | --- |
| Nominal coverage | 80 % |
| Empirical coverage (test) | **81.92 %** |
| Half-width, Economy | ₹1,871.15 (coverage 83.42 %) |
| Half-width, Business | ₹9,971.65 (coverage 78.39 %) |
| Mean interval width | ₹8,571.21 (median ₹3,742.30) |
| Global-width baseline | 79.35 % coverage, mean width ₹7,197.24 — **worse per cabin** (Business 43.92 %, Economy 94.40 %) |

The Mondrian calibration is what makes the intervals honest across cabins: a single global width would
leave Business badly under-covered (43.9 % for an 80 % promise). Reported coverage is empirical on the
test split, not a theorem.

## 4. What drives the prediction

Permutation importance (5 repeats, 6,000 test rows): `class` 77.3 %, `days_left` 6.0 %, `airline` 3.9 %,
`duration` 3.1 %, `is_low_cost` 2.3 %. SHAP (TreeExplainer, 2,000 rows) agrees: `class` 65.3 % of mean
|SHAP|, then `airline`, `days_left`, `is_low_cost`, `duration`, `route_id`.

Consequence: the model is largely a **cabin-and-route price-level model** with a booking-window curve. It
is not a demand model and has no notion of season, holiday, competitor pricing or remaining inventory.

## 5. Claims the evidence supports

* A point estimate with a typical error near ₹1,100–2,600, and an 80 % interval that achieves ≥80 %
  empirical coverage globally and in Economy (83.4 %), marginally short in Business (78.4 %).
* Relative comparisons *within the same cabin and route* are meaningful for "buy now vs wait" advice at
  the `days_left` scale, because the interval width is calibrated per cabin.
* Explanations: the top drivers are stable across permutation importance and SHAP.

## 6. Claims the evidence does **not** support

| Claim | Why not |
| --- | --- |
| A specific flight's ticket price on a specific date | no departure date, no flight number, no inventory; `departure_hour_proxy`/`arrival_hour_proxy` are slot proxies |
| Price movement over calendar time | corpus has no timestamp; "wait" advice is a `days_left` counterfactual, not a forecast |
| Seasonality / holiday effects | no calendar features exist |
| Live or observed fares | no provider; `live_observation_source.available = false` |
| Certified emissions | `eco-2024-v1` is a planning-grade approximation, explicitly "not a measured emission" and not comparable to ICAO CORSIA or an airline report |
| Fraud or anomaly ground truth | anomaly score is a modified z-score against model residuals, "not fraud detection" |
| Causal statements | SHAP values are attributions of the fitted function, not causal effects; the UI labels them "Not causal" |
| Guaranteed interval coverage | conformal guarantee is marginal, under exchangeability; reported 81.92 % is empirical |

## 7. Bias and fairness

`bias_by_cabin` (test): Business bias **+₹956.84** (median actual ₹52,287 vs predicted ₹53,754.67, n=13,426);
Economy **+₹17.83** (₹5,372 vs ₹5,655.69, n=31,607). Business is systematically over-predicted and has the
widest intervals — a known, documented weakness rather than a hidden one.

The Phase 3 route/cabin bias tables (`reports/phase3/bias_by_cabin.csv`, `error_by_route.csv`) do **not
exist in this workspace** (Option D, 2026-11-24). The model-info endpoint therefore returns an empty
`known_weaknesses` list, and one backend test
(`test_model_loading.py::test_model_info_has_no_paths_or_secrets`) fails on that assertion. The numbers
above come from `diagnostics.json`, which is present; the CSV artefacts were **not** fabricated.

## 8. Leakage and protocol checks (verified by reading the code/artefacts)

* Target never enters the feature frame; 20-feature allowlist is explicit in `feature_schema.json`.
* Group-disjoint split by `itinerary_group_id` prevents near-duplicate itineraries straddling splits.
* `GroupKFold(3)` for CV, same grouping.
* Test split untouched during model selection.
* Conformal calibration on validation, evaluation on test — separate splits.
* No feature derived from `price` (e.g. no target encoding of route price).

## 9. Validity verdict

**Scientifically valid as a demonstrator of price estimation from itinerary attributes, with explicit
limits.** Accurate enough (MAE ₹2,613, R² 0.953) to be credible in a demo and an academic report; not
accurate or complete enough to price a real ticket, predict a fare trend or certify emissions. Every UI
surface states these limits (13 in-product limitation phrases on the pages, plus the API's own caveat
strings), and the model-info page publishes the metrics rather than hiding them.
