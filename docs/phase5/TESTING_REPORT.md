# Phase 5 — Testing Report

**Executed 2026-11-15** · Node 26.13.0 · Vitest 5.1 · Testing Library · MSW 3.0.6 (jsdom 28)

```
$ cd frontend && npx vitest run
 Test Files  7 passed (7)
      Tests  36 passed (36)
   Duration  3.82s

$ npm run build
✓ built in 781ms
```

**36 tests, 7 files, 0 failures, 0 skips.** No test is skipped, no assertion is loosened to make the
suite pass, and every network call is served by MSW with a payload recorded from the real API.

---

## 1. What the suite covers

| File | Tests | Coverage |
|---|---:|---|
| `src/lib/api/client.test.ts` | 8 | same-origin default, typed `/predict` payload, 422 envelope → `ApiError` with code/details/request-id, 401 mapping, 503 mapping, `X-API-Key` sent **only** on history, abort → `CANCELLED`, unknown error → `ApiError` |
| `src/components/predict/PredictionForm.test.tsx` | 7 | required-field blocking, identical origin/destination rejected, booking-window (1–49) rejection, successful submit with exact payload, server 422 surfaced + form stays usable, every control has a label, no date input exists |
| `src/pages/ResultsPage.test.tsx` | 5 | exact fare/bounds/model version/route rendered, disclaimer verbatim + no "guaranteed" wording, applied defaults listed, empty state without a result, unpersisted result not implied as stored |
| `src/pages/HistoryPage.test.tsx` | 6 | table rows with fare + interval, empty state, 401 explanation + key field, 503 persistence-disabled copy, pagination sends `offset`, deep link opens the detail dialog |
| `src/pages/ExplainPage.test.tsx` | 4 | real SHAP values rendered (including a negative attribution), `top_k: 12` sent, methodology + caveat from the response, empty state, API error + retry |
| `src/pages/ModelPage.test.tsx` | 3 | metrics table (₹2,613 / ₹4,739 / 0.9531 / 300,153), limitations + known weaknesses, per-cabin conformal widths |
| `src/components/layout/AppShell.test.tsx` | 3 | skip link → `#main-content`, 7 nav links with `href`s, mobile drawer opens/closes with Escape and sets `aria-modal`, live `/health` status pill |

### Requirement mapping

| Brief requirement | Where |
|---|---|
| Component tests | Results, History, Explain, Model, AppShell |
| Form validation tests | `PredictionForm.test.tsx` (4 validation scenarios) |
| API integration tests | `client.test.ts` + MSW-backed page tests |
| Prediction result tests | `ResultsPage.test.tsx` |
| Responsive layout checks | `AppShell.test.tsx` (drawer/desktop contract) **plus** real-browser checks in §4 |
| Error-state tests | 422, 401, 503, network, model-unavailable, retry paths |

## 2. Test architecture

* **Recorded payloads, not inventions.** `src/tests/fixtures.ts` holds JSON captured from the running
  API; the comment at its top names the date and source.
* **Network-level doubles.** MSW handlers are registered on the real paths (`/api/v1/predict`,
  `/api/v1/predictions`, …) with `onUnhandledFrame: 'error'`, so a request to an unmocked path fails the
  test instead of silently passing.
* **Real components under a real router and provider** — `MemoryRouter` (with `:id` routes where params
  are read) and the actual `PredictionProvider`, seeded through `sessionStorage` exactly as the app does.
* **Behavioural assertions.** Tests assert user-visible values (₹3,390.58, "matches the estimate",
  "requires an API key") rather than implementation details.
* `afterEach` clears storage, MSW handlers and the DOM so tests cannot leak state into each other.

## 3. Defects found and fixed during Phase 5

Every item was observed as a failing command or a measured layout fault, not a hypothetical.

| # | Defect | Symptom | Fix |
|---|---|---|---|
| 1 | Tailwind v4 cannot `@apply` a class declared in `@layer components` | Production build failed: `Cannot apply unknown utility class 'btn'` | Button base utilities applied directly in each variant |
| 2 | MSW 3 renamed the strictness option | `TS2353: 'onUnhandledRequest' does not exist` | `server.listen({ onUnhandledFrame: 'error' })` |
| 3 | Grid children keep `min-width: auto` | Explain page overflowed the 390 px viewport by **203 px** because of the 520 px contribution table | `min-w-0` on `PageGrid`/`.card` plus `[&>*]:min-w-0` |
| 4 | Long unbroken readiness JSON | Status page overflowed 390 px by **264 px** | `min-w-0` + `break-words` on readiness rows and the card grid |
| 5 | Two buttons shared `aria-label="Close detail"` in the history drawer | Ambiguous control for assistive tech (caught by a strict-mode Playwright click) | Backdrop renamed "Dismiss detail backdrop" |
| 6 | `useParams` outside a matched route in the history test | Deep-link test found no dialog | Test renders the real `/history/:id` route |
| 7 | SHAP table rounded to whole rupees while the headline showed 2 decimals | `−₹9,123` vs `−₹9,122.73`, and the additivity line looked arithmetically wrong | `formatSignedINRPrecise` in the table, tooltip and the additivity line |
| 8 | jsdom lacks `ResizeObserver`/`matchMedia` | Recharts and `StatusPill` threw in tests | Stubs in `src/tests/setup.ts` |

## 4. Real-browser verification (not just jsdom)

Chromium via Playwright against the dev server, with the Phase 4 API live behind the Vite proxy.

| Check | Result |
|---|---|
| Dashboard KPI text | `₹2,613` · `₹4,739` · `0.953` · `3,00,153` (from `/model-info`) |
| Predict form → API | submitted `IndiGo / Delhi→Mumbai / 2.17 h / non-stop / 15 days / Economy` → `/results` showed **₹3,390.58** |
| Results content | bounds ₹1,519.43 / ₹5,261.73, `phase3-v1.0.0`, disclaimer verbatim |
| Explain page | 12 table rows and 12 Recharts bars; `Class −₹9,122.73`; additivity `₹21,047.50 + ₹944.20 − ₹18,601.12 = ₹3,390.58 ✓` |
| History | table rendered 4 records, interval per row, detail dialog opened for record #4 |
| Model page | validation/test metrics table, per-cabin widths ±₹9,972 / ±₹1,871 |
| Status page | `ready: true`, "Service is ready to serve predictions", model load 1.36 s, database `ok · sqlite` |
| Console errors during the whole flow | **0** |

**Horizontal overflow at 390 × 844 px** (`scrollWidth − clientWidth`, after the fixes in §3):

| Route | Before | After |
|---|---:|---:|
| `/` dashboard | 0 | 0 |
| `/predict` | 0 | 0 |
| `/results` | 0 | 0 |
| `/explain` | **203 px** | 0 |
| `/history` | 0 | 0 |
| `/model` | 0 | 0 |
| `/status` | 0 | 0 |

Tablet (834 × 1024): 0 px overflow on dashboard and predict; the static sidebar is hidden and the drawer
trigger is present, as designed at that breakpoint.

## 5. Build and type checks

```
$ npm run build      # tsc -b && vite build
✓ 2654 modules transformed
✓ built in 781ms

$ npx tsc -b --noEmit  (part of build)
0 errors
```

Bundle output (gzip): shell 120.83 kB · explain (Recharts) 108.11 kB · predict 41.70 kB ·
history 4.37 kB · dashboard 3.54 kB · results 3.51 kB · model 3.03 kB · status 2.79 kB · CSS 8.21 kB.

## 6. Not tested — stated, not hidden

* **Cross-browser**: verification ran in Chromium only. Safari/Firefox behaviour (notably `dvh` units and
  backdrop-filter) is unverified.
* **Screen readers**: semantic structure and ARIA were implemented and asserted in jsdom, but no
  NVDA/VoiceOver pass was performed.
* **Visual regression**: no snapshot baseline; layout was inspected manually in screenshots at 390/834/1440.
* **Load/performance**: no Lighthouse score and no runtime profiling. Bundle sizes above are build
  output, not measured user timings.
* **End-to-end against a live API in CI**: the browser flow was run ad hoc; the committed suite mocks the
  network with recorded payloads.
* **Failure injection in the browser** (e.g. killing the API mid-session): only covered in jsdom.
