# Phase 7 — Frontend Deployment

**Status: production build verified and served with SPA fallback on this host; public hosting
BLOCKED (no provider/domain credentials).**

## 1. Build verification

| Check | Result |
|---|---|
| `npx tsc --noEmit` | clean |
| `npx vitest run` | 42 passed / 8 files |
| `npm run build` (`tsc -b && vite build`) | ✓ built, ≈ 0.9–2.7 s across runs |
| Output size | `dist/` **1.3 MB** total, code-split per route (`DashboardPage-*.js`, `ExplainPage-*.js`, …) |
| Asset hashing | content-hashed filenames (`index-CrNAuAhD.js`) → safe `immutable` caching |
| Source maps | not emitted in the default production build (no `.map` in `dist/assets`) |

## 2. API base URL and environment variables

`frontend/src/lib/api/client.ts`:

```ts
export const API_BASE_URL: string = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
baseURL: API_BASE_URL   // '' → same-origin paths
```

Two supported deployment shapes:

| Shape | Build | Runtime |
|---|---|---|
| **Same-origin (recommended)** | `VITE_API_BASE_URL=` (empty) | reverse proxy maps `/api`, `/health`, `/ready`, `/openapi.json` to the API |
| Split origins | `VITE_API_BASE_URL=https://api.example.com` | API must list the frontend origin in `CORS_ORIGINS` |

Verified in this phase: the same-origin shape (empty base) was built and served, and the bundle
contains **no** absolute API host — `grep -o "127.0.0.1:[0-9]*" dist/assets/*.js` → none.

`vite.config.ts` now applies the same proxy to **`preview`** as to `server`, so the production build can
be exercised behind a proxy locally instead of only in dev mode.

## 3. Routing fallback

`vite preview` served deep links from the SPA:

| Route | HTTP | Notes |
|---|---|---|
| `/` | 200 | dashboard |
| `/predict` | 200 | form |
| `/results` | 200 | requires a stored prediction, otherwise an empty state |
| `/explain` | 200 | SHAP view |
| `/history` | 200 | table |
| `/model` | 200 | model card |
| `/status` | 200 | health/readiness |
| `/anything-else` | 200 → in-app **404 page** ("Page not found … This page does not exist") | client-side router handles it |
| `/api/v1/*` | proxied to FastAPI | 200 / 401 as appropriate |

In production the same rule applies at the edge: **all** non-asset paths must fall back to
`index.html` (nginx `try_files $uri /index.html`, Cloudflare Pages SPA redirect, etc.).

## 4. Live behaviour on the deployed build (Chromium)

| Check | Result |
|---|---|
| Dashboard renders with live `/health` badge | ✅ "API online" |
| Model card shows real `/model-info` values | ✅ MAE ₹2,613.28, R² 0.9531 |
| Prediction round trip | ✅ 200, ₹3,390.58, screenshot `smoke-03-results.png` |
| Business prediction | ✅ ₹32,143.45, `smoke-07-business-result.png` |
| SHAP chart + table | ✅ 12 contributions, additivity line rendered |
| History with shared key | ✅ rows listed (`1–5 of 5 records` at capture time) |
| Invalid form submit | ✅ blocked client-side with field messages, stays on `/predict` |
| Unknown route | ✅ in-app 404 page |
| Status page | ✅ health `ok`, readiness `ready`, database `postgresql` |
| Mobile 390×844 | ✅ `scrollWidth − clientWidth = 0` px, `smoke-09-mobile.png` |
| Console errors | **0** across the smoke run |
| HTTPS | ✅ preview origin served over TLS (`location.protocol === 'https:`) |

Screenshots: `docs/phase_7/screenshots/smoke-0{1,2,3,4,5,6,7,8,9}-*.png`.

## 5. Error handling and loading states (unchanged from Phase 6, re-checked here)

- Every route has a loading skeleton, and error states with a retry action (`ErrorState`).
- A contract-violating 200 response produces an inline error, never a blank page (`INVALID_RESPONSE`
  guard + `ErrorBoundary`).
- Offline/database-down messaging was verified against real failures in Phase 6 and the code paths are
  unchanged.

## 6. Deployment commands (for a real host)

```bash
cd frontend
npm ci
VITE_API_BASE_URL= npm run build          # same-origin build
# upload dist/ to the static host / CDN; configure SPA fallback to index.html
# cache policy: /assets/* immutable, long max-age; index.html no-cache
```

## 7. Blockers and follow-ups

| Item | State |
|---|---|
| Public static hosting | **BLOCKED** — no provider account/credentials in this environment |
| Custom domain + TLS | BLOCKED — see `domain_https_report.md` |
| Security headers (CSP, HSTS, X-Content-Type-Options, Referrer-Policy) | Open — must be set at the edge; the app itself sets none |
| Automated axe/Lighthouse in CI | Not wired (harness exists in `qa/`) |
