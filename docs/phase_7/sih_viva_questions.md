# SIH Viva Preparation — 34 Questions with Answers

Answers are written to match the implementation, not a textbook. Where something was not measured, the
answer says so — that is the strongest possible answer under cross-examination.

---

## A. Problem and framing

**1. Why this problem?**
Airfare estimation is a constrained regression problem with real uncertainty: public data lacks
departure dates, fares are heavy-tailed, and users need to know how wrong an estimate might be. A system
that returns an estimate + calibrated band + explanation is genuinely useful and honest. SIH26056 asks
exactly for this component.

**2. What exactly does your system output?**
A point estimate in INR, an 80 % conformal interval, per-feature SHAP contributions with an additivity
check, model version, applied defaults, warnings, and a `request_id`. Store it in history if persistence
is enabled.

**3. Is this a live fare engine?**
No, explicitly not. It estimates from historical patterns and shows no airline availability or live
price. The UI states this and there is no live data source integrated.

**4. Why not predict a future date?**
The corpus has no departure date and no booking timestamp, so any date-based feature would be fabricated.
`days_left` (1–49) is the only time-related signal the data supports, and there is no chronological
backtest, so no future-date accuracy is claimed.

**5. What is the business/impact framing?**
Decision support and transparency: a traveller or planner can see what a route "should" cost and how
confident the model is. We claim no revenue, adoption or partnership figures because none exist.

## B. Data

**6. Which dataset, and is it legal to use?**
Kaggle *Flight Price Prediction* by Shubham Bathwal, CC0 (public domain). Provenance, mirror list and
SHA-256 (`c27377aa…`) are committed in `docs/dataset_acquisition.md`; the raw file hash is verified on
every pipeline run.

**7. How many rows and columns, and what is the target?**
300,153 rows × 12 columns; 42 engineered columns with a 20-feature model allowlist; target is `price`
(INR).

**8. How did you prevent train/test leakage?**
Group-disjoint split by itinerary: whole route×airline×cabin×duration groups land in one split only —
210,116 / 45,004 / 45,033. Leakage audit tests assert no group overlap and that no target-derived column
is in the feature allowlist (`tests/test_leakage.py`, 116 lines).

**9. What is the data quality score and why is it not higher?**
65/100 (grade C). Not because of dirty data (0 missing cells, 0 duplicates) but because of two structural
gaps: no departure date and no booking timestamp, which cap what can be modelled.

**10. How does `days_left` behave?**
Fares rise as departure approaches: within-itinerary Spearman ρ median −0.5507, negative in 224 of 235
groups, and incremental R² ≈ 0.071 over route×cabin×airline×duration cell means.

## C. Modelling

**11. Why regression rather than classification?**
Fare is a continuous, ordered quantity; binning it would throw away information and make MAE-style
evaluation meaningless.

**12. Why Random Forest?**
It won on **validation** MAE across 11 candidates, handles mixed numeric/categorical encodings without
careful scaling, is robust to outliers in features, and serves in ~35 ms p50 per prediction from a
single process.

**13. Why not LightGBM?**
It was competitive — second on validation MAE — and would be a legitimate production choice (smaller,
faster). Random Forest was selected on the pre-declared metric; we did not switch after seeing test
results. The comparison table and per-candidate scorecards are committed.

**14. Why not a neural network?**
With 20 tabular features and 210k training rows, tree ensembles are the right bias/variance trade-off;
a NN adds tuning and calibration cost for no expected MAE gain. We did not test one, and we say that.

**15. How did you tune the model?**
Candidate selection on validation MAE, then hyperparameters chosen within the winning family; the test
split was used once, for reporting. No test-set iteration.

**16. What is MAE and why report it?**
Mean absolute error: average rupee miss on held-out rows — **₹2,613.28**. It is in the same unit as the
target and directly interpretable by a user.

**17. What is R² and why is 0.9531 not "95 % accurate"?**
R² is the fraction of variance explained (**0.9531**). "95 % accurate" is a meaningless phrase for a
continuous target; the honest metric is MAE/p90 error. We never say "95 % accurate".

**18. What is MDAPE and what does 11.77 % mean?**
Median absolute percentage error: half of the predictions are within ~11.8 % of the true fare, half are
further off. Median is used because percentage errors blow up on cheap fares.

**19. What about bias?**
Mean error is **+₹297.78**, i.e. slight systematic over-estimation. It is reported in the model card, not
hidden.

**20. Where is the model weakest?**
Hyderabad–Bangalore in Business class (documented weak route), and Business class generally: its
conformal half-width is ₹9,971.65 with 78.39 % measured coverage, versus Economy's ₹1,871.15 / 83.42 %.

## D. Explainability and uncertainty

**21. What is SHAP and how do you compute it?**
Shapley additive explanations: per-feature contribution to the deviation from a baseline prediction,
computed with `shap.TreeExplainer` on the served Random Forest. We verify
`baseline + Σ contributions ≈ prediction` (tolerance ≤ ₹0.05) on every served explanation.

**22. Are SHAP values causal?**
No. They describe how the model uses features, not what would happen if an airline changed its price.
The UI states this.

**23. What is a conformal prediction interval?**
A distribution-free procedure: calibrate the distribution of absolute residuals on held-out data, then
form `estimate ± q` per confidence level. Coverage is empirical, not guaranteed for every input.

**24. What does "Mondrian by cabin" mean?**
Calibration is performed separately per cabin class, so Economy and Business get different interval
widths — necessary because Business fares are far more variable.

**25. What does the interval actually mean to a user?**
"Under the calibration data, ~80 % of true fares fell within a band of this width around the estimate;
on our test split the measured rate was 81.92 %." It is a model-error band, **not** a price guarantee.

**26. Why is the displayed fare different from an airline's site?**
Different data, different time window, no availability/booking-class effects, and the model outputs a
historical estimate. The product never claims live parity.

## E. Engineering

**27. Why FastAPI?**
Typed Pydantic v2 schemas generate an OpenAPI contract (12 paths) that we test 41 times; async middleware
for request ids/limits; trivial to containerise; the same Python environment loads the sklearn artefact.

**28. Why React + TypeScript?**
Seven routes with real API state, typed DTOs, fast iteration with Vite, and an accessible component
layer we could test with Vitest (42 tests) and audit with axe (0 violations after fixes).

**29. How are predictions stored?**
`prediction_history` in PostgreSQL 16 — typed columns (`numeric(12,2)` fare, `timestamptz created_at`),
unique `request_id`, CHECK constraints, 4 indexes, Alembic-managed (`0001`). Persistence is best-effort:
if the DB is down the API still returns a fare with `persisted:false`.

**30. How is latency measured?**
Server-side `duration_ms` middleware logging plus load tests with Locust: p50 **35 ms**, p95 ≈ 50 ms for
`/predict`; `/predict/explain` ≈ 140 ms. At 50 users we sustained **72 req/s** with 0 errors, saturating
one core (CPU-bound inference), which is why scaling starts with workers, not with the database.

**31. How are errors handled?**
A stable envelope with a machine-readable `code` and a `request_id`: `VALIDATION_ERROR`,
`UNKNOWN_CATEGORY`, `OUT_OF_SUPPORT`, `PAYLOAD_TOO_LARGE`, `MODEL_UNAVAILABLE`, `DATABASE_UNAVAILABLE`,
`RATE_LIMITED`, `UNAUTHORIZED`, `NOT_FOUND`. No stack traces or DSNs ever reach a client — asserted in
the contract suite.

**32. How is the system secured?**
Allowlisted CORS, request-size cap, input allowlists validated against the model's own schema, SQLAlchemy
bound parameters (no string SQL), shared API key on history compared with `secrets.compare_digest`,
non-root container spec, no secrets in the repo or bundle, `npm audit` clean. Open items: no per-user
auth (single history namespace), in-process rate limiting, no CSP/security headers yet.

**33. What happens if the database or model is unavailable?**
Database down: `/health` degraded, `/ready` 503, predictions still 200 with `persisted:false`, history
503. Model missing: `/ready` 503 and `/predict` 503 `MODEL_UNAVAILABLE`. Both verified against real
misconfigured processes, not mocks.

**34. How would you scale to 10× traffic?**
1) run `--workers` up to core count (each worker loads its own ~350 MiB model), 2) add replicas behind a
load balancer, 3) move rate limiting to Redis/edge (it is per-process today), 4) cache explanations by
input tuple, 5) only then consider a separate inference service or a lighter model (LightGBM) for
throughput.

---

## Difficult follow-ups (and honest responses)

**"Your R² is high — did you leak?"**
No: group-disjoint split, leakage tests, and the test split was used once. The high R² reflects that
route/cabin/airline/duration explain most fare variance in this dataset. The honest stress signals are
p90 absolute error ₹7,186 and the weak-route analysis.

**"Show me a prediction where you are wrong."**
Hyderabad–Bangalore Business is the documented weak case; Business intervals are wide (half-width
₹9,971.65) with 78.39 % coverage — slightly below the 80 % target. We surface the width rather than
pretending it is precise.

**"Why should we trust your interval coverage?"**
Because it is measured, not assumed: 81.92 % empirical coverage on 45,033 held-out rows at 80 % nominal.
It is a calibration claim on that distribution, not a guarantee per input.

**"What did you not test?"**
Container runtime (no Docker daemon here), Firefox/WebKit (browser libraries missing), a public cloud
deployment (no provider credentials), point-in-time database recovery (no WAL archiving), and
cross-tenant authorization (no user accounts exist). All are listed in the Phase 6/7 reports.

**"What would you do with two more weeks?"**
Per-user authentication and history ownership, Redis rate limiting + multi-replica deploy, chronological
retraining with dated data, and a live-fare adapter behind the existing `/predict` contract.
