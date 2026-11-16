# 01 — Problem Statement Analysis (Task 1)

## 1.1 The problem in technical terms

Given a set of itinerary attributes and booking-window attributes, estimate the fare a passenger
would pay for a specific flight, as a **supervised regression** problem:

```
f(features) -> fare
features = <origin, destination, airline/flight, departure date, departure/arrival time,
            duration, stops, cabin, days_left (booking window), calendar context>
target   = fare_price (amount paid for one adult, one direction, incl. taxes & fees)
```

Technically the interesting part is not fitting a regressor; it is:

- **Chronology.** Fares are a time series of prices for a perishable, capacity-constrained product.
  Random train/test splits leak the future into the past and inflate scores. Splits must be
  chronological.
- **Booking-window leakage.** `days_left` is only observable *at booking time*. If a row's fare was
  captured at search time and its `days_left` was computed from the same capture, the feature is
  valid. If both are reconstructed from different snapshots, `days_left` becomes a leak or a
  tautology.
- **Distribution shift.** Fares move with fuel, seasonality, competitor entry, holidays, and
  capacity. A model trained on Feb–Mar 2022 India data has no reason to be accurate in Nov 2026.
- **Categorical cardinality.** Route and flight-number features are high-cardinality; naive one-hot
  encoding produces thousands of sparse columns.

The deliverable that satisfies the problem statement is therefore a **pipeline**: ingestion →
validation → feature construction → encoding → model comparison → evaluation → explanation →
serving, with reproducible splits and versioned artefacts. The single number the UI shows is the
least interesting output of that pipeline.

## 1.2 The problem in business terms

Airfares are dynamic: the same seat is sold at different prices on different days, and the
passenger cannot see the price curve. The business problem is **decision support under
uncertainty** — "is this fare reasonable for this route/date/airline, and should I book now?" —
not price discovery for a marketplace we do not operate.

Value proposition:

- Give a **reference price** with an interval, so a fare can be judged above/below expectation.
- Make the **cost drivers explicit** (airline, stops, duration, time of day, booking window) so the
  estimate is auditable rather than a black box.
- Enable **airline comparison** on identical route/date/booking-window conditions.

What we explicitly do **not** promise: exact future prices, booking, ticketing, or revenue
management. Those require live GDS/NDC inventory and commercial contracts (see `02-market-research.md`).

## 1.3 The real-world problem faced by passengers

1. **Price opacity** — no visible price history at the point of search for most sale channels.
2. **Timing anxiety** — book now vs. wait, with no quantified basis for either choice.
3. **Fare-anomaly detection failure** — passengers cannot tell an unusually high fare from a normal one.
4. **Comparison friction** — comparing airlines requires repeated searches at different times, so
   the comparison is not like-for-like.
5. **Hidden cost structure** — baggage, seat, and flexibility rules change the effective fare;
   listed prices are not comparable across carriers.
6. **Post-booking regret** — no record of what was predicted vs. what was available later.

## 1.4 Target users

| User | Need | What we give them |
|---|---|---|
| **Passenger / student traveller (primary)** | "Is this fare fair? Should I wait?" | Estimated fare + interval + trend view + top drivers |
| **Travel agent / corporate travel desk (secondary)** | Fast sanity-check quotes for many routes | Comparison + history + bulk-friendly API |
| **Analyst / evaluator (tertiary)** | Evidence the model is sound | Metrics, calibration, model card, feature importance |
| **Developer / researcher (quaternary)** | Reuse of a documented pipeline | Versioned API, schema, repro instructions |

Out of primary scope as users: airlines (revenue management), OTAs (inventory), regulators.

## 1.5 Objectives

**Primary objective.** Build a reproducible regression pipeline that estimates airfare from route,
airline, travel date, journey duration and booking-window features, and reports MAE, RMSE and R² on
a chronologically held-out test set — with the estimator exposed through an interactive interface.

**Secondary objectives.**

1. Compare ≥ 6 model families (linear baseline → regularised linear → tree ensembles → gradient
   boosting) under one fixed evaluation protocol.
2. Quantify the value of the booking-window feature by ablation (with vs. without `days_left`).
3. Produce model-agnostic and model-specific feature importance (permutation + SHAP) and ship it in
   the UI as an explanation panel.
4. Provide prediction intervals / uncertainty, not just a point estimate.
5. Deliver a versioned, documented REST API and a normalized database for searches, predictions,
   history and alerts.
6. Establish a data-provenance record so the training corpus is auditable and replaceable.

**Explicitly non-objectives for Phase 1:** model training, scraper implementation, frontend build.

## 1.6 Limitations of existing fare-estimation systems

Detail and sources in `02-market-research.md`; summarised:

| Limitation | Consequence for users |
|---|---|
| Predictions are proprietary and unverifiable (no public validation dataset or method) | Users cannot audit accuracy; claims are marketing |
| Directional only ("up"/"down", "buy"/"wait") rather than a fare estimate with an interval | No reference price to compare a specific quote against |
| Coverage and quality vary by market; the largest products are strongest in their home markets | Inconsistent behaviour for Indian domestic routes |
| Hidden fare components (bags, seats, flexibility) | Listed and predicted prices are not like-for-like |
| Closed APIs / licensed data; no academic reuse | Cannot be independently reproduced or extended |
| Price history depth is not disclosed | Contradictory "best time to book" advice across products |

## 1.7 Why regression is the right formulation

- The target `fare_price` is **continuous and ordered**; a numeric error (₹ or $) is the quantity
  users care about. Classification ("cheap/typical/expensive") throws away that magnitude and needs
  arbitrary bin edges.
- MAE/RMSE/R² are directly interpretable in the problem's own units, which is what a hackathon
  evaluation and a user both want.
- The relationship is **monotone-ish and mostly additive in log-fare** (route distance, cabin,
  stops, booking window), which linear/regularised models capture and tree ensembles refine.
- Interval estimation and feature attribution are natural in the regression setting (residual
  quantiles, permutation importance, SHAP).
- Deep learning is not justified: tabular data of this size with a handful of low-cardinality
  categoricals is exactly where gradient-boosted trees dominate, at a fraction of the operational
  cost. Deep models are considered only as a Phase 4 stretch experiment.

## 1.8 Input variables and output

| Group | Variables | Type | Notes |
|---|---|---|---|
| Route | `source_city`, `destination_city`, (later `source_airport`, `destination_airport`) | categorical | city-level in public data; airport-level needs reference data |
| Carrier | `airline`, (later `flight_number`) | categorical | 6 airlines in the reference Kaggle corpus |
| Schedule | `departure_date`, `departure_time`, `arrival_time` | date / time / binned | public corpora are binned into 6 slots |
| Itinerary | `duration`, `stops` | numeric / ordinal | duration in hours; stops ∈ {0,1,2+} |
| Cabin | `class` | categorical | Economy / Business |
| Booking window | `booking_timestamp`, `days_left` | timestamp / integer | **frequently missing — see §1.9 and doc 05** |
| Calendar context | `dow`, `month`, `is_holiday`, `days_to_nearest_holiday` | derived | derived from `departure_date` |
| Output | **`fare_price`** + `lower`, `upper`, `model_version`, `confidence` | numeric + metadata | single adult, one direction, incl. taxes |

## 1.9 Scope

**In scope (Phase 2–3).** Single-direction economy (and business where data supports it) fares for
domestic Indian city pairs covered by the training corpus; point + interval estimate; airline
comparison for a fixed route/date/booking window; trend charts from stored observations; prediction
history; feature-importance explanation; batch prediction endpoint; model card and metrics report.

**Out of scope (documented, deliberate).**

- Live booking, ticketing, payment, PNR management.
- Real-time inventory or availability ("seats left").
- International/multi-city/round-trip pricing logic (round-trip can be a Phase 4 extension).
- Ancillaries pricing (bags, seats, meals) beyond a documented limitation note.
- Personalised dynamic pricing, user profiling, or ad targeting.
- Claims of future price forecasting accuracy beyond the measured test-set error.
- Mobile apps.

## 1.10 Technical challenges and candidate solutions

| # | Challenge | Why it matters | Candidate solution |
|---|---|---|---|
| C1 | **No booking timestamps in the main public corpus** | `days_left` is the headline booking-window feature; without a capture timestamp we cannot validate it against real booking dates | Treat `days_left` as given by the source (it is derived there from capture date − departure date); document the derivation, never invent a timestamp; ablate the feature and report both scores |
| C2 | **Snapshot bias** | The reference corpus is 50 days of scraping in one market; prices are a partial view of a dynamic process | Report corpus period and coverage as a model-card constraint; test temporal generalisation with a time-based holdout; avoid claiming live accuracy |
| C3 | **Legality / ToS of scraping** | Public "free" fare data is often scraped, and scraping violates most OTA ToS | Prefer licensed/official APIs for any live augmentation (Amadeus self-service, Duffel test mode, Travelpayouts) **within their terms**; use Kaggle corpora as static research data with licence recorded; no production scraper |
| C4 | **High-cardinality categoricals** | One-hot route × airline explodes dimensionality | Target/impact encoding fitted inside folds, hashing, or native categorical handling (CatBoost/LightGBM) |
| C5 | **Leakage through time and through target encoding** | Inflated offline metrics that collapse in production | Chronological splits, encoders fitted only on training folds, no `fare_price`-derived features, no post-booking attributes |
| C6 | **Currency and fare-component inconsistency** | Mixing ₹ and $ or pre/post-tax fares invalidates the target | Fix a single currency and tax basis per experiment; record it in the model card; convert only with a documented date-stamped rate |
| C7 | **Class/cabin imbalance** | Business rows are a minority; aggregate metrics hide per-class error | Stratified reporting per cabin and per route tier; weighted metrics where relevant |
| C8 | **Uncertainty communication** | A bare number invites over-trust | Residual-quantile or conformal intervals; explicit "estimate, not a quote" copy; show interval width |
| C9 | **Reproducibility** | Hackathon hand-offs and re-runs must match | Pinned seeds/deps, DVC-style data versioning, saved split indices, model registry |
| C10 | **Cold start for unseen routes/airlines** | Real users ask about pairs absent from training | Explicit fallback: route-group/nearest-hub prior, wider interval, `low_confidence` flag, never silently extrapolate |
| C11 | **Serving latency vs. model complexity** | Interactive UI | Precomputed encoders, single-row inference path, model loaded once at startup, p95 latency budget in NFR-001 |
| C12 | **Evaluation credibility** | Judges will ask "compared to what?" | Mean/median baselines per route, plus a "same route, 7-day median" baseline, reported alongside models |

## 1.11 Unresolved assumptions

1. A corpus with a usable booking-window signal can be obtained and licensed for this use (Kaggle
   reference corpus is the current best candidate; licence must be recorded on acquisition).
2. Domestic Indian routes and the six metros in that corpus are an acceptable scope for the demo.
3. Test-set error measured on a 2022 snapshot is an acceptable proxy for "usefulness" in 2026, with
   the limitation stated in the model card.
4. The demo will run on a single small VM; no GPU is required.
5. Judges accept a documented, static research corpus rather than live GDS data.
