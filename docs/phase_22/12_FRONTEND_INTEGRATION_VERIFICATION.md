# Phase 22 — 12 Frontend Integration Verification

## Stack and structure

React 19.3.1 · TypeScript 5.9 · Vite 8.3 · React Router 7 · TanStack-free custom hooks · Recharts 3 ·
Tailwind 4 · zod 4 + react-hook-form · axios · MSW for unit-test doubles only.

`src/App.tsx` lazy-loads every page; `AppShell` supplies the sidebar, header, route error boundary and
loading fallback; a top-level `ErrorBoundary` catches render failures. API access is centralised in
`src/lib/api/client.ts` with typed endpoints and shared error normalisation.

## Routes and navigation

15 sidebar destinations, all reachable and refresh-safe (Playwright test 15):
Overview, Predict fare, Results, Batch prediction, Buy or wait, Fare calendar, Explainable AI,
History, About the model, Model evaluation, Route optimizer, Anomaly intelligence, Smart alerts,
Eco intelligence, plus the not-found route.

`/model-evaluation` is lazy and appears in the sidebar with the active-state highlight (screenshot
`artifacts/phase_22/evidence/model_evaluation_desktop.png`).

## Verification results

| Check | Command | Result |
|---|---|---|
| Unit/component tests | `npx vitest run` | **82 passed / 13 files**, exit 0 |
| TypeScript | `npx tsc -b --noEmit` | exit 0 |
| Production build | `npm run build` | exit 0, dist 1.5 MB, 43 assets |
| E2E (real backend) | `npx playwright test` | **20 passed**, exit 0 |
| Responsive | Playwright tablet 834×1112 and mobile 390×844 | no horizontal overflow; mobile nav dialog works |

Largest chunks: `index` 383.50 kB (125.00 kB gzip), Recharts `BarChart` 364.12 kB (105.13 kB gzip),
`ModelEvaluationPage` 55.81 kB (13.78 kB gzip). All pages are route-split.

## Behaviour confirmed

- Loading, empty and error states exist on every data page; backend rejections surface as messages
  without clearing user input (component tests).
- Forms validate client-side with zod and still rely on server validation — the server is
  authoritative; invalid submissions return 422 and are rendered per field.
- Prediction page shows the model’s own interval widths (Business ±₹9,972, Economy ±₹1,871) and a
  “No travel-date inputs” explanation (screenshot `predict_page_desktop.png`).
- Batch page previews rows, shows mapping and validation, then progress and results with CSV/XLSX
  export.
- Charts use backend values only; the evaluation dashboard explicitly states values are recorded from
  Phase 20 and not recomputed in the browser.
- Accessibility: semantic landmarks, labelled form controls, focus-visible styles, dialog-based
  mobile navigation, and text alternatives for charts; verified structurally and by the responsive
  E2E tests (no automated a11y audit was run in this phase).

## Security configuration

- `VITE_API_BASE_URL` is the only build-time variable; it carries no secret.
- No `apiKey`, password or token literal exists in `frontend/src` (grep returned none).
- A unit test asserts the built environment object contains no `apikey=`.
- `npm audit --omit=dev` → 0 vulnerabilities.
