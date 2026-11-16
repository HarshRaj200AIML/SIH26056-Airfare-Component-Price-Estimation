# Phase 4 — Backend Architecture

**Stack:** Python 3.12.3 · FastAPI 0.163.1 · Pydantic 2.14.3 · SQLAlchemy 2.1.8 · Alembic 1.20.1 ·
Uvicorn 0.54.0 · PostgreSQL 16 (target) · pytest 8 + httpx TestClient · ruff 0.6 · black 24

---

## 1. Layering

```
                    HTTP
                     │
        ┌────────────▼────────────┐
        │  middleware             │  request id, access log, body cap, rate limit, CORS
        └────────────┬────────────┘
        ┌────────────▼────────────┐
        │  api/routes/*           │  transport only: parse, call a service, return a model
        └────────────┬────────────┘
        ┌────────────▼────────────┐
        │  services/*             │  model_service · prediction_service · explanation_service
        └──────┬──────────────┬───┘
               │              │
   ┌───────────▼───┐   ┌──────▼──────────┐   ┌─────────────────────┐
   │ database/*    │   │ Phase 3 model   │   │ src/ (Phase 1–3)    │
   │ connection    │   │ FarePredictor   │   │ feature builders,   │
   │ models        │   │ + SHAP          │   │ preprocessing       │
   │ repository    │   └─────────────────┘   └─────────────────────┘
   └───────────────┘
```

Rules that keep it maintainable:

* **Routes hold no ML and no SQL.** They validate with Pydantic, fetch a service from `app.state`,
  and return a typed response model.
* **Services hold no HTTP.** They raise domain errors (`AppError` subclasses, `PredictionError`) which
  the exception handlers translate into status codes.
* **One preprocessing path.** `PredictionService` calls `FarePredictor`, which owns validation, feature
  construction and interval logic from Phase 3. The API never rebuilds features itself, so serving
  cannot silently drift from training.
* **One loader.** `ModelService.load()` runs exactly once, inside the lifespan.

## 2. Directory map

```
backend/
├── app/
│   ├── main.py                     create_app(), lifespan, middleware wiring, routers
│   ├── api/routes/
│   │   ├── health.py               / , /health , /ready
│   │   ├── prediction.py           POST /predict , POST /predict/explain
│   │   ├── airlines.py             GET /airlines
│   │   ├── routes.py               GET /routes , /cabins , /stops
│   │   ├── history.py              GET /predictions , /predictions/{id}
│   │   └── model_info.py           GET /model-info
│   ├── core/
│   │   ├── config.py               Settings (env/.env), path resolution
│   │   ├── logging.py              request-id filter, text/JSON formatters
│   │   ├── exceptions.py           AppError hierarchy + handlers
│   │   └── middleware.py           request context, body cap, rate limit, API key dependency
│   ├── schemas/                    prediction.py (requests) · response.py (responses)
│   ├── services/                   model_service.py · prediction_service.py ·
│   │                               explanation_service.py
│   ├── database/                   connection.py · models.py · repository.py
│   └── utils/validators.py         stop/cabin/slot normalisation, feature-name mapping
├── alembic/                        env.py + versions/0001_create_prediction_history.py
├── scripts/benchmark.py            measured performance harness
├── tests/                          103 tests (conftest + 6 modules)
├── Dockerfile · docker-entrypoint.sh · docker-compose.yml · .env.example
└── requirements.txt · requirements-dev.txt
```

## 3. Request lifecycle (`POST /api/v1/predict`)

1. **CORS** answers preflight; **RequestContextMiddleware** assigns `X-Request-ID` (or propagates the
   caller's) and starts the timer.
2. **BodySizeLimitMiddleware** rejects a declared body over `MAX_REQUEST_BYTES` with 413.
3. **RateLimitMiddleware** applies a sliding-window limit to `/api/v1/predict*` (429 with `Retry-After`).
4. **FastAPI validation** coerces the JSON into `PredictionRequest` (types, ranges, cross-field rules).
5. **`PredictionService.estimate`** calls `ModelService.predict` → `FarePredictor.predict` →
   validate → build features (Phase 2 builders) → pipeline → conformal interval.
6. **Best-effort persistence**: `PredictionRepository.create` inside `Database.session()`. A failure
   logs, sets `persisted=false` and appends `PERSISTENCE_UNAVAILABLE` — the user still gets a fare.
7. **Response model** `PredictionResponse` is serialised; the access log line records method, path,
   status, duration and client, and the request id is echoed in the header.

## 4. Startup / shutdown

`create_app()` builds the app; the **lifespan** does the work:

```
ModelService.load()      # ~1.13 s measured for the 8.3 MB Random Forest
Database()               # lazy engine; no connection until first use
ExplanationService(...)  # created only if the model loaded (SHAP built on first /explain)
PredictionService(...)   # wired into app.state
```

A model failure is **caught and stored** (`status="failed"`, `error="FileNotFoundError: ..."`), so the
process still starts and `/health` can explain the problem instead of crash-looping. On shutdown the
engine is disposed.

## 5. Configuration

`Settings` (pydantic-settings) reads environment variables or `.env`, with relative paths resolved
against the repository root. Everything configurable is listed in `DEPLOYMENT_GUIDE.md`; nothing is
hard-coded except immutable domain facts (the Phase 3 model version default, the stop labels accepted by
the Phase 3 inference contract).

## 6. Error model

One shape for every failure:

```json
{"success": false,
 "error": {"code": "UNKNOWN_CATEGORY", "message": "...", "details": {...}},
 "status": "validation_error",
 "request_id": "3f350b52550c48a3b9911c9c1e05a13a"}
```

| Source | Status | Code |
|---|---|---|
| Pydantic schema failure | 422 | `VALIDATION_ERROR` |
| Phase 3 predictor rejection | 422 | `MISSING_FIELD`, `UNKNOWN_CATEGORY`, `OUT_OF_SUPPORT`, `INVALID_NUMBER`, `INVALID_VALUE`, `SAME_CITY`, `INVALID_PAYLOAD` |
| Model not loaded | 503 | `MODEL_UNAVAILABLE` |
| Database unreachable (history) | 503 | `DATABASE_UNAVAILABLE` |
| Explanation unavailable | 503 | `EXPLANATION_UNAVAILABLE` |
| Missing/wrong API key (history) | 401 | `UNAUTHORIZED` |
| Oversized body | 413 | `PAYLOAD_TOO_LARGE` |
| Rate limit | 429 | `RATE_LIMITED` |
| Unknown route | 404 | `NOT_FOUND` |
| Anything unexpected | 500 | `INTERNAL_ERROR` (logged with traceback, never returned) |

## 7. Middleware ordering (outermost → innermost)

`CORS → RequestContext → RateLimit → BodySizeLimit → routes`

`RequestContext` sits **outside** the limiters deliberately: an early 413/429 must still carry a
request id and produce an access-log line. (This was found empirically — the first build had the order
reversed and 429 responses showed `request_id: "-"`.)

## 8. Logging

* One line per request: `request method=… path=… status=… duration_ms=… client=…`.
* Domain events with the same request id: `prediction_ok`, `validation_failure`, `model_loaded`,
  `persistence_failed`, `rate_limited`, `app_error`, `unhandled_exception`.
* `LOG_JSON=true` switches to one JSON object per line for log shippers.
* Never logged: API keys, passwords, `DATABASE_URL`, request bodies at INFO level, or full headers.

## 9. Testing architecture

`conftest.py` builds **real** apps: a real Alembic migration runs against a temporary SQLite file, so
the SQL path is exercised without mocking. Fixtures cover four deployment shapes:

| Fixture | Purpose |
|---|---|
| `client` | session-scoped healthy app + migrated SQLite DB |
| `isolated_client` | fresh DB per test (pagination, body-size) |
| `no_db_client` | persistence enabled, database unreachable (port 1) |
| `no_model_client` | model directory missing → degraded startup |
| `rate_limited_client` | `RATE_LIMIT_PER_MINUTE=2` |

## 10. Deliberate non-goals

No authentication system, no user accounts, no background workers, no caching layer beyond the SHAP
cache, no WebSocket/streaming. Each is either a Phase 5 concern or unjustified for a single-tenant
prototype; they are listed with rationale in `SECURITY_REPORT.md` and the final report.
