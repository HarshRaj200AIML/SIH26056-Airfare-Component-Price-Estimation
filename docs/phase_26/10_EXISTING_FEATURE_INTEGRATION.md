# 10 — Existing-feature integration

## What changed

One additive component on the existing results page:
`frontend/src/components/results/HistoricalContextPanel.tsx`, rendered from `ResultsPage.tsx` when a
stored prediction exists.

It shows:

- the route's recorded median, P25–P75 and observation count, with the Phase 25 LOW warning when the
  route is weak (e.g. Hyderabad–Bangalore);
- the recorded median for the prediction's `days_left` bucket in the predicted cabin, with its
  sample count and quartiles;
- one explanatory sentence on why the model estimate and the aggregate median differ (the model
  conditions on airline, duration, stops, departure slot and booking window; the median pools every
  recorded itinerary on the route);
- a reminder that `days_left` is a booking window, so no seasonal or future movement is implied.

Properties:

- read-only; it calls `/routes/{source}/{destination}` and `/booking-windows?cabin=…`;
- renders **nothing** when the evidence is missing, the route is unrecorded, or either request fails
  — the results page cannot degrade because of Phase 26;
- does not alter the estimate, the served interval, warnings, persistence or any existing field;
- swallowed errors are visible in the existing error-handling conventions of the app (no fake
  fallback numbers).

## What deliberately did not change

| Feature | Decision | Reason |
|---------|----------|--------|
| Buy vs Wait advisor | Unchanged | Its recommendation depends on the estimate and interval. Cross-sectional booking-window differences cannot support "wait and the fare will fall", and Phase 26 has no validated temporal evidence. |
| Fare calendar | Unchanged | It already compares `days_left` values with model estimates. Converting `days_left` into calendar dates would fabricate dates. |
| Smart price alerts | Unchanged | Alerts must not be derived from an unvalidated experimental forecast; existing model-estimate and observed-fare semantics are preserved. |
| Prediction endpoint | Unchanged | No new field, no changed interval, no changed model. |
| Route reliability page | Unchanged | Phase 26 reads its evidence; it does not write or recompute it. |

No Phase 26 forecast is used anywhere a recommendation or an alert is produced. This is enforced by
construction: the API serves only descriptive evidence, and `models/phase26/` is never loaded by the
service layer.

## Backward compatibility evidence

- The full backend suite, including all Phase 1–25 API tests, passes (see `12_TEST_RESULTS.md`).
- `test_prediction_endpoint_unchanged_by_phase26` asserts the prediction response still returns a
  positive estimate bounded by its interval.
- The results-page tests pass unchanged; the new panel is absent when the evidence fixture does not
  answer, which is the default for unrelated fixtures.
- The sidebar test was updated from 18 to 19 links and asserts the new route; no other navigation
  behaviour changed.

Continue with `11_DATA_QUALITY_AND_PERFORMANCE.md`.
