# Phase 11 — Smart Fare Calendar (documented retrospectively)

Status: **COMPLETE WITH LIMITATIONS** — implemented and tested before Phases 12–16; this document
describes the code as it exists in the workspace (it documents, it does not change behaviour).

Documented from source on 2026-11-24:

* `backend/app/schemas/fare_calendar.py` (contract, 220 lines)
* `backend/app/services/fare_calendar_service.py` (327 lines)
* `backend/app/api/routes/fare_calendar.py` (endpoint)
* `backend/tests/test_phase11_fare_calendar.py` (18 tests, 329 lines)
* `frontend/src/pages/FareCalendarPage.tsx` (549 lines)

## 1. Question it answers

> For one itinerary, how does the model's fare estimate change across booking windows (1–49 days before
> departure), and is the difference between windows larger than the model's own error band?

It varies exactly one model input — `days_left` — and calls the same served Phase 3 model for every
window. There is no second model, no duplicated feature engineering, and no internal HTTP hop: the only
entry point to the artefact is `ModelService`.

## 2. What it explicitly is not

The service docstring and the response contract encode the limits:

* No departure date is invented — the corpus has no date column, only "days before departure".
* `axis` is the literal `"days_left"` and `date_effects_available` is the literal `false`; a UI cannot
  drop either field without breaking its own types.
* No weekday, month, season, holiday or festival effect is claimed.
* No fare-drop probability is produced, and the lowest window is never called "the best day to book".
* Wide intervals are never hidden or smoothed: every window keeps its own conformal band.

## 3. API

```
POST /api/v1/fare-calendar
Content-Type: application/json
```

Request = `PredictionRequest` fields (`airline`, `source_city`, `destination_city`, `duration`, `stops`,
`cabin`, optional slots) **plus** an optional `days_left` **list**:

| Field | Type | Constraint |
| --- | --- | --- |
| `days_left` | int[] | 1–49 each, unique, ≤ 31 windows, sorted on input; omitted → `(1, 7, 14, 21, 28, 35, 42, 49)` |

Example:

```json
{
  "airline": "IndiGo",
  "source_city": "Delhi",
  "destination_city": "Mumbai",
  "duration": 2.17,
  "stops": "zero",
  "cabin": "Economy",
  "days_left": [1, 7, 14, 21, 28]
}
```

Response fields (contract):

* `axis: "days_left"`, `date_effects_available: false`, `basis: "scenario"`, `currency: "INR"`
* `itinerary` (resolved inputs the model received), `supported_days_left: {min: 1, max: 49}`
* `windows[]`: `days_left`, `estimated_fare`, `lower_bound`, `upper_bound`,
  `interval_nominal_coverage`, `interval_empirical_coverage_pct`, `confidence`
  (`low|medium|high|unknown`), `rank`, `label` (`lowest|highest|typical|only`), `is_lowest`,
  `is_highest`, `difference_from_lowest_inr`, `difference_from_lowest_pct`,
  `overlaps_lowest_interval`
* `summary`: `lowest`, `highest`, `windows_compared`, `span_inr`, `span_pct`, `meaningful_difference`,
  `indistinguishable_from_lowest[]`, `ranking_method`, `comparison_note`
* `comparison_point` (lowest window in the shared `FareEstimate` shape), `model`, `methodology`,
  `limitations[]`, `provenance` (`source: "model_estimate"`, `observed: false`, model version,
  confidence, generated_at, limitations), `created_at`, `request_id`

Errors: `422` (unknown airline/route, duration outside support, `days_left` outside 1–49, duplicates,
more than 31 windows, source == destination), `429` (rate limit), `503` (model unavailable).

## 4. Method (as implemented)

1. Validate the request against the trained catalogue; build one window per `days_left`.
2. Call `ModelService.predict` once per window, passing the identical itinerary.
3. Rank windows by ascending estimate, ties broken by **smaller** `days_left`; stamp `rank`, `label`,
   `difference_from_lowest_*` and `overlaps_lowest_interval`.
4. Confidence tiers are shared with the Phase 10 advisor, so the two features cannot disagree:
   relative half-width = `(upper − lower) / 2 / estimate`; `≤ 0.15` high, `≤ 0.30` medium, else low.
5. `meaningful_difference` is true **only** when no other window's interval overlaps the lowest
   window's interval **and** the span is at least `5 %` of the lowest estimate — otherwise the summary
   says the ranking is inside model error.
6. Persistence: the endpoint does **not** write `prediction_history` (asserted by a test), so browsing
   the calendar cannot pollute prediction history.

## 5. Frontend

`/fare-calendar` (`FareCalendarPage.tsx`):

* form: airline, cabin, origin, destination, duration, stops and a booking-window selection
* result card: headline estimate + interval for the lowest window, and a caption stating
  `axis · date effects not available`
* chart: model estimate with its per-window band across `days_left` (accessible `aria-label` describes
  the range; SVG drawn without a charting dependency)
* wide-interval warning: counts windows whose band is wide and says so rather than hiding them
* a permanent "What this is not" panel and the API's `limitations[]` rendered as a list
* skeletons while loading, `Alert` for catalogue/API failures, empty state before the first run

## 6. Test evidence (existing suite, re-run 2026-11-24)

`backend/tests/test_phase11_fare_calendar.py` — **18 tests**:

* pure ranking: ascending order, tie-break, single window labelled `only`, overlapping intervals →
  indistinguishable, wide intervals never suppressed, disjoint+large span → meaningful,
  disjoint+tiny span → not meaningful, confidence thresholds match the advisor, default windows inside
  model support;
* service: one `ModelService` call per window with values passed through untouched, default windows
  flagged as a scenario, **every window equals `/predict` exactly**, re-ordering into rank keeps each
  window's own fare, single window allowed, invalid windows rejected (parametrised), unknown category
  rejected, identical cities rejected, no `prediction_history` write, model unavailable → `503`;
* frontend: `frontend/src/pages/FareCalendarPage.test.tsx` renders the scenario, the interval caption and
  the limitation panel.

## 7. Limitations

1. Estimates are historical-pattern model outputs, not live quotations and not a forecast of future
   prices.
2. The corpus has no departure date/booking timestamp, so the axis is only days-before-departure
   (`date_effects_available: false`).
3. Only `days_left` differs between windows; every other feature is identical, so all differences come
   from that one feature.
4. Bounds are split-conformal 80 % nominal bands measured on the Phase 3 test split, not guaranteed
   fare ranges.
5. The lowest window is the lowest *model estimate* among the compared windows — not a guarantee that
   booking then is cheapest.
6. Booking windows outside 1–49 days are rejected rather than extrapolated.
7. The known weak segment (Hyderabad–Bangalore Business) applies to every window of that itinerary.
