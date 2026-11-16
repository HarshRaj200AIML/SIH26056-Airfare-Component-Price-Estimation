# Phase 7 — Backend Deployment

**Status: verified in production mode on this host (equivalent runtime). Public cloud deployment is
BLOCKED — no provider credentials; Docker daemon unavailable. See §7.**

Runtime under test: `uvicorn backend.app.main:app --workers 2 --host 127.0.0.1 --port 8100` with
`ENVIRONMENT=production`, `LOG_JSON=true`, PostgreSQL 16.2, `API_KEY` set, rate limit 120/min,
`CORS_ORIGINS=http://127.0.0.1:4173,http://localhost:4173`.

## 1. Production settings actually applied and observed

| Requirement | Implementation | Evidence |
|---|---|---|
| No dev reload | `--workers 2`, no `--reload` | 2 worker processes; no reloader in `ps` |
| Production ASGI server | uvicorn (installed via `backend/requirements.txt`), `uvicorn[standard]` for uvloop/httptools | startup log `Application startup complete.` |
| Environment flag | `ENVIRONMENT=production` | `/` and `/health` report environment; image sets `APP_ENV=production` |
| Structured logs | `LOG_JSON=true` → one JSON object per line with `timestamp, level, logger, request_id, message` | `/tmp/phase7_api.log` |
| Request IDs | middleware generates/echoes `X-Request-ID`; every log line carries it; errors return it | `request_id=a2a443ce…` on predict log + response |
| Model loaded once per worker | startup loads joblib, asserts version `phase3-v1.0.0` | `model_loaded … in 1.16s`, `startup_complete model_status=ready version_match=True` |
| Migrations | `backend/alembic/env.py` + entrypoint runs `alembic upgrade head` in the image | Table present after upgrade; Phase 6 fix committed |
| Connection pool | SQLAlchemy pool with `pool_pre_ping`, connect timeout 5 s | `database_engine_created dialect=postgresql…` |
| Readiness / liveness | `/health` (liveness, always 200 with component status) and `/ready` (503 when a dependency is down) | `/ready` = 200 healthy; = 503 with DB down (Phase 6 evidence) |
| Rate limit | `RATE_LIMIT_PER_MINUTE=120` in-process token bucket, 429 + `Retry-After` | contract suite case on :8011 |
| Body size cap | `MAX_REQUEST_BYTES=32768` → 413 | contract suite case |
| API key | `API_KEY` enforced on `/api/v1/predictions*` with `secrets.compare_digest` | `history without key: 401`, `with key: 200` |
| CORS | allowlist, no wildcard, no credentials | allowed origin returns ACAO; `https://evil.example` returns none |
| Error handling | typed exceptions → stable envelope `{success, request_id, error{code,message,details}}`, generic 500 handler | 18 validation cases + degraded-mode checks |
| Graceful shutdown | uvicorn SIGTERM handling drains in-flight requests | not exercised in a container (see Docker report) |

## 2. Production-critical defect found and fixed

`CORS_ORIGINS` supplied as a comma-separated string (exactly what `docker-compose.yml` sets) crashed
the app at import time:

```
pydantic_settings.exceptions.SettingsError: error parsing value for field "cors_origins"
```

Cause: `pydantic-settings` JSON-decodes `list[str]` env values before validators run.
Fix: `Annotated[list[str], NoDecode]` + JSON-aware comma splitting (`backend/app/core/config.py`).
Regression tests: `backend/tests/test_config_env.py` (4 tests) — backend suite **114 passed**; ruff clean.

## 3. Endpoint verification on the deployed runtime

| Endpoint | Result |
|---|---|
| `GET /health` | 200, `status=ok`, `model=ready`, `database=ok` |
| `GET /ready` | 200 |
| `GET /api/v1/model-info` | 200, `phase3-v1.0.0`, test MAE ₹2,613.28, R² 0.9531 |
| `POST /api/v1/predict` | 200, Delhi→Mumbai IndiGo Economy ₹3,390.58 [₹1,519.43, ₹5,261.73], `persisted=true` |
| `POST /api/v1/predict` (Business) | 200, Mumbai→Delhi Vistara Business ₹32,143.45, `persisted=true` |
| `POST /api/v1/predict/explain` | 200, 12 contributions, additivity `₹21,047.50 + ₹27,250.60 − ₹16,154.66 = ₹32,143.44 ✓` |
| `GET /api/v1/predictions` | 401 without key, 200 with key, rows returned |
| Latency observed | predict `duration_ms=113.41` (server-side request time) on first request after start; steady-state p50 ≈ 35 ms measured in Phase 6 |

## 4. Multi-worker behaviour and its limits

- Two workers each load the model (~350 MiB RSS each) and each keep their own in-process rate limiter.
  Effective limit = `RATE_LIMIT_PER_MINUTE × workers`. Across replicas it multiplies again.
- The explanation cache (`EXPLANATION_CACHE_SIZE=256`) is per worker, so the cache hit rate halves with
  two workers. That is a throughput trade-off, not a correctness issue.
- **Recommendation before scaling out**: externalise rate limiting (Redis/edge) and keep workers ≤
  available cores; a 1 vCPU instance should run exactly one worker.

## 5. Authentication / ownership limitation (unchanged, still true)

History is a single namespace protected by one shared key. There is no user identity, so
`/api/v1/predictions/{id}` cannot enforce per-user ownership. This is documented in the UI and in
`docs/phase_7/environment_configuration.md`; it is a Phase 8 product decision, not a deployment tweak.

## 6. Deploying to a real host (commands, not yet executed)

```bash
# build the artefact-carrying image
docker build -f backend/Dockerfile -t <registry>/sih26056-api:<sha> .
# required env at the platform: DATABASE_URL, API_KEY (secret), CORS_ORIGINS, ENVIRONMENT=production,
# LOG_JSON=true, RATE_LIMIT_PER_MINUTE, MAX_REQUEST_BYTES, EXPECTED_MODEL_VERSION
# then: run alembic upgrade head as a release step, assert prediction_history exists, start uvicorn
curl -fsS https://<api-host>/ready
```

## 7. Blocker record

Public deployment requires (a) a provider account with payment/verification and (b) either Docker
access or a platform that builds from a Dockerfile. Neither is available here: the socket is
`root:docker` with `NoNewPrivs: 1`, and no provider credentials exist. Reproducing this document on a
host with credentials changes every "not verified" item in §1 into a recorded result; the commands in
§6 are the exact steps.
