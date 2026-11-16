# Phase 5 — Frontend Architecture

**Stack:** React 19.3 · TypeScript 5.9 (strict) · Vite 8.3 · Tailwind CSS 4.3 · React Router 7.18 ·
Axios 1.21 · Recharts 3.10 · React Hook Form 7.92 · Zod 4.6 · Vitest 5.1 + Testing Library + MSW 3
**Scope:** 45 TS/TSX files, 5,522 lines, plus a 184-line design-token stylesheet.

---

## 1. Shape of the application

```
frontend/
├── index.html                  single HTML entry, no inline secrets
├── vite.config.ts              plugins, dev proxy, Vitest config
├── tsconfig{,.app,.node}.json  project references, strict + noUncheckedIndexedAccess
├── .env.example                VITE_API_BASE_URL / proxy override
└── src/
    ├── main.tsx                root render: Router → PredictionProvider → App
    ├── App.tsx                 routes, lazy imports, Suspense boundaries
    ├── index.css               Tailwind import, @theme tokens, component classes, utilities
    ├── lib/
    │   ├── api/
    │   │   ├── types.ts        hand-written mirror of the OpenAPI schemas (no invented fields)
    │   │   ├── client.ts       axios instance, ApiError, error normalisation, API-key storage
    │   │   └── endpoints.ts    one typed function per endpoint, all abortable
    │   ├── format.ts           INR / percent / duration / stop-label / date formatters
    │   └── cn.ts               clsx + tailwind-merge
    ├── hooks/
    │   ├── useAsync.ts         abortable request lifecycle (data, error, loading, reload)
    │   └── useCatalogs.ts      parallel catalog load + derived city list
    ├── context/
    │   └── PredictionContext.tsx  last request/result/explanation, sessionStorage-backed
    ├── components/
    │   ├── layout/             AppShell, Sidebar (+drawer), StatusPill
    │   ├── ui/                 Button, Card, Badge, Alert, Field, Feedback, PageHeader
    │   ├── predict/            PredictionForm + zod schema
    │   ├── results/            FareSummary, IntervalBand
    │   └── explain/            ContributionChart (Recharts), ContributionTable
    ├── pages/                  Dashboard, Predict, Results, Explain, History, Model, Status, 404
    └── tests/                  fixtures (recorded payloads), MSW server, setup
```

Layering rule: **pages compose, components render, hooks fetch, `lib/api` owns the wire.** No page
constructs a URL, and no component computes a feature the model expects.

## 2. Data flow

```
PredictPage
  useCatalogs ──► GET /api/v1/airlines | routes | cabins | stops
  PredictionForm ──(zod)──► POST /api/v1/predict
        │                        │
        └── onSuccess(request, result)
                     │
        PredictionContext (state + sessionStorage)
             ├──► /results  FareSummary + IntervalBand   (renders the response only)
             └──► /explain  POST /api/v1/predict/explain  (request replayed, top_k=12)
```

The browser never derives a fare, an interval or an attribution. Everything numeric on screen is a
field of an API response, with one exception that is labelled as such: the additivity check on the
Explain page recomputes `baseline + positives + negatives` **from the API's own numbers** to prove the
explanation is internally consistent.

## 3. State management

| Kind of state | Mechanism | Why |
|---|---|---|
| Server data | `useAsync` per screen, `reload()` on demand | no global cache needed; each page owns fresh data |
| Catalogs | `useCatalogs` (4 parallel requests, one load per mount) | they change only on retrain |
| Last prediction | `PredictionContext` + `sessionStorage` | Results/Explain survive reloads without refetching a POST |
| Pagination | URL search params (`?limit=&offset=`) | links are shareable, Back works |
| API key | `localStorage` behind an explicit input | never compiled in, never logged |
| Async status | `loading`/`error`/`data` triples | every screen has three explicit branches |

Deliberately absent: Redux, React Query, global stores. The app has seven screens and no cross-screen
mutation, so a store would add code without removing any.

## 4. Transport and error handling

* One axios instance, `baseURL = import.meta.env.VITE_API_BASE_URL || ''`. Empty means same-origin, which
  the Vite dev proxy maps to `http://127.0.0.1:8000/api`, `/health`, `/ready`.
* `toApiError()` collapses every failure into `ApiError { code, message, status, details, requestId }`,
  reading the backend's `{error:{code,message,details}}` envelope and falling back to FastAPI's
  `detail` for 401/404/413/429/503, and to `NETWORK_ERROR`/`TIMEOUT`/`CANCELLED` for transport cases.
* Every request takes an `AbortSignal`; `useAsync` aborts on unmount, dependency change and reload so a
  stale response can never overwrite a newer one.
* `X-API-Key` is attached only to `/api/v1/predictions*`, read from storage at request time.

## 5. Routing and code splitting

| Route | Chunk | gzip |
|---|---|---|
| `/` dashboard | `DashboardPage` | 3.54 kB |
| `/predict` | `PredictPage` (RHF + zod) | 41.70 kB |
| `/results` | `ResultsPage` | 3.51 kB |
| `/explain` | `ExplainPage` (**Recharts**) | 108.11 kB |
| `/history`, `/history/:id` | `HistoryPage` | 4.37 kB |
| `/model` | `ModelPage` | 3.03 kB |
| `/status` | `StatusPage` | 2.79 kB |
| shared shell | `index` (React, Router, Axios, RHF, Zod) | 120.83 kB |
| CSS | Tailwind output | 8.21 kB |

Recharts — the single largest dependency — is only fetched when someone opens the explanation, so the
predict flow stays at 41.7 kB gzip of route code.

## 6. Accessibility architecture

* Semantic landmarks: `header`, `nav[aria-label]`, `main#main-content`, `footer`; a skip link is the
  first focusable element.
* Form controls are wired through `FieldShell`, which owns the `label for`, `aria-describedby` for
  hint/error and `aria-invalid`; errors are never colour-only.
* Async regions use `role="status"`/`aria-live` (loading, defaults applied) and `role="alert"` for errors.
* Tables carry `<caption class="sr-only">` and `scope` attributes; the SHAP chart is accompanied by the
  same numbers in a table, so no information is chart-only.
* Mobile navigation is a labelled `aria-modal` dialog that closes on Escape and on navigation, and locks
  background scroll while open.
* `prefers-reduced-motion` disables transitions and the skeleton shimmer.

## 7. Performance decisions

* Route-level `React.lazy` + `Suspense` (see §5); no chart library in the critical path.
* Fonts self-hosted via `@fontsource-variable/inter` (woff2, `font-display: swap` by default) — no
  third-party CDN round trip.
* Charts render with `isAnimationActive={false}` and a fixed per-row height, avoiding layout thrash.
* `useAsync` deduplicates by unmounting in-flight requests; the status pill polls `/health` once a minute
  and only while the tab is visible.
* No image assets beyond an SVG favicon: the UI is type and colour, so there is no responsive-image
  payload to optimise.

## 8. Environment configuration

| Variable | Where | Meaning |
|---|---|---|
| `VITE_API_BASE_URL` | build/runtime env | absolute API origin; empty = same origin |
| `VITE_API_PROXY_TARGET` | dev only | proxy target, default `http://127.0.0.1:8000` |
| `__VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS` | dev only | extra allowed preview hostnames |

No secret is read at build time. The optional history key is user-entered at runtime.

## 9. Known architectural limits

1. **No authentication.** The backend has no accounts; the history page is guarded by an optional shared
   key and the UI says so. A real deployment needs an identity layer before multi-user history.
2. **No offline/cache layer.** Every screen fetches; there is no service worker or persisted cache.
3. **No optimistic updates.** History is read-only from the client's perspective, so this was not needed.
4. **Single bundle language.** English only; the currency formatter uses `en-IN` grouping.
5. **No SSR.** The app is a static SPA; `/history/:id` deep links work because Vite serves the SPA
   fallback, but a static host must be configured to do the same.
