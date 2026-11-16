# Phase 5 — Implementation Plan: Advanced Frontend Development

**Project:** SIH 2026 · SIH26056 · Airfare Component — Price Estimation
**Phase:** 5 — Frontend (React + TypeScript)
**Backend contract source:** live `http://localhost:8000/openapi.json` captured to
`docs/phase5/openapi.json` on 2026-11-15, plus real captured responses (`/predict`, `/predict/explain`,
`/predictions`, `/model-info`, catalogs, `/health`, 422 error).

---

## 1. Repository state at the start of Phase 5

| Item | Finding |
|---|---|
| Frontend | **none** — no `frontend/`, no `package.json`, no Node tooling committed |
| Backend | Phase 4 complete: FastAPI 0.163, 12 routes, 102 tests, OpenAPI 3.1 with 23 schemas |
| Node | v26.13.0, npm 11.20.0 (bun available; npm chosen as the standard toolchain) |
| Python | 3.12.3 (backend runs from `.venv`) |
| Model | Random Forest, `phase3-v1.0.0`, 300,153 rows, 20 features, 6 airlines, 30 routes |

## 2. Contract facts the frontend must respect

These were read from the running service, not assumed:

1. **One error envelope** for every failure: `{success:false, error:{code,message,details?}, status, request_id}`.
   HTTP status is 422 for validation, 401/404/429/503/413 for the rest.
2. **`/predict` returns** `prediction.estimated_fare`, `lower_bound`, `upper_bound`, coverage fields,
   `model{name,version,family,algorithm}`, `resolved_inputs` (post-defaulting), `warnings[]`,
   `disclaimer`, `persisted`, `created_at`.
3. **`resolved_inputs.stops` is a number** (`0`/`1`/`2`), while the *request* sends a string
   (`zero|one|two_or_more`). The UI must translate, never echo the request value as the model value.
4. **`/predict/explain`** returns `baseline_fare`, `contributions[]` with signed `contribution_inr`,
   `direction`, `impact_share_pct`, nullable `input_value`, plus `positive_total_inr`,
   `negative_total_inr`, `methodology`, `caveat`, `explanation_cached`. Additivity holds by
   construction — the frontend verifies and displays it rather than trusting it blindly.
5. **History** is `{total, limit, offset, items[]}` newest-first, `limit` 1–200, `id` is an **integer**.
   `401` and `503` are real states to design for (optional shared `X-API-Key`, `PERSISTENCE_ENABLED`).
6. **`/model-info`** carries real metrics (`validation`/`test` blocks), dataset summary, feature lists,
   interval method + per-cabin widths, `limitations[]`, `known_weaknesses[]`.
7. **`/health` is always 200** while the process lives; `/ready` is 200/503. Both are needed for a
   truthful status page.
8. **`duration` ≤ 60 h** at schema level but the model supports 0.83–47.75 h; `days_left` 1–365 at the
   schema but **1–49** in the model. The frontend enforces the *model* range client-side and still
   surfaces the server's `OUT_OF_SUPPORT` error if it disagrees.
9. **CORS** currently allows `http://localhost:5173` (verified with an OPTIONS preflight → 200).
10. **No date fields exist.** The form must not offer departure dates; the results must state that no
    calendar effect is modelled.

## 3. Technology decisions

| Concern | Decision |
|---|---|
| Build | Vite (latest stable), `@vitejs/plugin-react` |
| Language | TypeScript strict, `noUncheckedIndexedAccess` |
| Styling | Tailwind CSS v4 via `@tailwindcss/vite`, design tokens in `@theme` |
| Routing | React Router v7 (`BrowserRouter`, lazy routes) |
| Data | Axios instance + typed endpoint functions; no React Query (extra dependency, small surface) |
| Charts | Recharts (contributions bar chart, interval band) |
| Icons | lucide-react |
| Forms | React Hook Form + Zod resolver |
| Tests | Vitest + Testing Library + MSW 2 (network-level, real fixture payloads) |
| Fonts | `@fontsource-variable/inter` self-hosted (no CDN dependency) |

**Dev transport:** the app calls `/api/v1/*`, `/health`, `/ready` on its own origin; Vite proxies those to
`http://127.0.0.1:8000`. This keeps the cloud preview functional (a browser fetching `localhost:8000`
would hit the viewer's machine) while staying overridable with `VITE_API_BASE_URL` for a real deployment.

## 4. Information architecture

```
/                 Dashboard      KPIs from /model-info + /health, recent history, entry points
/predict          Prediction     the only data-entry form
/results          Results        last estimate: fare, conformal interval, inputs, model version
/explain          Explainable AI /predict/explain for the same input, waterfall + bar chart
/history          History        paginated table, detail panel, API-key control
/history/:id      History detail deep link into the same panel
/model            About model    metrics, dataset, features, interval, limitations, weaknesses
/status           API status     /health + /ready, auto-refresh, endpoint map
*                 Not found
```

State: `PredictionProvider` keeps the last request/result in memory + `sessionStorage` (survives a
reload, never persisted server-side by the frontend). Explain and Results read it; a missing result
redirects to `/predict` with a notice instead of showing a blank page.

## 5. Design system (summary; full spec in `UI_DESIGN_SYSTEM.md`)

* **Palette:** white surfaces on a `#f4f8fd` page tint; primary `#0b62d6`; ink `#0f172a`; muted
  `#5b6b82`; success `#0f7b57`; warning `#a15c00`; danger `#b42318`.
* **Type:** Inter variable; scale 12/13/14/16/20/28/40; tabular numerals for money.
* **Layout:** 240 px sidebar ≥1024 px, slide-over below; max content width 1200 px; 24/32 px gutters;
  cards `rounded-2xl` + 1 px border + `shadow-[0_1px_2px_rgba(15,23,42,.06)]`.
* **Motion:** 120–200 ms opacity/transform only, disabled under `prefers-reduced-motion`.

## 6. Build order

1. Scaffold Vite + TS + Tailwind v4 + router + axios; verify a blank shell builds.
2. Design tokens, layout shell, UI primitives (`Card`, `Button`, `Field`, `Select`, `Badge`, `Alert`,
   `Skeleton`, `EmptyState`, `ErrorState`).
3. API layer (types from OpenAPI, client, endpoints, error normalisation) + catalog hook.
4. Prediction form → results flow (the critical path).
5. Explanation page with Recharts.
6. History (pagination, detail, key management).
7. Model dashboard + status page + dashboard composition.
8. Accessibility and performance pass (lazy routes, focus management, `aria-live`, reduced motion).
9. Tests (unit, component, MSW integration), then real browser verification at 390/834/1440 px.
10. Documentation + final report with measured numbers only.

## 7. Verification plan (what "done" means)

* `npm run build` (tsc + vite) passes with zero TypeScript errors.
* `npm run test:run` passes; counts reported from actual output.
* Dev server answers on `0.0.0.0` with the preview hostname allowed, and the real backend is reachable
  through the proxy — verified by fetching a prediction through the proxy, not by assumption.
* Every displayed number traces to an API response: no hardcoded fares, no invented SHAP values, no
  fake "live" prices.
* Responsive behaviour inspected in a real browser at mobile/tablet/desktop widths.

## 8. Out of scope (deliberately)

* Authentication/accounts (the backend has none; the API key is optional and single-tenant).
* Any date, weekday, season or holiday feature — the model has no such inputs.
* Server-side rendering, i18n, dark mode, offline/PWA.
* Any second backend, mock server in production bundles, or client-side fare tables.
