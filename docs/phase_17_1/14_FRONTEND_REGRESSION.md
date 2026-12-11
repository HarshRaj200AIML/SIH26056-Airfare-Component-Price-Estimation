# 14 — Frontend Regression

## Scope

The React 19 / TypeScript / Vite application: navigation and pages, refresh and direct-route
behaviour, API error/loading/empty states, responsive layouts, accessibility basics, console errors and
the existing real-browser E2E suite. No UI change was made in Phase 17.1.

## Baseline (Phase 17)

- Unit: 64/64 passed. Typecheck: exit 0. Build: exit 0. E2E: 14/14 passed.
- No frontend source file was modified in Phase 17 either; the numbers were re-established then.

## Work performed

1. Re-ran the three fast checks and the Playwright suite against the running stack
   (API `127.0.0.1:8011` restarted on the Phase 17.1 code, Vite dev server `127.0.0.1:5175`).
2. Confirmed no frontend file was edited: `git` was not used, so this was verified from the file
   inventory (`artifacts/phase_17_1/FILE_INVENTORY.md`) — every modified path is under `backend/`,
   `deploy/`, `docs/` or `.github/`.
3. Relied on the existing E2E journey suite for the page/refresh/responsive coverage rather than
   adding new browser automation.

## Exact results

| Command | Exit | Result | Duration |
|---|---|---|---|
| `cd frontend && npm run test:run` | 0 | **64 passed**, 11 test files | 19.09 s |
| `cd frontend && npm run typecheck` | 0 | clean (`tsc -b --noEmit`) | — |
| `cd frontend && npm run build` | 0 | clean, `dist/assets/index-Dcut-G23.js` 379.21 kB (gzip 123.76 kB) | 0.805 s |
| `cd qa && npx playwright test` | 0 | **14 passed** | 47.7 s |

E2E coverage exercised by the 14 passing tests (real browser, real API, no mocks):

- prediction form → results journey, including the estimate and its conformal band;
- explanation (SHAP) rendering;
- Buy Now vs Wait advice;
- fare calendar (booking-window axis, explicitly not calendar dates);
- route/budget optimizer;
- anomaly detection;
- smart price alerts;
- eco intelligence, including provenance/assumption display;
- model information and honest data caveats;
- **every required page reachable from the sidebar and surviving a refresh**;
- tablet portrait (834×1112) and mobile portrait (390×844): no horizontal overflow, navigation as a
  dialog, forms usable.

## Verified / not verified

| Item | Status |
|---|---|
| All existing pages and navigation entries render and are reachable | Verified by E2E |
| Page refresh on every route | Verified by E2E |
| Direct route navigation + SPA fallback | Verified by E2E (`/dashboard`, `/results`, `/explain`, `/history`, `/model` via nginx/`try_files` in production config; Vite dev server in the test run) |
| API error handling in the UI | Covered by unit tests and the E2E journeys' error paths; no new assertion added |
| Loading and empty states | Covered by unit tests; not re-enumerated |
| Responsive layouts | Verified at two viewports by E2E |
| Accessibility basics | **Not audited** — no axe/Lighthouse run; only semantic structure via Testing Library queries |
| Console errors during E2E | Playwright fails on unhandled page errors where asserted by the suite; no dedicated console-error capture was added |
| Authenticated UI behaviour | **Not applicable** — the UI has no auth UI; the API key is not used by the frontend |
| No broken requests | Implied by 14 passing real-API tests; no network log scan performed |

## Files modified

None. `frontend/` and `qa/` are untouched.

## Evidence

- `artifacts/phase_17_1/logs/frontend_unit.txt`
- `artifacts/phase_17_1/logs/frontend_typecheck.txt`
- `artifacts/phase_17_1/logs/frontend_build.txt`
- `artifacts/phase_17_1/logs/e2e.txt`
- `artifacts/phase_17_1/logs/smoke_routes.txt` (API side of the same stack)

## Limitations

- The E2E run used the **Vite dev server**, not the production nginx image; SPA fallback and asset
  caching in `frontend/nginx.conf` were not exercised (no container runtime).
- No accessibility audit, no Lighthouse, no cross-browser run (Chromium desktop project only).
- `npm audit` for the frontend could not run this session (registry endpoint error) — see `08`.
- Counts of individual navigation entries were not independently re-enumerated; the E2E assertion
  "every required page is reachable from the sidebar and survives a refresh" passed.

## Remaining work

Add an axe accessibility check and a console-error assertion to the E2E suite; run the E2E suite
against the built image behind nginx when a container runtime is available.
