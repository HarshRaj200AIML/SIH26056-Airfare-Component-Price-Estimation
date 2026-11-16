# 03 — Functional Requirements Specification (Task 3)

Conventions: priority uses MoSCoW (**M**ust / **S**hould / **C**ould). "Expected behaviour" describes
observable system behaviour, not implementation. Every requirement has a testable acceptance
criterion. Phase tags: **P2** = Phase 2, **P3** = Phase 3.

---

## FR-001 — Flight search input capture · **M** · P2
**Description.** The system accepts a search consisting of origin, destination, travel date, cabin
class, and (where supported) airline filter and passenger count = 1 adult.
**Expected behaviour.** Inputs are captured in one request, echoed back in the response with
normalised values (upper-case IATA codes, ISO-8601 dates, enum cabin), and persisted as a
`flight_searches` row before any prediction is produced.
**Acceptance criteria.**
1. A valid search returns HTTP 201 with a `search_id` (UUID v4) and the normalised echo.
2. The persisted row contains the exact values returned in the echo.
3. Omitting a required field returns HTTP 422 with a machine-readable field error.
4. Origin == destination is rejected with `VALIDATION_ROUTE_SAME_ENDPOINT`.

## FR-002 — Source/destination selection with resolution · **M** · P2
**Description.** Users select cities/airports by name or code; the system resolves to canonical
entities and rejects unknown ones.
**Expected behaviour.** A lookup endpoint returns up to 10 matches for a ≥ 2-character query, ranked
by prefix match then city name; each match carries IATA code, city, country and airport name.
Unresolvable input yields `RESOURCE_AIRPORT_NOT_FOUND` (HTTP 404), never a silent guess.
**Acceptance criteria.**
1. Query "del" returns Delhi (DEL) within the first 3 results.
2. An unknown code "ZZZ" returns 404 with that error code.
3. Resolution is case- and whitespace-insensitive (" del " → DEL).

## FR-003 — Airline selection and filtering · **S** · P2
**Description.** The user may restrict prediction/comparison to one airline or request all airlines
present for the route.
**Expected behaviour.** The airline list for a route is served from the `airlines` table joined via
`routes`; selecting an unsupported airline for that route returns `VALIDATION_AIRLINE_NOT_ON_ROUTE`
rather than a prediction.
**Acceptance criteria.**
1. `GET /airlines?route=DEL-BOM` returns only carriers known for the route.
2. Requesting a prediction with an off-route airline returns HTTP 422 with that code.
3. Omitting the filter produces predictions for all eligible carriers (FR-008).

## FR-004 — Travel date selection · **M** · P2
**Description.** The user selects a departure date (single direction). The system validates the
plausible booking window.
**Expected behaviour.** Dates must be ≥ the current date and ≤ current date + 365 days.
Past dates → `VALIDATION_DATE_IN_PAST`; beyond horizon → `VALIDATION_DATE_OUT_OF_HORIZON`.
**Acceptance criteria.**
1. Yesterday's date returns HTTP 422 `VALIDATION_DATE_IN_PAST`.
2. Date + 400 days returns HTTP 422 `VALIDATION_DATE_OUT_OF_HORIZON`.
3. The response echoes the date in `YYYY-MM-DD`.

## FR-005 — Journey duration input/derivation · **S** · P2
**Description.** Duration is either derived from the stored route/airline schedule or supplied by
the user (advanced form), in minutes.
**Expected behaviour.** When derived, the response states `duration_source = "schedule"`; when
supplied, `duration_source = "user"`. Supplied duration must be within the route's observed
[min, max] ± 30% band; otherwise `VALIDATION_DURATION_IMPLAUSIBLE` (HTTP 422) with the accepted range
in the error detail.
**Acceptance criteria.**
1. DEL→BOM with duration 5 min is rejected and the message contains the accepted range.
2. Derived duration returns `duration_source="schedule"`.
3. `duration` is always returned in whole minutes.

## FR-006 — Booking-window calculation · **M** · P2
**Description.** The system computes `days_left = date(departure_date) − date(booking_reference_date)`
in whole days, where the booking reference date defaults to the request date (or an explicit
`booking_date` supplied for simulation/history).
**Expected behaviour.** `days_left` is computed server-side and returned; it is never accepted as a
raw client integer. The response includes `booking_reference_date` so the calculation is auditable.
**Acceptance criteria.**
1. Departure in 30 days, booking today ⇒ `days_left == 30`.
2. Sending `days_left` in the body is ignored/rejected; the server value is authoritative.
3. `booking_date` in the future relative to departure returns `VALIDATION_BOOKING_AFTER_DEPARTURE`.
4. A request beyond the model's training range is flagged `extrapolation_risk = true` (see FR-007).

## FR-007 — Fare prediction · **M** · P2
**Description.** Given a validated search, the system returns a fare estimate for the requested
route/airline/cabin/date/duration/booking window.
**Expected behaviour.** Response contains `predicted_fare`, `currency`, `interval_lower`,
`interval_upper`, `model_version`, `confidence` (`high|medium|low`) and `extrapolation_risk`.
Confidence is `low` when the route/airline is unseen in training (cold start) or a key numeric
feature is outside the training support; `low` confidence must widen the interval and never be
suppressed.
**Acceptance criteria.**
1. Point estimate is a positive number with 2 decimals; `lower < predicted < upper`.
2. Unseen route ⇒ HTTP 200 with `confidence="low"` and `extrapolation_risk=true` (not an error).
3. `model_version` matches the active registry entry.
4. Response time within NFR-001 on the reference dataset size.

## FR-008 — Airline comparison · **S** · P2
**Description.** For a fixed route/date/duration/booking window, return one prediction per eligible
airline, sorted ascending by predicted fare.
**Expected behaviour.** Response includes per-airline fare, interval, delta versus the cheapest, and
`cheapest` flag; airlines with `confidence="low"` are included but visually flagged in the API
payload (`low_confidence: true`).
**Acceptance criteria.**
1. ≥ 2 airlines for DEL→BOM returns ≥ 2 entries, sorted ascending.
2. Exactly one entry has `cheapest: true`.
3. Sum of per-airline computation matches N single-prediction calls within 1e-6 (same inputs).
4. The endpoint completes within NFR-002.

## FR-009 — Prediction history · **S** · P2
**Description.** Authenticated users can list their past searches and predictions, newest first,
paginated.
**Expected behaviour.** `GET /predictions/history?limit&cursor` returns items with search inputs,
predicted fare, interval and timestamp; users see only their own rows. Anonymous usage is not stored
against a user.
**Acceptance criteria.**
1. User A cannot retrieve user B's history (HTTP 403 or empty set, never foreign rows).
2. Pagination returns a stable `next_cursor`; page size default 20, max 100.
3. Ordering is strictly descending by `created_at`.
4. Deleting history removes the rows permanently and predictably.

## FR-010 — Fare trend visualisation · **S** · P3
**Description.** The UI plots fare over the booking window (x = `days_left`, y = fare) for a
route/airline, aggregated from stored observations and/or predictions.
**Expected behaviour.** The API returns ordered series points with `n` per bucket and a
`source` field (`observed` | `predicted`); buckets with `n < 3` are marked `insufficient_data` and
rendered as gaps, not interpolated.
**Acceptance criteria.**
1. Series is monotonic in `days_left` (ascending or descending per request param).
2. Buckets with `n < 3` are flagged and contain `n`.
3. Charts render without client-side errors for a route with ≥ 100 observations.
4. Every point is attributable to `observed` or `predicted`.

## FR-011 — Feature-importance explanation · **S** · P2
**Description.** Each prediction is accompanied by the top contributors to that specific estimate.
**Expected behaviour.** Response includes `top_features` (max 5): feature name, human label, signed
contribution in currency units (SHAP-style) or global importance share, and direction
(`increases_fare` | `decreases_fare`). A global importance endpoint serves the model-level ranking.
**Acceptance criteria.**
1. Contributions sum (plus a base value) to the point estimate within 1e-3 for the local explanation.
2. Exactly ≤ 5 features returned, ordered by |contribution| descending.
3. Labels are human-readable (e.g. "Booking window (12 days before departure)").
4. Explanation generation adds ≤ 150 ms to p95 latency (NFR-001).

## FR-012 — Input validation · **M** · P2
**Description.** All endpoints validate types, ranges, enums and cross-field consistency before any
model call.
**Expected behaviour.** Single validation layer (Pydantic models + explicit domain checks); errors are
aggregated per-field, not fail-fast on the first, and never leak stack traces.
**Acceptance criteria.**
1. Five invalid fields in one request ⇒ five field errors in one 422 response.
2. All error bodies follow the envelope in `09-api-specification.md` §9.2.
3. No request reaches model inference with an unvalidated field (verified by an assertion in the
   inference boundary + a service-level test).

## FR-013 — Error handling · **M** · P2
**Description.** Consistent, documented error semantics across API and UI.
**Expected behaviour.** Stable error codes (`VALIDATION_*`, `RESOURCE_*`, `RATE_LIMIT_*`,
`MODEL_*`, `INTERNAL_*`), a `request_id` in every error, and a UI that maps each code to actionable
copy. Model artefacts missing/unloadable ⇒ HTTP 503 `MODEL_UNAVAILABLE`, never a stale guess.
**Acceptance criteria.**
1. Every 4xx/5xx body contains `code`, `message`, `request_id`, optional `details`.
2. Simulated model load failure returns 503 `MODEL_UNAVAILABLE` and the health endpoint reports
   `degraded`.
3. No 5xx path returns a Python traceback or internal path.

## FR-014 — Model and version transparency · **C** · P2
**Description.** The system exposes which model produced an estimate and its headline metrics.
**Expected behaviour.** `GET /models/active` returns `model_id`, `algorithm`, `trained_at`,
`train_period`, `metrics{mae,rmse,r2,mape}`, `feature_list`, `known_limitations[]`.
**Acceptance criteria.**
1. Metrics returned match the saved evaluation report file exactly.
2. Read-only, publicly accessible, cacheable for 60 s.
3. Response contains a non-empty `known_limitations` list once a model is registered.

## FR-015 — Price alerts · **C** · P3
**Description.** Users create rules (route + date window + airline + threshold) evaluated by a
scheduled job against new observations or predictions.
**Expected behaviour.** Alerts support create/list/pause/delete per user, at most 10 active per user;
an alert fires at most once per 24 h per condition, recording `last_triggered_at`. Without a live
price feed, alert evaluation is limited to stored observations and must label itself
`evaluation_source="stored_data"` in the UI.
**Acceptance criteria.**
1. Creating an 11th active alert returns `VALIDATION_ALERT_LIMIT_REACHED` (HTTP 422).
2. Alert rows are scoped to the owner; cross-user access returns 404.
3. A triggered alert records a timestamp and does not re-fire within 24 h.
4. The UI states the evaluation source; no claim of live price monitoring is made.

## FR-016 — User preferences · **C** · P3
**Description.** Persist per-user defaults: preferred currency, cabin, home airport, unit system,
explanation verbosity.
**Expected behaviour.** Preferences are applied as defaults when omitted from a search; unknown keys
are rejected; currency changes relabel output but never silently convert amounts without a stated rate.
**Acceptance criteria.**
1. Missing preference fields fall back to documented system defaults.
2. `PUT` with an unsupported currency returns HTTP 422.
3. Changing currency returns `conversion_rate` and `conversion_date` or `conversion_rate=null` when no
   conversion was applied.

## FR-017 — Fare analytics aggregates · **S** · P3
**Description.** Route-level analytics: median/P25/P75 fare by `days_left` bucket, by airline, by
departure slot, by month, plus observation counts.
**Expected behaviour.** Aggregates are computed server-side from stored data, always return `n`, and
refuse to emit a bucket with `n < 3` (returns the bucket with `suppressed: true` and no statistic).
**Acceptance criteria.**
1. Every aggregate carries `n` and `suppressed`.
2. Requesting a route with no data returns HTTP 200 with an empty series and `coverage="none"`.
3. Percentiles are computed with an explicitly documented method (linear interpolation).

## FR-018 — Prediction outcome feedback · **C** · P3
**Description.** Users can report the fare they actually observed for a predicted itinerary, enabling
error monitoring and later retraining.
**Expected behaviour.** Feedback stores `prediction_id`, `observed_fare`, `observed_at`, optional
note; it never overwrites the original prediction; invalid/duplicate submissions are rejected.
**Acceptance criteria.**
1. Feedback creates an immutable row linked to the prediction.
2. Submitting feedback twice for the same prediction returns `VALIDATION_FEEDBACK_DUPLICATE`.
3. An aggregate job can compute MAE over feedback rows without joining training data.

---

## Requirement traceability (requirement → objective)

| Requirement | Primary objective served |
|---|---|
| FR-001…FR-006 | Input contract for the regression pipeline (route, airline, date, duration, booking window) |
| FR-007, FR-008 | "Interactive airfare estimator" + airline comparison |
| FR-011, FR-014 | "Feature importance analysis" + model transparency |
| FR-009, FR-010, FR-017 | History and trend analytics (decision support) |
| FR-012, FR-013 | Production robustness |
| FR-018 | Evaluation loop (MAE/RMSE over real observations) |

## Deliberate omissions

No booking/ticketing, no payments, no seat maps, no multi-city, no passenger management, no social
features, no notifications beyond FR-015's stored-data alerts. These are out of scope by design
rather than unfinished.
