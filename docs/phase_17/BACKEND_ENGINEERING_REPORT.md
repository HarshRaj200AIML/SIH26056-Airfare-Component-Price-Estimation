# Phase 17 — Backend Engineering Report

## Scope

FastAPI application quality: router/service separation, dependency injection, Pydantic validation,
session lifecycle, transaction boundaries, error envelope consistency, async/sync correctness,
resource cleanup, connection handling, API versioning and OpenAPI consistency — plus the model-serving
call path as seen from the routers.

## Baseline

244 passed, 10 skipped, 1 accepted failure (`backend/tests test_model_loading.py::test_model_info_has_no_paths_or_secrets`),
Alembic head `0003_phase12_16_integration`, API on `127.0.0.1:8011`, SQLite persistence.

Re-verified at the start of Phase 17 (before any change):

```text
backend/tests -q -rs   →  244 passed, 10 skipped, 1 failed in 148.52s   exit 1
```

## Work performed

### 1. Endpoint review (all 30 operations, 13 routers)

Every route was read and exercised. Result of the review:

| Area | Finding |
|---|---|
| Router bodies | No SQL, no model calls, no business arithmetic. Each body validates a schema and calls one service method. |
| Dependency injection | `app.state.<service>` set in the lifespan; routers pull from `request.app.state`. One model instance and one engine per process. |
| Validation | Every request model sets `extra="forbid"` and explicit length/range bounds; invalid input returns `422` in the standard error envelope (verified live: `422` on a missing `airline`). |
| Sessions | Repositories open a session per operation (`database.session()`), no session is shared across requests, and `database.dispose()` runs on shutdown. |
| Transactions | Writes commit inside the repository call; a failed write rolls back with the session context manager. No endpoint mixes two commits in one request. |
| Async correctness | Routes are `async def` and call blocking model/DB code directly. This is correct for a single-worker dev server but blocks the event loop under `uvicorn --workers 1` + concurrency; measured concurrency cost is in `MODEL_SERVING_PERFORMANCE.md`. Not changed: wrapping in a thread pool changes latency and needs a load test. |
| Response shapes | All success responses use typed `response_model` schemas; all errors use `{error:{code,message,details}}`. |
| Versioning | One prefix (`/api/v1`) from `settings.api_v1_prefix`; no route hardcodes it. |
| OpenAPI | Schema generated at runtime; now gated in production (see below). |

### 2. Changes made

Only two behaviour-relevant backend changes were made. Both are in
`backend/app/services/alert_service.py`; both preserve the API contract.

**(a) `B324` — weak-hash finding on the alert dedup key**

```python
# before
return hashlib.sha1(raw.encode()).hexdigest()[:48]
# after
return hashlib.sha1(raw.encode(), usedforsecurity=False).hexdigest()[:48]
```

Why: the dedup key is `sha1(alert_id|type|round(estimate)|day)` — an identifier, never a password or
signature. Bandit flags SHA-1 as high severity because it is broken as a *security* hash. Marking the
call `usedforsecurity=False` states the intent, clears the finding, and **does not change a single
digest byte**, so existing dedup rows keep matching.

**(b) `B101` — `assert` in production code**

```python
# before
assert best is not None
return best[0], best[1], best[2], best[3]
# after
if best is None:  # pragma: no cover - the catalog always carries at least one carrier
    raise RuntimeError("no_carrier_estimates_for_alert")
return best[0], best[1], best[2], best[3]
```

Why: `python -O` strips asserts. In that mode the old code would have raised `TypeError: 'NoneType'
object is not subscriptable` on an invariant violation; the guard fails with a greppable message
instead. The branch is unreachable with a valid catalog, so no request changes behaviour.

### 3. Production documentation exposure (security-adjacent, recorded here for the route surface)

`create_app` now takes the documentation URLs from configuration:

```python
docs_enabled = settings.docs_enabled          # settings.expose_api_docs or not is_production
docs_url="/docs" if docs_enabled else None
redoc_url="/redoc" if docs_enabled else None
openapi_url="/openapi.json" if docs_enabled else None
```

Development is unchanged (`/docs` 200, Swagger still the local workflow). Production now serves the
schema only with `EXPOSE_API_DOCS=true`. Details and tests: `SECURITY_HARDENING_REPORT.md`.

### 4. Reviewed and deliberately not changed

| Candidate change | Why it was rejected |
|---|---|
| Batch the 54 route-optimizer estimates | Touches the prediction path that the Phase 3 contract freezes; would need its own correctness proof. Measured and documented instead. |
| Move blocking model calls to a thread pool | Changes concurrency and latency; unverifiable benefit without a load test at target concurrency. |
| Split `/api/v1/predict` prefix so history is not rate-limited | Over-limiting is conservative; the current limit is a documented product value. |
| Replace `extra="ignore"` with `"forbid"` in Settings | Would break deployments that carry leftover Phase 8 variables (`.env.example` documents several). Preflight warns instead. |
| Add a second settings layer for Redis | Redis is absent; an unused setting violates the "no invented variables" rule. |

## Files modified

| File | Change |
|---|---|
| `backend/app/services/alert_service.py` | SHA-1 `usedforsecurity=False`; assert → explicit guard |
| `backend/app/core/config.py` | `expose_api_docs: bool \| None` + `docs_enabled` property |
| `backend/app/main.py` | Documentation URLs gated by `settings.docs_enabled` |
| `backend/tests/test_phase17_hardening.py` | **New** — 4 tests for the documentation gate |
| `backend/.env.example` | Documents `EXPOSE_API_DOCS` |
| `deploy/.env.production.example` | Documents `EXPOSE_API_DOCS=false` |
| `deploy/scripts/preflight_production_env.py` | `EXPOSE_API_DOCS` added to the accepted-name set |

Backups: `artifacts/phase_17/backups/{alert_service.py,config.py,main.py}.20261126_122352.bak`,
`artifacts/phase_17/backups/env.production.example.*.bak`.

## Tests executed

```text
# targeted, after the changes
pytest backend/tests/test_phase17_hardening.py backend/tests/test_phase14_alerts.py -q
→ 20 passed in 22.33s   exit 0

# full suite, after the changes
pytest backend/tests -q -rs
→ 248 passed, 10 skipped, 1 failed in 57.11s   exit 1
```

The 4 extra passes are the new hardening tests (244 → 248). The failure is the same accepted Phase 3
assertion; the 10 skips are the PostgreSQL tests (no server). Evidence:
`artifacts/phase_17/logs/phase17_backend_pytest.txt` (before),
`artifacts/phase_17/logs/phase17_backend_pytest_after.txt` (after).

## Evidence

- `artifacts/phase_17/logs/phase17_backend_pytest.txt` — 244/10/1, exit 1, 148.52 s
- `artifacts/phase_17/logs/phase17_backend_pytest_after.txt` — 248/10/1, exit 1, 57.11 s
- `artifacts/phase_17/logs/bandit_backend.txt` — before fix: 1 high + 1 low
- `artifacts/phase_17/smoke_phase17.txt` — 30-route live smoke, 413, 422, CORS, request-id echo

## Limitations

- No PostgreSQL server, so every "database" statement in this report is true for SQLite only.
- The 1 failure is accepted and intentionally not fixed; it asserts that the model-info response does
  not leak filesystem paths, and its Hyderabad-weak-segment expectation does not hold for this
  artifact. Removing or weakening it is forbidden by the Phase 17 rules.
- Async correctness was reasoned about and measured, not proven with a load test beyond 8 clients.

## Remaining work

Thread-offload or batch inference behind a measured benchmark; a per-route rate-limit policy; and a
PostgreSQL run of the same suite once a server exists.
