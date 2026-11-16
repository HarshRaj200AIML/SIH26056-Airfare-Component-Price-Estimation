# Phase 4 — Final Report: Production-Ready Backend Development

**Project:** SIH 2026 · SIH26056 · Airfare Component — Price Estimation
**Phase:** 4 — Backend development and ML integration
**Status:** **COMPLETE** for everything this environment can execute. Two items are explicitly
unverified — container runtime and PostgreSQL — and are reported as such, not claimed.

**Executed:** 2026-11-15 · Python 3.12.3 · 8 vCPU · no Docker daemon · no PostgreSQL server

---

## 1. Architecture implemented

```
backend/
├── app/
│   ├── main.py                create_app() factory, lifespan, middleware, routers, OpenAPI
│   ├── api/routes/            health · prediction · airlines · routes · history · model_info
│   ├── core/                  config · logging · exceptions · middleware
│   ├── schemas/               prediction (requests) · response (responses + catalogs + history)
│   ├── services/              model_service · prediction_service · explanation_service
│   ├── database/              connection · models · repository
│   └── utils/                 validators (stop/cabin/slot normalisation, feature-name mapping)
├── alembic/                   env.py + versions/0001_create_prediction_history.py
├── scripts/benchmark.py       measured performance harness
├── tests/                     102 tests
├── Dockerfile · docker-entrypoint.sh · docker-compose.yml · .env.example
└── requirements.txt · requirements-dev.txt
```

Strict layering — routes handle transport, services handle behaviour, `database/` owns SQL, and the ML
path is delegated wholesale to the Phase 3 `FarePredictor`. Details: `BACKEND_ARCHITECTURE.md`.

## 2. Technologies used

| Layer | Choice | Version |
|---|---|---|
| Web framework | FastAPI | 0.163.1 |
| ASGI server | Uvicorn | 0.54.0 |
| Validation | Pydantic / pydantic-settings | 2.14.3 |
| ORM | SQLAlchemy | 2.1.8 |
| Migrations | Alembic | 1.20.1 |
| Database (target) | PostgreSQL | 16 (not available here; SQLite used for verification) |
| ML runtime | scikit-learn 1.9.1, joblib, pandas 3.1.1, numpy 2.5.4, shap 0.54.1 | from Phase 3 |
| Tests | pytest 8 + FastAPI TestClient (httpx 0.28.1) | — |
| Quality | ruff 0.6+, black 24+ | clean |
| Containers | Docker + Compose v2 | compose 2.40.3 (CLI only) |

No Phase 3 dependency was upgraded; the backend was added alongside it.

## 3. Endpoints implemented

| Method | Path | Verified |
|---|---|---|
| GET | `/` | ✅ live |
| GET | `/health` | ✅ live |
| GET | `/ready` | ✅ live (200 healthy, 503 when model/DB down) |
| POST | `/api/v1/predict` | ✅ live |
| POST | `/api/v1/predict/explain` | ✅ live |
| GET | `/api/v1/airlines` | ✅ live |
| GET | `/api/v1/routes` (+ filters) | ✅ live |
| GET | `/api/v1/cabins` | ✅ live |
| GET | `/api/v1/stops` | ✅ live |
| GET | `/api/v1/predictions` (paginated) | ✅ live |
| GET | `/api/v1/predictions/{id}` | ✅ live |
| GET | `/api/v1/model-info` | ✅ live |
| GET | `/docs`, `/redoc`, `/openapi.json` | ✅ live |

## 4. Database schema

`prediction_history` (PostgreSQL): `id`, `request_id` (unique), `airline`, `source_city`,
`destination_city`, `duration_hours NUMERIC(5,2)`, `stops SMALLINT`, `days_left SMALLINT`,
`cabin`, `predicted_fare NUMERIC(12,2)`, `lower_bound`, `upper_bound`, `model_version`,
`latency_ms NUMERIC(10,3)`, `created_at TIMESTAMPTZ`; indexes on `request_id` (unique), `airline`,
`created_at`; CHECKs `days_left >= 1`, `predicted_fare > 0`. Full DDL: `DATABASE_SCHEMA.md`.

Migration `0001_create_prediction_history` **executed successfully** here (SQLite):
`Running upgrade -> 0001_create_prediction_history`. Version row verified.

## 5. ML integration details

* One load at startup — measured **1.131 s** for the 8.3 MB Random Forest + schema + conformal.
* Reused for every request (object identity asserted by a test).
* Structural compatibility gates: pipeline steps present, schema features == `MODEL_FEATURES`,
  categories declared. Any failure → model unavailable, `/ready` 503, precise reason in `/health`.
* Preprocessing is **not** reimplemented: `PredictionService → ModelService → FarePredictor`.
  Parity with Phase 3 is a test criterion, not an assumption.
* Single-row serving tuning: forest `n_jobs` 2 → 1 at load, **48.75 ms → 32.16 ms**, predictions
  bit-identical.
* Conformal intervals used as-is (Mondrian per cabin): Economy ±₹1,871.15, Business ±₹9,971.65.
* SHAP `TreeExplainer`, lazily built, per-input LRU cache, attributions aggregated to the 20 source
  features, additive in rupees (verified ±₹1).

## 6. Sample API requests and responses (real)

**Prediction**

```bash
curl -s -X POST localhost:8000/api/v1/predict -H 'Content-Type: application/json' \
 -d '{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,
      "stops":"zero","days_left":15,"cabin":"Economy"}'
```

```json
{"success": true,
 "request_id": "b0166a3f0a6347819c794681f9cf674c",
 "prediction": {"estimated_fare": 3390.58, "currency": "INR",
                "lower_bound": 1519.43, "upper_bound": 5261.73,
                "interval_nominal_coverage": 0.8, "interval_empirical_coverage_pct": 81.92,
                "interval_method": "split conformal (Mondrian by cabin)",
                "interval_note": "model-error bounds from split conformal prediction, not a guaranteed airfare range"},
 "model": {"name": "Random Forest", "version": "phase3-v1.0.0", "family": "bagging",
           "algorithm": "random_forest"},
 "resolved_inputs": {"airline": "IndiGo", "cabin": "Economy", "source_city": "Delhi",
                     "destination_city": "Mumbai", "duration": 2.17, "stops": 0, "days_left": 15,
                     "departure_slot": "Morning", "arrival_slot": "Afternoon"},
 "warnings": ["DEPARTURE_SLOT_DEFAULTED to Morning", "ARRIVAL_SLOT_DEFAULTED to Afternoon"],
 "disclaimer": "Model estimate from historical dataset patterns — not a live airline quotation. …",
 "persisted": true, "created_at": "2026-11-15T11:54:37.950260Z",
 "message": "Estimated airfare generated successfully."}
```

**Explanation** (top 5): baseline ₹21,047.50; cabin −₹9,122.73; duration −₹2,900.15; stops −₹1,301.18;
`is_nonstop` −₹1,264.05; `is_low_cost` −₹1,200.11; positives ₹944.20; negatives −₹18,601.12 →
**₹3,390.58** exactly.

**Validation error**

```json
{"success": false,
 "error": {"code": "UNKNOWN_CATEGORY",
           "message": "airline='Emirates' is not a category the model was trained on",
           "details": {"field": "airline", "allowed": ["Air India","AirAsia","Go First","IndiGo",
                       "SpiceJet","Vistara"], "count_allowed": 6}},
 "status": "validation_error", "request_id": "3f350b52550c48a3b9911c9c1e05a13a"}
```

## 7. Actual test results

```
$ ./.venv/bin/python -m pytest backend/tests -q
102 passed in 7.15s

$ ./.venv/bin/python -m pytest tests -q
69 passed in 7.43s
```

**171 tests, 0 failures, 0 skips.** Backend suite: health 8, model loading 9, prediction 12,
validation 32, catalog 9, explanation 9, database 12, security 11. Ten real defects were found and fixed
during Phase 4 (`TESTING_REPORT.md` §3). Static analysis: `ruff check backend` → *All checks passed*;
`black --check backend` → *43 files unchanged*.

## 8. Actual performance benchmarks

Measured over loopback HTTP against a live uvicorn process (single worker, SQLite persistence enabled,
rate limiting disabled for the run). Raw data: `reports/phase4/benchmark.json`.

| Endpoint | n | mean | p50 | p95 | max | req/s |
|---|---:|---:|---:|---:|---:|---:|
| `GET /health` | 30 | 1.31 ms | 1.26 | 1.46 | 2.06 | 764.8 |
| `POST /predict` (sequential) | 200 | 37.89 ms | 35.38 | 50.12 | 124.26 | 26.4 |
| `POST /predict` (8 concurrent) | 160 | 223.38 ms | 215.13 | 323.98 | 341.82 | 23.4 |
| `POST /predict/explain` (cold) | 5 | 275.48 ms | 152.75 | 768.45 | 768.45 | 3.6 |
| `POST /predict/explain` (cached) | 30 | 34.40 ms | 31.57 | 48.39 | 66.50 | 29.1 |
| `GET /predictions?limit=50` | 30 | 4.74 ms | 3.32 | 5.65 | 42.52 | 210.8 |
| `GET /model-info` | 30 | 1.70 ms | 1.67 | 1.82 | 3.03 | 586.6 |

Latency decomposition for `/predict` (in-process, 100 iterations):

| Stage | Mean |
|---|---:|
| `build_features` (Phase 2 builders on 1 row) | 15.07 ms |
| `prep.transform` + forest predict (n_jobs=1) | ≈17 ms |
| SQLite insert + commit | 2.64 ms |

**Honest reading of these numbers:**

* the ~38 ms is **not** model inference — it is single-row pandas/sklearn dispatch. A batch endpoint or a
  pre-serialised numeric vector would cut it sharply; that is Phase 5 work, not a claim.
* throughput **does not improve under concurrency** (26.4 → 23.4 req/s) because SQLite serialises writes
  on this box; PostgreSQL should behave differently, but that was not measured here.
* `/explain` cold is ~5× a prediction and is cached; the p95 (768 ms) is the first call, which builds the
  SHAP explainer. In production, warm the explainer at startup if explain traffic matters.
* model startup **1.131 s**, memory footprint of the loaded pipeline ~100 MB RSS.

## 9. Security measures

Implemented and tested: strict Pydantic validation (`extra="forbid"`), ORM-only parameterised SQL
(injection payload rejected, table intact), CORS allowlist, 32 KiB body cap, per-IP sliding-window rate
limit (120/min) with `Retry-After`, optional `X-API-Key` on history, error responses without tracebacks
or internals, `/model-info` free of paths/DSNs, structured logging without bodies or secrets, non-root
container user, pinned dependencies, `.env.example` placeholders only.

**Gaps stated plainly:** no user accounts and no per-row ownership (single-tenant prototype); the rate
limiter is in-process so the limit multiplies with workers; no TLS at the app layer; `/docs` open unless
restricted at the proxy; no CVE scanning; no retention policy. Full threat table and hardening checklist:
`SECURITY_REPORT.md`.

## 10. Known limitations

1. **No departure date, no booking timestamp** in the training data → no weekday, month, season or
   holiday effect is modelled, and no chronological/future-date accuracy is claimed.
2. **Not a live fare.** Every response carries the disclaimer; the interval is model-error bounds, not a
   price guarantee.
3. **Route weakness preserved:** Hyderabad–Bangalore test MAE ₹10,503.19 with bias +₹10,170.18
   (n=1,450); Chennai–Bangalore ₹5,084.27. Both are exposed in `/model-info.known_weaknesses` and are the
   first thing the monitoring plan must watch.
4. **Cabin bias:** Business fares over-predicted by ₹956.84 on average (n=13,426). Intervals are wider
   there (±₹9,971.65) but the point estimate is systematically high.
5. **Single market / single window** (six metros, one 2022 collection): no transfer claims.
6. **No unseen-category extrapolation** — new carriers or cities require retraining.
7. **Prediction history is a shared namespace** (no accounts).
8. **Monitoring plan** (not yet automated): track the share of `Hyderabad-Bangalore` requests and their
   realised error; alert if Business predictions exceed 35% of volume (their errors dominate absolute
   loss); watch `days_left` distribution drift against the trained 1–49 range; watch `/ready`.
9. **Docker image and PostgreSQL path unverified** in this environment (see §12).

## 11. Deployment instructions

**Local (verified):**

```bash
./.venv/bin/pip install -r requirements.txt
ALEMBIC_DATABASE_URL=sqlite:///./airfare_dev.db ./.venv/bin/python -m alembic -c backend/alembic.ini upgrade head
DATABASE_URL=sqlite:///./airfare_dev.db ./.venv/bin/python -m uvicorn backend.app.main:app --port 8000
curl -s localhost:8000/ready        # {"ready":true,...}
```

**Docker Compose (syntax-validated only):**

```bash
cp backend/.env.example backend/.env     # set POSTGRES_PASSWORD + CORS_ORIGINS
docker compose --env-file backend/.env -f backend/docker-compose.yml up --build
```

The entrypoint runs `alembic upgrade head` before uvicorn; healthchecks gate `db` before `api`; the
PostgreSQL volume is persistent; no credentials are baked into any file. Full variable table, probe
timings and the post-deploy checklist: `DEPLOYMENT_GUIDE.md`.

## 12. Pending issues for Phase 5

**Blocking frontend work**

1. **Verify the container path on a machine with Docker**: `docker build`, `compose up`, `/ready`,
   non-root check. The image has never been executed.
2. **Verify PostgreSQL**: migrations, `TIMESTAMPTZ` round-trip, pool behaviour, advisory lock.
3. **Freeze the API contract** for the frontend: the response models are in `API_DOCUMENTATION.md`;
   generate a typed client from `/openapi.json` rather than hand-writing fetch calls.

**Frontend-facing requirements**

4. Render `disclaimer` verbatim on every result; never present the interval as a guarantee.
5. A route/cabin picker driven by `/airlines`, `/routes`, `/cabins`, `/stops` (not hard-coded lists).
6. A Shap-style waterfall from `/predict/explain` (`baseline_fare` → contributions → estimate).
7. A visible "known weakness" note for Hyderabad–Bangalore and premium cabins, fed by `/model-info`.
8. History UI needs the `X-API-Key` header (and a warning that the key grants the whole history).

**Engineering backlog**

9. Decide LightGBM vs Random Forest for serving (583 KB / 3.2 s train vs 8.3 MB / 102.5 s), with
   conformal recalibration if switched.
10. Batch prediction endpoint to eliminate per-row pandas overhead (measured: ~15 ms of the 38 ms).
11. Shared rate-limit store; `X-Forwarded-For` handling behind a trusted proxy.
12. Retention/purge job for `prediction_history`; add `user_id` when accounts arrive.
13. Warm the SHAP explainer at startup if explain traffic is expected (removes the 768 ms p95).
14. Dependency CVE scanning in CI; add the backend suites to CI alongside the Phase 2/3 suites.
