# Phase 17 — Architecture Audit (read-only)

**Status:** audit complete, no refactor performed.
**Workspace root:** `/c/Users/harsh/.freebuff/worktrees/25f26004/1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33`
**Audit type:** read-only. Files were read, not changed. The three changes made later in Phase 17 are
recorded in `BACKEND_ENGINEERING_REPORT.md` and `SECURITY_HARDENING_REPORT.md`, not here.

## Scope

Backend (FastAPI), frontend (React 19 + TypeScript + Vite), the API surface (30 operations across 13
routers), services, schemas, SQLAlchemy models, Alembic migrations, model loading, the prediction
pipeline, auth middleware, rate limiting, exception handling, logging, configuration, the optional
alert poller, notifications, the test architecture and the existing documentation set.

## Baseline

| Item | Value |
|---|---|
| Python | 3.14.7 (`.venv`) |
| FastAPI / Pydantic / SQLAlchemy / Alembic / uvicorn | 0.165.0 / 2.14.3 / 2.0.58 / 1.20.1 / 0.54.0 |
| Node / npm | 26.13.1 / 11.20.0 |
| Alembic head | `0003_phase12_16_integration` |
| Development database | SQLite, `artifacts/dev_ui.db` (282,624 bytes) |
| Model artifact | `models/phase3/best_model.joblib` |
| Model SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` (unchanged) |
| Local API / frontend | `127.0.0.1:8011` / `127.0.0.1:5175` |

## Architecture

```text
                    ┌──────────────────────────────────────────────┐
  Browser ──HTTP──▶ │ Vite/React SPA (frontend/src)                │
  :5175             │  pages/ → hooks/useAsync → lib/api/client.ts │
                    │  axios instance, VITE_API_BASE_URL           │
                    └───────────────┬──────────────────────────────┘
                                    │ JSON  (/api/v1/*)
                    ┌───────────────▼──────────────────────────────┐
                    │ FastAPI app  (backend/app/main.py)           │
                    │  middleware, outermost → innermost:           │
                    │   CORSMiddleware                              │
                    │   RequestContextMiddleware  (id + access log) │
                    │   RateLimitMiddleware       (per-IP, in-proc) │
                    │   BodySizeLimitMiddleware   (32 KiB)          │
                    │  register_exception_handlers(app)             │
                    │  routers: health, prediction, advice,         │
                    │   fare_calendar, airlines, routes, history,   │
                    │   model_info, route_optimizer, anomaly,       │
                    │   alerts (+notifications), eco                │
                    └───┬───────────────┬──────────────┬───────────┘
                        │               │              │
             ┌──────────▼──────┐ ┌──────▼───────┐ ┌────▼─────────────┐
             │ services/       │ │ ModelService │ │ Database          │
             │ prediction      │ │  singleton   │ │  SQLAlchemy engine│
             │ explanation     │ │  joblib load │ │  pool 5 + 5       │
             │ advice          │ │  once at     │ │  pre-ping,        │
             │ fare_calendar   │ │  startup     │ │  recycle 1800s    │
             │ route_optimizer │ │              │ │ repositories/     │
             │ anomaly         │ │ Phase 3      │ │  prediction, alert│
             │ alert           │ │ pipeline +   │ │  anomaly, eco     │
             │ eco             │ │ conformal +  │ │                   │
             │ notification    │ │ SHAP         │ │ Alembic 0001→0003 │
             └─────────────────┘ └──────────────┘ └───────────────────┘
```

### Layering actually observed

1. **Routers** parse/validate with Pydantic and delegate. No SQL and no model code in route bodies
   (checked across all 13 router modules).
2. **Services** own the business rules; each service receives `(settings, model_service, database)`.
3. **Repositories** (`database/*_repository.py`) own SQLAlchemy queries; services do not build queries.
4. **ModelService** is the only path to the artifact. `predict()` and `explain()` are the only entry
   points; SHAP explanations live in `ExplanationService` with a bounded LRU cache (256 entries).
5. **Cross-cutting** concerns are middleware, not decorators, so an early middleware rejection still
   carries `X-Request-ID` and an access-log line.

## Findings (prioritised)

Severity: **H** = correctness/security impact, **M** = reliability or cost, **L** = hygiene.

| # | Sev | Finding | Evidence | Decision |
|---|---|---|---|---|
| 1 | H | `/docs`, `/redoc`, `/openapi.json` were served unconditionally, including in production | `main.py` `docs_url="/docs"` hardcoded | **Fixed** in Phase 17: production hides them unless `EXPOSE_API_DOCS=true` (`config.docs_enabled`, 4 tests) |
| 2 | H | Bandit `B324` high: `hashlib.sha1` used for the alert dedup key | `alert_service._dedup_key` | **Fixed**: `usedforsecurity=False`; digest value unchanged, so stored dedup keys stay valid |
| 3 | M | Bandit `B101`: `assert best is not None` in `AlertService._estimate_for` disappears under `python -O` | `alert_service.py:122` | **Fixed**: explicit `RuntimeError` guard |
| 4 | M | Rate-limit prefix `"/api/v1/predict"` also matches `"/api/v1/predictions"` (history), so history shares the prediction bucket | `main.py` `protected_prefixes`; observed 429 on `/predictions` during the Phase 17 probe | **Documented, not changed** — over-limiting is conservative, not a hole; changing it alters observed limits and needs a product decision |
| 5 | M | Route optimizer performs 54 sequential model estimates per request (6 carriers × 9 route pairs) instead of batching | cProfile: `optimize → 54 × _estimate → 54 × ModelService.predict`, 5.32 s cumulative under profiler | **Measured, not changed** — batching would touch the prediction path; risk outweighs a latency win in this phase. Numbers in `MODEL_SERVING_PERFORMANCE.md` |
| 6 | M | `ExplanationService` caches by input, so repeated identical requests return in ~39 ms while a cold SHAP call costs ~186 ms p50 / 442 ms p95 | Phase 17 measurements | **Documented** — bounded cache, correct (not stale) by construction; a cold-cache surprise for a new itinerary is a capacity-planning fact, not a bug |
| 7 | M | Rate-limit state is in-process, so the effective limit multiplies by worker count; no shared store abstraction exists yet | `RateLimitMiddleware._hits` dict | **Design documented** in `RATE_LIMITING_ENGINEERING.md`; not implemented (Redis absent, distributed behaviour unverifiable) |
| 8 | M | Shared API key is the only identity. Every key holder sees all prediction history; alerts are scoped by `sha256("alerts:"+key)` rather than by a user record | `middleware.require_api_key`, `alert_service.owner_key_for`, `/predictions` router | **Documented limitation**, no fake auth introduced; design in `AUTH_SECURITY_ENGINEERING.md` |
| 9 | L | Two settings sources overlap: root `.env` (ENVIRONMENT, DATABASE_URL, PERSISTENCE_ENABLED) and `backend/.env`; `pydantic-settings` reads both, last wins | `Settings.model_config.env_file` | **Documented** in `ENVIRONMENT_CONFIGURATION_REPORT.md`. Not changed: the resolution order is working and relied on by tests |
| 10 | L | `Settings.extra="ignore"` silently accepts misspelled variables | `config.py` | **Mitigated** by `deploy/scripts/preflight_production_env.py`, which warns on unknown names |
| 11 | L | Fare calendar is the slowest non-optimizer endpoint (p50 275 ms) because it evaluates one estimate per `days_left` window | Phase 17 benchmark | **Documented**; the window set is a product parameter, not an inefficiency to hide |
| 12 | L | `starlette` deprecation warnings for `HTTP_422_UNPROCESSABLE_ENTITY` | pytest warnings summary (56 warnings) | **Documented**; upgrading Starlette is a dependency decision, not a Phase 17 change |

### Checked and found clean

- **No circular imports** between routers, services, repositories and `core` (import graph walked from
  `backend/app/main.py`; `services/*` import each other only through `reference_data` helpers).
- **No duplicated business logic**: the fare/interval formatting lives in each service's `_estimate`
  helper by design (different response shapes), but the arithmetic comes from one place —
  `ModelService.predict` result and `conformal.json`.
- **No missing indexes** on the hot paths: `prediction_history` has an index on `created_at` and a
  unique `request_id`; the intelligence tables carry unique keys on their natural identifiers
  (verified in the offline PostgreSQL DDL, see `DATABASE_ENGINEERING_REPORT.md`).
- **No synchronous I/O hidden in async routes**: every route is `async def` and the blocking model /
  database calls run through the same code path the tests exercise; the load happens once at startup,
  not per request.
- **No repeated model loading**: one `ModelService` per app instance, loaded in the lifespan; a failed
  load leaves the app degraded and `/ready` 503 instead of crash-looping.
- **Consistent error envelope**: `core/exceptions.py` produces `{error: {code, message, details?}}`
  for validation, HTTP, model-unavailable and unhandled errors; middleware answers its own 413/429/500
  with the same shape.

## Evidence

- Route inventory from the running service: `GET /openapi.json` → 30 operations (2 intentional 404s in
  the smoke run, see `artifacts/phase_17/smoke_phase17.txt`).
- Profile: `artifacts/phase_17/logs/profile_optimizer_phase17.txt`,
  `artifacts/phase_17/logs/profile_optimizer_app_frames.txt`.
- Static scans: `artifacts/phase_17/logs/bandit_backend.txt`.

## Limitations of this audit

- It is a static and runtime read of one machine. PostgreSQL, Docker, Redis and Caddy are absent, so
  their integration behaviour is *documented as unverified*, never claimed.
- No load test beyond 8 concurrent clients was run, and no memory profiling tool (tracemalloc /
  memray) was used; memory figures are therefore absent rather than estimated.
- The frontend bundle was not analysed with a bundle-size tool; the Vite build output is the only
  size evidence.

## Remaining work

Deferred to a future phase with real infrastructure: distributed rate limiting, per-user identity,
batched route-optimizer estimation, and a load test at the target concurrency.
