# Phase 4 — Deployment Guide

Two supported paths: **local (venv + SQLite or PostgreSQL)** and **Docker Compose (API + PostgreSQL)**.

> **Environment note, stated up front.** The sandbox used for Phase 4 has **no Docker daemon** and **no
> PostgreSQL server**. Everything in §2 and §3 was executed and verified here; §4 was validated
> syntactically only (`docker compose config`), and §6/§7 list exactly what that leaves unverified.

---

## 1. Prerequisites

| Requirement | Version used |
|---|---|
| Python | 3.12.3 |
| Phase 2/3 artefacts | `models/phase3/` present (`best_model.joblib` + 3 JSON files) |
| PostgreSQL | 16 (production) · SQLite is fine for local development |
| Docker + Compose | Docker 24+, Compose v2 (for the container path) |

The model artefacts must be present in the image/repository. The API refuses to serve (503) without them
and says so at `/health`.

## 2. Local run (verified)

```bash
# 1. dependencies
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt

# 2. (optional) configure — copy the example and edit
cp backend/.env.example backend/.env

# 3. create the database schema
ALEMBIC_DATABASE_URL=sqlite:///./airfare_dev.db \
  ./.venv/bin/python -m alembic -c backend/alembic.ini upgrade head

# 4. run
DATABASE_URL=sqlite:///./airfare_dev.db PERSISTENCE_ENABLED=true \
  ./.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Verified output on start:

```
INFO  [alembic.runtime.migration] Running upgrade  -> 0001_create_prediction_history, create prediction_history
INFO:     Application startup complete.
```

```bash
curl -s localhost:8000/ready
# {"ready":true,"checks":{"model":{"status":"ready","loaded":true,"load_seconds":1.131,...},
#  "database":{"status":"ok","dialect":"sqlite","latency_ms":0.98,"required":true}},
#  "message":"Service is ready to serve predictions."}
```

## 3. PostgreSQL (local or remote)

```bash
createdb airfare
export DATABASE_URL='postgresql+psycopg2://airfare:********@localhost:5432/airfare'
./.venv/bin/python -m alembic -c backend/alembic.ini upgrade head   # runs 0001
./.venv/bin/python -m uvicorn backend.app.main:app --port 8000
```

Use a dedicated role limited to `CONNECT`, `USAGE`, `SELECT`, `INSERT` on `prediction_history` (and DDL
only during migration). The application never issues DDL at runtime.

## 4. Docker Compose

```bash
cp backend/.env.example backend/.env
# edit backend/.env: set POSTGRES_PASSWORD (required) and CORS_ORIGINS
docker compose --env-file backend/.env -f backend/docker-compose.yml up --build
```

What the compose file provides:

* `db` — `postgres:16-alpine`, named volume `pgdata`, `pg_isready` healthcheck;
* `api` — built from `backend/Dockerfile` with **build context = repository root** (so `src/` and
  `models/` are inside the image), `depends_on: db: condition: service_healthy`, port `${API_PORT}:8000`,
  `curl /ready` healthcheck;
* `backend/docker-entrypoint.sh` runs `alembic upgrade head` before starting uvicorn, so migrations are
  applied on every start (idempotent, advisory-locked for concurrent replicas);
* `POSTGRES_PASSWORD` uses `${POSTGRES_PASSWORD:?...}` — compose **fails fast** rather than defaulting to
  a known password.

Validated here: `docker compose -f backend/docker-compose.yml config` → parsed successfully (73 lines
expanded), with no literal credentials in the rendered config.

Stop / clean:

```bash
docker compose -f backend/docker-compose.yml down            # stop, keep data
docker compose -f backend/docker-compose.yml down -v         # stop and delete the volume
```

## 5. Configuration reference

All settings are environment variables (or `.env`), read by `backend/app/core/config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | label shown in `/` and `/health` |
| `APP_VERSION` | `1.0.0` | reported API version |
| `LOG_LEVEL` | `INFO` | DEBUG/INFO/WARNING/ERROR/CRITICAL |
| `LOG_JSON` | `false` | one JSON object per log line |
| `MODEL_DIR` | `models/phase3` | artefact directory (relative → repo root) |
| `REPORTS_DIR` | `reports/phase3` | source of `known_weaknesses` |
| `EXPECTED_MODEL_VERSION` | `phase3-v1.0.0` | mismatch → warning, not failure |
| `EXPLANATION_CACHE_SIZE` | `256` | SHAP cache entries (0 disables) |
| `DATABASE_URL` | postgres DSN | SQLAlchemy URL |
| `PERSISTENCE_ENABLED` | `true` | `false` → no writes, history returns 503 |
| `DB_ECHO` | `false` | SQL logging |
| `DB_CONNECT_TIMEOUT` | `5` | seconds |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000` | comma list or JSON array |
| `API_KEY` | *(empty)* | enables `X-API-Key` on `/predictions` |
| `RATE_LIMIT_PER_MINUTE` | `120` | `0` disables |
| `MAX_REQUEST_BYTES` | `32768` | body cap |
| `RUN_MIGRATIONS` | `true` (container) | entrypoint migration toggle |

## 6. Operational endpoints

| Probe | Use |
|---|---|
| `GET /health` | liveness + dependency snapshot (always 200 while alive) |
| `GET /ready` | readiness for load balancers: 503 until model **and** DB are usable |
| `GET /docs` / `/redoc` | interactive documentation |

Suggested probe timings: `liveness` every 30 s (`/health`), `readiness` every 10 s (`/ready`),
`start_period` 20–25 s (model load ≈1.1 s plus interpreter start).

## 7. Deployment verification checklist

Run after every deployment (nothing here is optional):

1. `curl -s $HOST/ready | jq -e '.ready == true'`
2. `curl -s $HOST/health | jq '.model.version_match'` → `true`
3. `curl -s $HOST/api/v1/model-info | jq '.version'` → expected Phase 3 version
4. `POST /api/v1/predict` with the canonical payload → `estimated_fare ≈ 3390.58` (same artefacts)
5. `GET /api/v1/predictions?limit=1` → 200 with a row after step 4 (proves DB writes)
6. `alembic -c backend/alembic.ini current` → `0001_create_prediction_history`
7. `docker compose ... ps` → `db` healthy, `api` healthy

## 8. Not verified in this environment

| Item | Reason | What to do on a real host |
|---|---|---|
| `docker build` / image run | no Docker daemon | build, then check `/ready` and non-root `ps aux` |
| Compose `up` end-to-end (API ↔ PostgreSQL) | no daemon, no server | run §4 and the §7 checklist |
| PostgreSQL migrations, pooling, `TIMESTAMPTZ` | no server | run §3 then §7 items 6–7 |
| TLS / reverse proxy | out of app scope | terminate TLS, add HSTS, restrict `/docs` |
| Multi-worker rate limiting | in-process limiter | use one worker or a shared limiter |

## 9. Scaling notes

* The model is ~8.3 MB in RAM and single-row inference is ~32 ms, so a single worker serves ~26 req/s
  (measured). Start with 2–4 uvicorn workers behind a proxy; each worker loads its own copy of the model
  (≈1.1 s startup, ~100 MB RSS).
* SQLite serialises writes; use PostgreSQL for anything beyond a demo (measured write cost 2.6 ms).
* `/explain` is cached in-process per worker; a shared cache would help only at high explain volume.
