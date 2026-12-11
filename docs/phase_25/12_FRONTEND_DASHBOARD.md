# Phase 25 — Frontend Route Reliability Dashboard

Route: `/route-reliability` (`frontend/src/pages/RouteReliabilityPage.tsx`), sidebar entry
between "Model research" and "Route optimizer" (NAV 17 → 18 entries).

## Sections

| Section | Content |
| --- | --- |
| Header | "PHASE 25 · RELIABILITY", what the numbers mean, "categories are not probabilities" |
| Active-model banner | model name/version, SHA-256 prefix, evidence version, "active model unchanged" |
| Overview cards | routes evaluated (30), limited evidence (0), weak routes (4), calibration status (validated) with hint "80 % widths · measured coverage on the test split" |
| Global evaluation | MAE ₹2,613, RMSE ₹4,739, rows 45,033, interval coverage 81.92 % |
| Calibration table | per cabin × 80/90/95 %: half-width, measured coverage, coverage n; footnote that an interval is model error, not a guaranteed fare range |
| Route comparison | search + sort (highest MAE / most observations / interval coverage), table of route, n, MAE, RMSE, bias, coverage, category; rows selectable |
| Route details | selected route: error profile, per-cabin and per-airline breakdown, evidence sufficiency, calibration status, weakness warnings |
| How the category is decided | the documented rules and thresholds, and an explicit "no score is a probability" statement |
| OOD checks | vocabularies, 176 route-airline pairs (4 rare), duration 80–1,715 min, days_left 2–49, and the statement that input OOD is not fare-anomaly detection |
| Hyderabad–Bangalore Business | dedicated weakness disclosure with measured figures |
| Weak segments | the four weak routes with n, MAE, bias |

## States

- **Loading** — skeleton/spinner via `useAsync`.
- **Empty** — "Select a route in the comparison table to inspect its evidence."
- **Error** — retryable card when the evidence API is unavailable.
- **Calibration unavailable** — explicit sentence, no width shown.

## Accessibility

- Real `<table>` elements with `<caption>`, `<th scope>` and row/column headers.
- Route selection is a `<button>` per row with an accessible name ("Show details for …").
- Search and sort are labelled controls; labels are visible text, not placeholders.
- Tables live in horizontal scroll containers so mobile keeps semantics instead of clipping.
- No colour-only encoding: the category appears as text inside its badge.

## Prediction page integration

`frontend/src/components/results/ReliabilityPanel.tsx` renders below the interval card on
`/results` when `prediction.reliability !== null`:

- heading + category badge,
- the measured explanation sentence,
- empirical interval block with nominal level, half-width, coverage and the "not a guarantee"
  note,
- segment evidence line (dimension, key, n, MAE, bias),
- fallback outcome and OOD warning (when present),
- a route-level warning when the selected slice is more favourable than its parent route
  (`route_context.weak`, added in Phase 25.1),
- evidence version footer.

The interval shown in the panel is the interval the predictor served (same bounds as the estimate
card), labelled `served-phase3-conformal`; it is not recomputed locally (Phase 25.1).

If the backend returns `reliability: null` (evidence unavailable), the panel is not rendered and
the results page behaves exactly as in Phase 24.

## Verification (browser, this machine)

| Check | Result |
| --- | --- |
| Desktop 1440×900 | renders; 3 tables; no horizontal overflow (`scrollWidth − clientWidth = 0`) |
| Mobile 390×844 | no page overflow; all 5 tables scroll horizontally inside their containers |
| Console | no errors (only Vite HMR/info messages) |
| Overview values match API | 30 / 0 / 4 / validated, coverage 81.92 %, widths ₹1,871 / ₹9,970 |
| Route selection | Hyderabad-Bangalore row selected; details card loads the route's profile |
| HB disclosure | "Hyderabad–Bangalore Business", n = 979, MAE ₹15,057.34, bias +₹14,906.73, 98.0 % over-predicted, coverage 7.76 % |
| No probability language | page text contains "are not probabilities"; no confidence percentage |
| Prediction page | benchmark prediction returned ₹3,344.89, interval ₹1,473.74–₹5,216.04, panel shows HIGH, 360 observations, MAE ₹739.89, bias ₹164, evidence version `phase25-v1.0.0` |

Screenshots: `artifacts/phase_25/evidence/frontend/route_reliability_desktop_1440.png`,
`route_reliability_mobile_390.png`, `route_reliability_detail_1440.png`,
`prediction_reliability_panel.png`.

Note: an earlier mobile capture showed a 64 px page overflow caused by the search/sort toolbar;
the toolbar now stacks on small screens (`flex-col … sm:flex-row`) and the re-measured overflow
is 0.
