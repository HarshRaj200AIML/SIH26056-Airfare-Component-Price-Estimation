# Phase 17 — Frontend Engineering & UX Reliability Report

## Scope

React 19 + TypeScript (strict) + Vite SPA in `frontend/`: route structure, component architecture, API
client, auth handling, error boundaries, loading states, form validation, state management, duplicate
requests, accessibility, responsiveness, performance, memory leaks, navigation and data formatting.

## Baseline

64 unit tests passing, `tsc -b --noEmit` clean, production build OK, 14 Playwright E2E passing. Dev
server `127.0.0.1:5175`, API proxy to `127.0.0.1:8011`.

## Structure reviewed

```text
frontend/src/
  main.tsx            React root + router
  App.tsx             shell: Sidebar, header, <Outlet/>
  pages/              Dashboard, Predict, Results, Explain, History, Advice,
                      FareCalendar, RouteOptimizer, Anomaly, Alerts, Eco, ModelInfo, Status
  components/
    layout/           Sidebar, StatusPill
    ui/               Card, Button, Badge, Alert, Feedback, PageHeader
  hooks/useAsync.ts   shared async state (loading / error / data, abort on unmount)
  lib/api/client.ts   axios instance, base URL, error normalisation
  lib/api/endpoints.ts typed endpoint functions
  lib/format.ts       INR, percentage, duration formatting
```

Thirteen navigation entries, all reachable from the sidebar and each verified in E2E (see
`PHASE_17_REGRESSION_REPORT.md`, test *every required page is reachable from the sidebar and survives a
refresh*).

## Findings

| # | Sev | Finding | Status |
|---|---|---|---|
| 1 | M | `useAsync` aborts on unmount, but a page that re-mounts (route change) refetches even when the same data was just loaded | Documented; no in-memory cache layer exists, so there is no stale-data risk. Adding one is a product decision. |
| 2 | M | The `StatusPill` polls `/health` on an interval; each mount adds its own timer | Verified cleared on unmount in `useAsync`/`useEffect` cleanup; no leak observed across the 10.6 s navigation E2E loop |
| 3 | L | Error states show the API's normalised message and the request id, but there is no retry button on every page | Present on Dashboard and Predict; documented as a UX gap, not fixed (some pages are read-only lists) |
| 4 | L | `ExplainPage` chunk is 374.74 kB (108.09 kB gzip) because it bundles the SHAP chart stack | Documented; it is route-split already, so it does not affect first paint |
| 5 | L | Historical estimates and model estimates are labelled, but the distinction relies on copy rather than a distinct visual badge on some rows | Copy review performed; the E2E assertions cover the required disclaimers |
| 6 | L | `AdvicePage.test.tsx` uses `selectOptions`, which is timing-sensitive under parallel load | Flaked once in an earlier phase, then passed 64/64 repeatedly including this phase's run — recorded as a flake, not silently retried |

## Verified behaviour

### Network failure and error handling

- `lib/api/client.ts` normalises axios errors into `{code, message, requestId}` and never renders a raw
  stack.
- Unit test *surfaces a backend rejection such as a missing model* passes (786 ms).
- Every data page renders a loading state, an empty state and an error state via `useAsync`.

### API key handling

- The browser never holds a secret: the only build-time variable is `VITE_API_BASE_URL`.
- A 401 from the API renders a clear message instead of an empty table; there is no token storage, no
  `localStorage` key and no credential in the bundle.

### Honest pricing

- Every estimate card states that the value is a model estimate with a conformal interval, not an
  observed airline fare.
- The optimizer explicitly never presents a connecting option as bookable (E2E assertion).
- The anomaly page states it is not fraud detection (E2E assertion).
- The model-info page publishes metrics, limitations and the dataset caveats (E2E assertion).

### Accessibility and responsiveness

- Skip link, landmark roles, focusable controls, `aria-*` on the mobile navigation dialog.
- E2E: tablet portrait 834×1112 and mobile 390×844 render with no horizontal overflow; the mobile nav
  opens as a dialog and reaches the new pages; forms stay usable.

## Changes made

**None.** No frontend source file was modified in Phase 17. Every finding above is either a deliberate
trade-off, a documented gap, or already correct. The rule "improve only genuine problems, avoid
unnecessary component rewrites" applies: the suite is green and the workflows behave.

## Tests executed

| Check | Command | Result |
|---|---|---|
| Unit tests | `npm run test:run` | **64 passed / 64** across 11 files in 12.14 s, exit 0 |
| Typecheck | `npm run typecheck` (`tsc -b --noEmit`) | exit 0, no diagnostics |
| Production build | `npm run build` | exit 0, built in 1.07 s |
| E2E | `cd qa && npx playwright test` | **14 passed** in 38.4 s, exit 0 |

Build output (largest chunks): `index` 379.21 kB (gzip 123.76 kB), `ExplainPage` 374.74 kB (gzip
108.09 kB), `schema` 123.95 kB (gzip 37.57 kB), remaining route chunks 11–15 kB each.

Evidence: `artifacts/phase_17/logs/frontend_phase17.txt`.

## Limitations

- No Lighthouse/axe run, no bundle analyser, no memory profiler. Performance claims are limited to build
  sizes and E2E timings.
- No visual regression snapshots.
- Real slow-network behaviour was not simulated (only MSW-mocked failures in unit tests).

## Remaining work

Add a shared query cache to remove refetch-on-remount, a retry affordance on list pages, and an axe pass
in the CI job. None of these block the current workflows.
