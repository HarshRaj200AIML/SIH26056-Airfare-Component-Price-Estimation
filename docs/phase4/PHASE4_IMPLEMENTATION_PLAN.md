# Phase 4 — Implementation Plan: Backend Development & ML Integration

**Project:** SIH 2026 / SIH26056 — Airfare Component, Price Estimation
**Phase:** 4 — Production-ready backend, serving the Phase 3 model
**Status:** plan (this document was written before implementation; the final state is recorded in
`PHASE4_FINAL_REPORT.md`)

---

## 1. What exists already (inspected, not assumed)

| Asset | Verified value |
|---|---|
| Phase 3 model | `models/phase3/best_model.joblib` — Random Forest, 8.3 MB |
| `model_metadata.json` | `model_version=phase3-v1.0.0`, `selected_model_key=random_forest`, test MAE **2,613.2787**, R² **0.953121**, validation MAE 2,773.1972 |
| `model_metrics.json` | same metrics plus all candidate rows |
| `feature_schema.json` | 20 model features (13 numeric + 7 categorical) → 75 encoded; 6 airlines, 6 cities, 30 directional routes, 6 day-slots, 2 cabins |
| `conformal.json` | Mondrian per-cabin: Business ₹9,971.65 (78.39% coverage), Economy ₹1,871.15 (83.42%), overall 81.92% at nominal 80% |
| Inference contract | `src/inference/predict.py` → `FarePredictor` (loads model, validates, builds features via Phase 2 builders, returns conformal interval) |
| Test suites | 34 Phase 2 + 35 Phase 3 = **69 passing** |
| Environment | Python 3.12.3, `.venv`, 8 vCPU, no Docker daemon, no PostgreSQL server |

The reported Phase 3 figures (MAE ₹2,613.28, R² 0.9531, LightGBM ₹2,596.22, 69 tests) all match the
artefacts on disk. They are re-stated, not re-derived, in Phase 4 docs.

## 2. Non-negotiable constraints from this environment

1. **No Docker daemon** → images cannot be built or run here. Dockerfile and `docker-compose.yml` will
   be written and *syntax-validated* (`docker compose config`), and this limitation is reported, not
   papered over.
2. **No PostgreSQL server** → the PostgreSQL-specific path cannot be executed here. The schema is
   dialect-neutral (SQLAlchemy types + Alembic), migrations are executed against SQLite to prove they
   run, and the Postgres path is shipped with its verification gap documented.
3. **Model never retrained in a request.** Loading happens once at startup; every request reuses it.
4. **No duplicated preprocessing.** The API calls `FarePredictor`, which owns validation, feature
   construction and interval logic. The API adds transport concerns only.

## 3. Architecture

```
backend/
├── app/
│   ├── main.py                  # create_app(), lifespan, middleware, routers
│   ├── api/routes/              # health, prediction, airlines, routes, history, model_info
│   ├── core/                    # config, logging, exceptions, middleware, rate limiting
│   ├── schemas/                 # Pydantic request/response contracts
│   ├── services/                # model_service, prediction_service, explanation_service
│   ├── database/                # connection, models, repository
│   └── utils/                   # validators, feature-name mapping
├── alembic/                     # migration environment + versions
├── tests/                       # pytest + TestClient (SQLite)
├── Dockerfile, docker-compose.yml, .dockerignore, .env.example, requirements.txt
```

Layering rule: **routes → services → (model | database)**. Routes hold no ML logic and services hold no
HTTP logic, so both remain testable in isolation.

## 4. Model integration

* `ModelService` is constructed once in the FastAPI lifespan and stored on `app.state`.
* It wraps the existing `FarePredictor` (no new loader, no new preprocessing path).
* Compatibility validation at startup: artefacts present; pipeline exposes `prep` + `model` steps; the
  schema's 20 features equal `MODEL_FEATURES`; conformal file parseable with per-cabin widths.
  A structural failure marks the model unavailable (readiness fails loudly); a version mismatch with
  `EXPECTED_MODEL_VERSION` is logged and surfaced as a warning rather than silently accepted.
* Loading failures are caught and stored; the API still starts so `/health` can report the reason
  instead of crash-looping.

## 5. Database

* PostgreSQL via SQLAlchemy 2.x, Alembic migration `0001_create_prediction_history`.
* Table `prediction_history`: `id`, `request_id` (unique), airline, source_city, destination_city,
  duration_hours `Numeric(5,2)`, stops `SmallInteger`, days_left `SmallInteger`, cabin, predicted_fare
  `Numeric(12,2)`, lower_bound / upper_bound `Numeric(12,2)`, model_version, latency_ms
  `Numeric(10,3)`, created_at `TIMESTAMP WITH TIME ZONE`.
* Persistence is **best-effort at write time**: a database outage must not deny a user a prediction. It
  is **strict at readiness time**: `/ready` returns 503 when the required database is unreachable.
* History endpoints paginate and return 503 when the database is down.

## 6. API surface (v1)

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Service banner + docs links |
| GET | `/health` | Process health + model status |
| GET | `/ready` | Readiness: model + database |
| POST | `/api/v1/predict` | Fare estimate + conformal interval |
| POST | `/api/v1/predict/explain` | SHAP attribution for one input |
| GET | `/api/v1/airlines` | Supported airlines |
| GET | `/api/v1/routes` | Supported directional routes (filterable) |
| GET | `/api/v1/cabins` | Cabins + their interval widths |
| GET | `/api/v1/stops` | Supported stop categories |
| GET | `/api/v1/predictions` | Paginated history |
| GET | `/api/v1/predictions/{id}` | One record |
| GET | `/api/v1/model-info` | Model card data (no paths, no secrets) |

## 7. Security plan

Pydantic validation on every boundary; ORM-only queries (no string SQL); CORS from an env allowlist;
request body size cap; per-IP token-bucket rate limit on prediction endpoints; optional API key for
history endpoints; generic error bodies without stack traces; `.env.example` with placeholders only.

**Documented gap:** this is a single-tenant prototype. There are no user accounts, so history is a
shared namespace guarded by an optional shared key. Per-user ownership is explicitly deferred.

## 8. Testing plan (backend)

Startup/health/readiness; model loading and compatibility; valid prediction; interval correctness;
explanation; 11 invalid-input classes; catalog endpoints; model-info; database insert/list/get +
migration execution; database-unavailable behaviour; model-unavailable behaviour; reproducibility;
error-body shape; OpenAPI availability. Existing Phase 2/3 suites must continue to pass unchanged.

## 9. Performance plan

Measure, do not estimate: model load time, `/predict` p50/p95 over N sequential requests, throughput,
`/explain` latency (cold and warm cache), and a database insert+read round trip. SHAP is isolated to
`/explain` and cached, so the hot prediction path stays lightweight.

## 10. Documentation plan

`BACKEND_ARCHITECTURE.md`, `API_DOCUMENTATION.md`, `DATABASE_SCHEMA.md`, `MODEL_INTEGRATION.md`,
`SECURITY_REPORT.md`, `TESTING_REPORT.md`, `DEPLOYMENT_GUIDE.md`, `PHASE4_FINAL_REPORT.md`.

## 11. Preserved limitations (carried into every doc and response)

* No departure date, no booking timestamp → no weekday, month, season or holiday claims; `days_left` is
  the only booking-window signal.
* No chronological or future-date accuracy claim.
* Not a live airline fare; the response says so on every prediction.
* Known weakness: **Hyderabad–Bangalore** (Phase 3 test MAE ₹10,503.19, bias +₹10,170.18, n=1,450) and
  **Business cabin over-prediction** (+₹956.84). Both are exposed in `/api/v1/model-info` and in the
  monitoring plan.

## 12. Execution order

1. Core layer (config, logging, exceptions, middleware) → 2. schemas → 3. model/database services →
4. routes + app factory → 5. Alembic migration → 6. tests (SQLite) → 7. Docker + env files →
8. benchmarks → 9. documentation.

Each step is executed and verified before the next is recorded as complete.
