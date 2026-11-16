# SIH Final Presentation — Speaker Notes

Pair with `sih_presentation_outline.md`. Bracketed numbers are elapsed time targets. Numbers in
**bold** are the defensible facts; everything else is framing.

---

## Slide 1 — Title (0:00–0:25)

> "We built SIH26056: an airfare estimation system. It takes seven trip features and returns a fare
> estimate, a statistically calibrated uncertainty band, and an explanation of which inputs drove the
> result. It is a historical-pattern estimator — it does not show live ticket prices, and we will be
> explicit about that throughout."

**Tip:** state the limitation on slide 1. It buys credibility for every later number.

## Slide 2 — Problem (0:25–0:55)

> "Domestic fares vary enormously with route, carrier, cabin, number of stops, journey duration, and how
> early you book. A traveller has no transparent way to know what a route should cost. The problem
> statement asks us to estimate the fare from available trip features."

## Slide 3 — Why it is hard (0:55–1:20)

> "Two constraints shaped the whole design. First, the public dataset we could legitimately use has **no
> departure date and no booking timestamp**. So seasonality and weekday effects are unlearnable — and we
> will not claim future-date accuracy. Second, fares are heavy-tailed: a single average is meaningless.
> Any estimate without an uncertainty statement would be misleading."

**Judge bait:** "Why didn't you use dates?" → answer with Slide 3 and the data inventory (12 columns, no
date field, 300,153 rows).

## Slide 4 — Solution (1:20–1:55)

> "So the product is three things at once: a Random Forest that estimates the fare; conformal prediction
> that gives a calibrated interval; and SHAP that explains each individual estimate. Plus a single
> auditable history of every estimate the service makes."

## Slide 5 — Architecture (1:55–2:30)

> "React frontend, same-origin `/api` proxy, FastAPI with two workers, PostgreSQL. The model artefact is
> version-pinned, and the service refuses to serve a mismatched model. Every request carries an id that
> appears in structured logs and in every error response. If the database goes down, predictions
> continue and we mark them as not persisted — we tested that failure path deliberately."

## Slide 6 — Dataset (2:30–3:05)

> "300,153 rows by 12 columns, CC0 licensed, hash-verified on download. Zero missing cells, zero exact
> duplicates. We engineered 42 columns and kept 20 model features; the split is group-disjoint —
> 210,116 train, 45,004 validation, 45,033 test — so whole itineraries never leak across splits."

## Slide 7 — Features (3:05–3:40)

> "The booking window is the most interesting feature. Within the same itinerary, fares rise as departure
> approaches — median Spearman correlation minus 0.55, negative in 224 of 235 groups. It adds about
> 0.07 R² beyond route/cabin/airline/duration cell means. That is real signal, and it is the only
> time-related signal the data supports."

## Slide 8 — Model comparison (3:40–4:20)

> "We compared eleven candidates on validation MAE: linear baselines, gradient boosting, XGBoost,
> LightGBM, CatBoost, Extra Trees, and Random Forests. Random Forest won on validation MAE and we only
> looked at test once, for reporting. LightGBM was competitive — it is a legitimate choice — but it was
> second on our selection metric."

**Do not** claim LightGBM was rejected for a dramatic reason. It was second on validation MAE.

## Slide 9 — Evaluation (4:20–5:00)

> "On 45,033 held-out rows: MAE **₹2,613**, RMSE **₹4,739**, R² **0.9531**, median absolute percentage
> error **11.8 %**. Mean bias is plus **₹298**, so on average we slightly over-estimate. The worst
> systematic case is Hyderabad–Bangalore in Business class — we report it rather than hide it."

## Slide 10 — Explainability + intervals (5:00–5:50)

> "For every prediction we return SHAP contributions per feature, and we verify that baseline plus the
> contributions reconstruct the estimate exactly — the tolerance in our tests is five paise. The interval
> is split conformal, Mondrian-calibrated per cabin: 80 % nominal gives **81.92 %** measured coverage.
> Business intervals are wide — roughly eleven thousand rupees half-width — because Business fares are
> genuinely more variable. The UI shows that instead of pretending precision."

## Slide 11 — Demo (5:50–7:20)

Follow `sih_demo_script.md` exactly. Expected fare for the primary input: **₹3,390.58** with
**₹1,519 – ₹5,262**. If the network fails, switch to the saved screenshots immediately and narrate.

## Slide 12 — Engineering quality (7:20–8:20)

> "262 automated tests in the QA phase, 114 backend tests after Phase 7, 41 of 41 API contract checks,
> five browser journeys, PostgreSQL verified against a real server 16.2 with migrations, constraints and
> concurrency. Prediction p50 is **35 ms**; at 50 concurrent users we sustain **72 requests per second
> with zero errors**, CPU-saturated on one core — which tells us exactly how to scale. Accessibility:
> axe found 109 contrast defects, we fixed them and now get zero violations."

## Slide 13 — Limitations + close (8:20–9:40)

> "To be unambiguous: this is decision support, not a booking engine. It estimates from historical data,
> it cannot see departure dates, and it has route-level weaknesses we documented. What we have built is a
> system that is accurate enough to be useful, honest about its error, explainable per prediction, and
> verified end to end. Next steps are a live fare feed behind the same API contract, per-user accounts,
> and chronological retraining once dated data exists."

---

## Delivery notes

- Keep one hand on the keyboard for the demo; do not read slides.
- Whoever did not speak on a topic answers questions on it — judges notice depth distribution.
- Hold the limitation slide until last; do not pre-apologise in earlier slides.
- If a number is challenged, quote the artefact: `models/phase3/model_metrics.json`,
  `docs/phase_6/evidence/api_contract_results.json`, `docs/phase_6/evidence/load/summary.csv`.

## Likely judge questions (short answers; full set in `sih_viva_questions.md`)

| Question | 20-second answer |
|---|---|
| Why Random Forest? | Best validation MAE over 11 candidates, robust to mixed feature scales, cheap to serve at 35 ms p50. |
| What is MAE here? | Mean absolute error on 45,033 held-out rows: ₹2,613.28 — average rupee miss. |
| Is R² 0.95 believable? | It reflects the dataset (fares vary mostly with route/cabin/airline/duration); the honest stress test is the p90 error and the weak-route analysis. |
| What does the interval mean? | Model-error bounds from conformal calibration at 80 % nominal; measured coverage 81.92 % — not a fare guarantee. |
| Live prices? | No. We never claim live fares; the data is a single historical collection window. |
| How does it scale? | Measured saturation of one core at 72 req/s; add workers/replicas and move rate limiting out of process. |
| Security? | Allowlisted CORS, request caps, shared-key auth on history with constant-time compare, no secrets in the bundle; per-user auth is the next step. |
