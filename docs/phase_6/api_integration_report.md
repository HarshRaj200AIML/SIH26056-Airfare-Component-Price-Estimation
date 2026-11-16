# Phase 6 — API Integration Report

**Result: 41 / 41 checks passed, 0 failed, 0 errored.**

- Suite: `qa/api_contract.py` (httpx, real HTTP against real processes)
- Machine-readable evidence: `docs/phase_6/evidence/api_contract_results.json`, `api_contract_results.xml`
- Re-run: `bash qa/start_servers.sh start && ./.venv/bin/python qa/api_contract.py`

## 1. Endpoint inventory (from the served OpenAPI schema, not from memory)

`GET /openapi.json` reports **12 paths**:

| Method | Path | Verified |
|---|---|---|
| GET | `/` | ✅ service card, disclaimer, docs links; no `name` key |
| GET | `/health` | ✅ liveness + model + database status |
| GET | `/ready` | ✅ 200 ready / 503 not ready |
| GET | `/api/v1/airlines` | ✅ 6 carriers |
| GET | `/api/v1/routes` | ✅ 30 directional routes, `source` filter |
| GET | `/api/v1/cabins` | ✅ cabins + interval widths |
| GET | `/api/v1/stops` | ✅ 3 stop categories |
| POST | `/api/v1/predict` | ✅ ₹3,390.58 [1,519.43, 5,261.73] |
| POST | `/api/v1/predict/explain` | ✅ SHAP + additivity |
| GET | `/api/v1/predictions` | ✅ pagination, filters, API key |
| GET | `/api/v1/predictions/{prediction_id}` | ✅ 200 / 404 |
| GET | `/api/v1/model-info` | ✅ metrics, no filesystem/DSN leakage |

## 2. How degraded modes were made real

Five differently-configured uvicorn instances (no simulation, no monkeypatching):

| Port | Configuration | Purpose |
|---|---|---|
| 8010 | PostgreSQL, `RATE_LIMIT_PER_MINUTE=0`, no API key | main contract |
| 8011 | PostgreSQL, `RATE_LIMIT_PER_MINUTE=3` | 429 + `Retry-After` |
| 8012 | PostgreSQL, `API_KEY=phase6-test-key` | 401 / 200 on key |
| 8013 | `DATABASE_URL` → closed port 59999 | database unavailable |
| 8014 | `MODEL_DIR=/nonexistent/models` | model unavailable |

## 3. Coverage by category

| Category | Checks | Passed |
|---|---|---|
| health & docs (incl. OpenAPI, root, ready) | 5 | 5 |
| catalog endpoints | 5 | 5 |
| predict (schema, values, interval, request id) | 2 | 2 |
| predict validation (18 negative cases) | 18 | 18 |
| explain | 2 | 2 |
| history (pagination, filters, 404, 422) | 3 | 3 |
| auth | 1 | 1 |
| rate limit | 1 | 1 |
| degraded (DB down, model down) | 2 | 2 |
| CORS | 1 | 1 |
| concurrency | 1 | 1 |
| **Total** | **41** | **41** |

### Validation cases exercised (all rejected with the correct code)

Unknown origin city · unknown destination · unsupported airline · invalid cabin · invalid stops ·
missing field · `null` value · negative `days_left` · `days_left=60` (outside model support →
`OUT_OF_SUPPORT`) · `days_left=400` (outside schema → `VALIDATION_ERROR`) · wrong data types ·
malformed JSON (422) · wrong content type (422) · body > `MAX_REQUEST_BYTES` (413) · same origin and
destination · non-positive duration · duplicate/extra fields handled per schema.

### Positive-path facts

- Estimate for Delhi→Mumbai, IndiGo, Economy, non-stop, `days_left=15`: **₹3,390.58**,
  interval **₹1,519.43 – ₹5,261.73** (80 % nominal, 81.92 % measured coverage).
- `X-Request-ID` is echoed when supplied and generated otherwise; every error body carries the same
  `request_id` as the header.
- SHAP additivity on that input: `21047.50 + 944.20 − 18601.12 = 3390.58`, Δ ≤ ₹0.05 (asserted).
- 20 concurrent predictions all returned 200 and all 20 rows were persisted (asserted by re-reading
  history).
- `/api/v1/model-info` contains no model path, DSN, host, user or environment variables.

### Degraded behaviour (measured, not assumed)

| Scenario | `/health` | `/ready` | `/predict` | `/predictions` |
|---|---|---|---|---|
| Database unreachable (:8013) | 200 `degraded`, `database.status=unavailable` | 503 | **200**, `persisted:false`, warning `PERSISTENCE_UNAVAILABLE` | 503 `DATABASE_UNAVAILABLE` |
| Model missing (:8014) | 200 `degraded`, `model.status=unavailable` | 503 | 503 `MODEL_UNAVAILABLE` | normal (DB path unaffected) |
| Rate limit exceeded (:8011) | 200 | 200 | 429 + `Retry-After` | 429 |

## 4. Error envelope

Two documented shapes, both consistent under stress:

```jsonc
// model/category error
{"success": false, "request_id": "…", "error": {"code": "UNKNOWN_CATEGORY",
 "message": "…", "details": {"field": "source_city", "allowed": ["Delhi", …]}}}

// schema error (FastAPI validation)
{"success": false, "request_id": "…", "error": {"code": "VALIDATION_ERROR",
 "message": "…", "details": {"fields": [{"field": "days_left", "message": "…", "type": "…"}]}}}
```

No stack trace, SQL fragment, file path, or driver message appeared in any of the 41 checks.

## 5. CORS

Allowlist only (`CORS_ORIGINS`). Verified: an allowed origin receives `access-control-allow-origin` and
preflight succeeds; a foreign origin receives no ACAO header. No wildcard with credentials.

## 6. Defects found through this suite

- **D2 (High, fixed):** the two error shapes above were not both handled by the frontend form. The
  contract suite is what exposed the divergence; the fix is in `PredictionForm` with a regression test.
- **Contract note:** `/` does not return a `name` field. Any consumer expecting `name` would break;
  this was checked rather than assumed, and the frontend does not depend on it.

## 7. Known gaps in this report

- Rate limiting was verified on a **single process**; multi-worker behaviour is untested and is
  documented as a limitation.
- Authentication is a single shared key, not user identity; authorization boundaries could not be
  tested because none exist in Phase 4's design.
