# Phase 22 — 02 Complete Architecture Audit

## Backend

FastAPI application factory `backend/app/main.py::create_app`, version `1.0.0`, API prefix
`/api/v1`. Verified by starting the real server on `127.0.0.1:8011`.

**Lifespan.** Loads `ModelService` once, starts degraded (never crash-loops) if the model file is
missing, builds the explanation/decision/calendar/optimizer/anomaly/alert/eco/batch services, and adds
the read-only `ModelEvaluationService` over `artifacts/phase_20`. The alert poller is off by default.
Verified: startup log `model_status=ready version_match=True`; `/health` returns `status: ok`.

**Middleware order (outermost last added).** `CORSMiddleware` → `RequestContextMiddleware` →
`RateLimitMiddleware` → `BodySizeLimitMiddleware`. Request-context sits inside CORS so preflights are
answered first, and outside both limiters so their early responses still carry a request id and an
access-log line. Verified by response headers and by the existing middleware tests.

**Routers registered (15).** health (unprefixed `/health`, `/ready`), prediction, advice,
fare_calendar, airlines, routes (plus `cabins_router`, `stops_router`), history, model_info,
route_optimizer, anomaly, alerts (plus `notifications_router`), eco, batch, explanations,
model_evaluation.

**OpenAPI surface.** 55 paths / 59 operations captured live in
`artifacts/phase_22/evidence/openapi.json`. Every documented frontend call has a matching route
(section 11).

**Configuration.** `Settings` (pydantic-settings) with `extra="ignore"`, `hide_input_in_errors=True`
and three startup guards: production requires `API_KEY`; `trusted_proxy_ips` are parsed and validated
(a wildcard is rejected); `log_level` is whitelisted. Verified live: production without a key raises
`ValidationError`; `docs_enabled` is `False` in production unless `EXPOSE_API_DOCS=true`.

**Exception handling.** `register_exception_handlers` centralises `AppError` subclasses into a stable
`{success, error:{code,message,details}, request_id}` envelope; the generic handler never leaks a
traceback. Observed live on 404 and 422 responses.

**Persistence.** SQLAlchemy engine created lazily; SQLite is the configured local dialect
(`database_url_scheme=sqlite`, `persistence_enabled=True`). Alembic has three revisions
(`0001 → 0002 → 0003`) and applies cleanly on SQLite in the test fixtures. PostgreSQL is configured
but not reachable here (section 17).

**Rate limiting.** In-process sliding window per client IP; protected prefixes include
`/predict`, `/advice`, `/fare-calendar`, `/routes/optimize`, `/anomalies/detect`, `/eco/*`,
`/batch-predictions`, `/explanations` and `/model-evaluation`. Client identity respects
`trusted_proxy_ips` only. Verified by the Phase 17/17.1 suites (11 proxy tests, 6 auth tests, 4
hardening tests) and by observing 429s during an earlier over-limit run.

**Upload validation.** Extension allow-list, size cap (5 MiB, with a body-limit exception for the
upload path only), row/column/cell caps, content parsing and column mapping. Verified live (section 13 C).

**Batch lifecycle.** In-memory, TTL-bound, per-worker job store (10 jobs, 30 min, 120 s processing
cap). Documented as non-distributed.

**Model loading / explanation / evaluation services.** One model load reused for every request; SHAP
TreeExplainer built lazily and cached; the Phase 21 evaluation service reads only JSON/CSV — no
candidate `.joblib` is loaded and nothing is trained.

## Frontend

React 19.3 + TypeScript 5.9 + Vite 8 + React Router 7 + Recharts 3 + Tailwind 4.
`src/App.tsx` lazy-loads every page; `AppShell` provides the sidebar (15 navigation entries), a route
error boundary and a loading fallback; a global `ErrorBoundary` wraps the app.

API client: `src/lib/api/client.ts` (axios instance, `VITE_API_BASE_URL` or same-origin proxy,
request-id passthrough, normalised error envelope). Typed contracts in `src/lib/api/types.ts` and
`endpoints.ts`; forms validated with zod + react-hook-form; charts with Recharts; upload UI with a
preview/mapping/validation progress flow and CSV/XLSX export buttons.

Verified by 82 Vitest tests across 13 files, a clean `tsc -b`, a clean `vite build`, and 20 Playwright
tests that drive the real UI against the real backend.

## Integration

| Layer | Check | Result |
|---|---|---|
| URL mapping | Vite proxy `/api`, `/health`, `/ready`, `/openapi.json` → `127.0.0.1:8011` | working live |
| Schemas | Frontend types vs OpenAPI response models for all pages used in E2E | consistent |
| Error handling | 422/404/503 envelopes render as messages, never blank screens | verified in tests and UI |
| Navigation | 15 sidebar entries, all reachable, survive refresh | E2E test 15 |
| Duplication | One evaluation service, one prediction service, one model instance | no duplicate paths |
| Backend availability | Degraded-mode UI messaging when `/health` reports not ready | covered by model/down tests |

**Architecture defects found:** only the `model-info` disclosure gap (fixed, report 14). No missing
route, stale contract, broken navigation or duplicate implementation was found.
