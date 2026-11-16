# Phase 5 — Final Report: Advanced Frontend Development

**Project:** SIH 2026 · SIH26056 · Airfare Component — Price Estimation
**Deliverable:** a React + TypeScript web application connected to the Phase 4 FastAPI service
**Status:** **COMPLETE and verified against the live backend.** Limits are listed in §10.

---

## 1. Application delivered

Seven routes, all backed by real API data:

| Route | Screen | Live data source |
|---|---|---|
| `/` | Home dashboard — KPIs, recent estimates, service snapshot, calibration, weaknesses | `/model-info`, `/health`, `/predictions` |
| `/predict` | Airfare prediction form | `/airlines`, `/routes`, `/cabins`, `/stops` |
| `/results` | Prediction results with conformal interval | `/predict` |
| `/explain` | Explainable AI (SHAP waterfall + bar chart + table) | `/predict/explain` |
| `/history` | Paginated prediction history with detail panel | `/predictions`, `/predictions/{id}` |
| `/model` | About the model (model card) | `/model-info` |
| `/status` | API & system status, endpoint map | `/health`, `/ready` |

![Dashboard](screenshots/desktop-dashboard.png)

## 2. Technology actually used

React 19.3.1 · TypeScript 5.9.3 (strict, `noUncheckedIndexedAccess`) · Vite 8.3.8 · Tailwind CSS 4.3.5
(`@tailwindcss/vite`, tokens in `@theme`) · React Router 7.18.5 · Axios 1.21.1 · Recharts 3.10.1 ·
Lucide React 1.73 · React Hook Form 7.92 + Zod 4.6 (`@hookform/resolvers` 7.0.6) · Vitest 5.1 +
Testing Library + MSW 3.0.6 · self-hosted Inter variable font.

No dependency was added that the brief did not name, except the test toolchain and two tiny class
utilities (`clsx`, `tailwind-merge`) used by every Tailwind codebase.

## 3. Contract compliance

The schemas were read from the running service, not guessed: `docs/phase5/openapi.json` (OpenAPI 3.1.0,
12 paths, 23 schemas) plus captured response bodies used as test fixtures.

* Request body: `airline, source_city, destination_city, duration, stops, days_left, cabin` with optional
  `departure_slot`/`arrival_slot` — the form sends exactly these keys and omits unset slots.
* `resolved_inputs.stops` is numeric; the UI maps `0/1/2` to "Non-stop / 1 stop / 2+ stops" and never
  presents the submitted string as the model's input.
* The disclaimer, interval method, interval note, methodology and caveat strings are rendered from the
  API verbatim — they are not paraphrased in the client.
* History uses the integer `id`, `limit` 1–200, `offset ≥ 0`, and treats 401/503 as first-class states.

## 4. Prediction form

Seven required inputs plus optional flight timing, every dropdown populated from the model's own catalog
endpoints. Client validation mirrors the backend: membership checks against the loaded catalogs, identical
origin/destination rejected with a field-level error, `days_left` capped at the model's **1–49** booking
window (the schema allows more, the model does not), `duration` > 0 and ≤ 60 h. Server 422s are shown
with the API's message and attached to the offending field. A "Load example" button fills the documented
example payload.

There is **no date input anywhere**, because the training corpus has no departure date or booking
timestamp; the form says so explicitly rather than implying a calendar effect.

![Prediction form](screenshots/desktop-predict-form.png)

## 5. Prediction results

The estimate is the page's only headline (₹3,390.58 in the captured run), followed by the conformal band
with lower/upper bounds (₹1,519.43 – ₹5,261.73), the 80 % target, measured coverage, model name and
version, route/airline/cabin/stops, the resolved inputs, applied defaults and the backend disclaimer.

Wording is deliberate throughout: "Estimated airfare", "Model estimate · Indian rupees", "The interval
expresses model error on the training corpus. It is not a fare an airline will honour." No screen calls
the range a guarantee and no screen shows a live price.

![Results](screenshots/desktop-results.png)

## 6. Explainable AI

The page calls `/predict/explain` with the original request (`top_k: 12`) and renders the returned SHAP
values three ways: a baseline → estimate summary, a Recharts horizontal bar chart (green lowers, red
raises), and a table with each feature's input value and impact share. The additivity check is computed
from the API's own totals (`₹21,047.50 + ₹944.20 − ₹18,601.12 = ₹3,390.58`).

No SHAP value is fabricated, interpolated or "prettied": the table shows the exact 2-decimal rupees the
API returned, including the small ones (`+₹21.18` for departure slot).

![Explainability](screenshots/desktop-explain.png)

## 7. Prediction history

Paginated (10/25/50 per page) with `limit`/`offset` reflected in the URL, newest first, total count and
range shown. Rows open a detail dialog via `/history/:id`; the panel states plainly that explanations are
not stored with history records, so it does not invent them. 401, 503 (persistence disabled or database
down), empty and error states each have their own copy.

**Access:** the optional shared key is entered on the page, stored in `localStorage` and sent only on
history requests. No key exists in the repository, the bundle or the docs, and the UI repeats the
backend's single-tenant warning.

![History](screenshots/desktop-history.png)

## 8. Model dashboard

Values are read from `/model-info`: Random Forest, `phase3-v1.0.0`, 300,153 rows, 20 features, 6 airlines,
30 routes. Validation vs test: MAE ₹2,773 / ₹2,613; RMSE ₹5,270 / ₹4,739; R² 0.9485 / 0.9531;
MDAPE 12.03 % / 11.77 %; bias −₹443 / ₹298. Per-cabin conformal widths ±₹9,971.65 (Business, 78.39 %
measured coverage) and ±₹1,871.15 (Economy, 83.42 %), each compared against the 43.92 % / 94.40 % a single
global width would have achieved. The five documented limitations and the three known weaknesses
(Hyderabad–Bangalore MAE ₹10,503.19, Chennai–Bangalore ₹5,084.27, Business bias +₹956.84) are shown
without softening.

![Model card](screenshots/desktop-model.png)

## 9. Testing, performance and accessibility

* **36 tests in 7 files pass** (`vitest run`, 3.82 s) — API client, form validation, all four data pages,
  shell/accessibility. Details and defects in [TESTING_REPORT.md](./TESTING_REPORT.md).
* **Build passes** (`tsc -b && vite build`, 0 errors). Route-level code splitting keeps Recharts
  (108 kB gzip) out of the predict flow; the shell is 120.83 kB gzip, CSS 8.21 kB.
* **Accessibility:** skip link, semantic landmarks, labelled controls with `aria-invalid`/
  `aria-describedby`, `aria-live` async regions, table captions, drawer as `aria-modal` dialog with Escape,
  reduced-motion support, AA contrast for text.
* **Responsive:** verified in Chromium at 390 × 844, 834 × 1024 and 1440 × 900 — zero horizontal overflow
  on every route, mobile cards instead of tables, drawer navigation below 1024 px.

![Mobile dashboard](screenshots/mobile-dashboard.png)

## 10. Limitations and honest gaps

1. **No authentication.** The backend has no accounts, so history is a shared namespace guarded by an
   optional key. The UI states this; it does not pretend to scope data per user.
2. **Chromium-only verification.** No Safari/Firefox or assistive-technology pass.
3. **No CI.** The suite is committed but not wired to a pipeline; the browser flow was run ad hoc.
4. **No visual regression baseline** and no Lighthouse measurement — bundle sizes are build output, not
   measured user timings.
5. **The model cannot use dates.** No weekday, season or holiday feature exists; the UI refuses to imply
   otherwise, which is a product limitation inherited from the data, not a frontend gap.
6. **Deployment is a dev server.** The Vite proxy works for preview and reverse-proxy setups; a
   split-origin deployment needs `VITE_API_BASE_URL` and the API's `CORS_ORIGINS` updated.
7. **Explanation cache is server-side and per-input**, so identical inputs return `explanation_cached:
   true`; the UI labels this rather than hiding it.

## 11. How to run

```bash
# terminal 1 — backend (Phase 4)
DATABASE_URL=sqlite:///./airfare_dev.db ./.venv/bin/python -m uvicorn backend.app.main:app --port 8000

# terminal 2 — frontend
cd frontend
npm install
npm run dev          # http://localhost:3000 (proxies /api → :8000)

npm run build        # production bundle
npm run test:run     # 36 tests
```

`frontend/.env.example` documents `VITE_API_BASE_URL`, `VITE_API_PROXY_TARGET` and the dev-server
allow-list variable. No secrets belong in any of them.

## 12. Next steps (Phase 6 candidates)

1. Add identity (accounts or SSO) and scope history per user — the single-tenant caveat disappears only then.
2. Wire the Vitest suite and backend pytest suite into CI, with a Playwright smoke test against a seeded API.
3. Add a batch/compare view (e.g. same route across cabins and stop counts) using the existing endpoints.
4. Persist recent comparisons client-side and let users export a PDF/CSV summary for a SIH demo.
5. Add a Lighthouse budget and a cross-browser pass (Safari/Firefox) before public deployment.
