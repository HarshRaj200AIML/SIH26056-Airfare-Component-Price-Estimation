# 14 — Frontend Implementation

## Files

- `frontend/src/pages/ModelEvaluationPage.tsx` — lazy dashboard page.
- `frontend/src/pages/ModelEvaluationPage.test.tsx` — 10 tests.
- `frontend/src/lib/api/types.ts` — typed evaluation contracts.
- `frontend/src/lib/api/endpoints.ts` — nine GET wrappers.
- `frontend/src/App.tsx` — lazy `/model-evaluation` route.
- `frontend/src/components/layout/Sidebar.tsx` — navigation entry.
- `frontend/src/tests/server.ts` — MSW handlers for all nine endpoints.
- `frontend/src/tests/fixturesPhase21.ts` — test doubles generated from real Phase 20 evidence.
- `frontend/src/components/layout/AppShell.test.tsx` — updated nav count and new link assertion.

## Dashboard sections

1. **Experiment snapshot** — active model, original test MAE, R², candidate count, best aggregate test candidate, approval status.
2. **Model selection explanation** — four guards, per-candidate evidence, ineligibility, HGB caveats.
3. **Metric comparison** — five Recharts bar charts: test MAE, test RMSE, test R², CV MAE, validation MAE.
4. **Five-model table** — sortable columns for CV/validation/test metrics and status.
5. **Route analysis** — search, sort, order, pagination, difference colour and better model; Hyderabad–Bangalore highlighted.
6. **Airline analysis** — search/sort/pagination and small-sample warning support.
7. **Cabin analysis** — Business/Economy rows, Economy regression warning, segment regression visible.
8. **Residual analysis** — P90/P99 percentile chart, actual-price-decile chart, weak-segment table, two explicit unavailable cards.
9. **Experiment history** — recorded configurations, timing, artifact size, latency, result.
10. **Dataset and limitations** — facts, fingerprint, limitations list, provenance labels.

## Interaction and states

- `useAsync` provides abortable requests and real loading states; no fake timers or placeholder metrics.
- Overview error renders `ErrorState`; section errors are compact and retryable.
- Route/airline empty search results render `EmptyState` with an explanation.
- Tables scroll horizontally on narrow screens instead of forcing document overflow.
- Charts have `role="img"`, descriptive `aria-label` summaries and adjacent tables.
- Status badges include text (`Active · approved`, `Experimental · not approved`), not just colour.
- INR formatting uses the project’s `Intl.NumberFormat('en-IN')` helpers; R² uses six decimals.

## Visual evidence

- `artifacts/phase_21/dashboard_desktop_1440.png` — desktop viewport.
- `artifacts/phase_21/dashboard_mobile_390.png` — mobile viewport.
- `artifacts/phase_21/e2e_model_evaluation.png` — full-page Playwright screenshot captured in the real E2E journey.

The dashboard chunk built at **55.81 kB / 13.78 kB gzip** (`ModelEvaluationPage-*.js`), separate from the main bundle.

## Responsive verification

Playwright responsive suite includes `/model-evaluation` in its tablet-route list and passed at 834×1112. The mobile drawer/navigation test also passed at 390×844; the dashboard journey ran at 1440×900. No horizontal document overflow was measured on the dashboard.

## Backend API contract used

The frontend requests:

- `/overview`, `/models`, `/comparison`, `/residuals`, `/experiments`, `/limitations` once each.
- `/routes` with candidate, search, sort, order, limit=8, offset.
- `/airlines` with candidate, search, sort, order, limit=8, offset.
- `/cabins` with candidate.

Candidate default is `hist_gradient_boosting`; a selector lets the user compare the route/airline/cabin sections with any of the four experimental candidates. The selector never changes the active model.
