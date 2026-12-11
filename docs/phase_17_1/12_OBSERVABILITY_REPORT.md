# 12 — Observability Report

## Scope

`/health`, `/ready`, request-id generation/propagation, error consistency, startup validation, degraded
dependency reporting, and log safety after the Phase 17.1 middleware changes.

## Baseline

- `/` and `/health` always answer 200 while the process lives, and report model + database status with
  `status: ok|degraded`.
- `/ready` is strict: 200 only when the model is loaded and (if persistence is enabled) the database
  probe answers; otherwise 503 with a message naming the failing dependency.
- `RequestContextMiddleware` assigns or propagates `X-Request-ID`, echoes it, and writes one access
  line with method, path, status, duration and client address.

## Work performed

1. Verified the endpoints on the restarted process: `/` 200, `/health` 200, `/ready` 200,
   `/docs` 200 (development).
2. Confirmed request-id behaviour on success **and** on rejection: a 401 from the history dependency
   still carries `X-Request-ID`, and a supplied id is echoed unchanged (new test).
3. Confirmed the access log line now reports the **resolved** client (proxy-trust aware) rather than a
   proxy address, and still contains only method/path/status/duration/client.
4. Confirmed the degraded paths are covered by tests: unreachable database and missing model
   directory start the app and report `degraded`/503 rather than crashing or lying.
5. Re-checked that unhandled exceptions become a generic `500 INTERNAL_ERROR` carrying the request id,
   with no traceback or internal message in the body.

## Exact results

| Check | Result | Evidence |
|---|---|---|
| `/` banner | 200, service/version/environment/uptime | smoke run |
| `/health` | 200 `status: ok`, model `loaded: true`, database `ok` | smoke run |
| `/ready` | 200 after model load (≈ cold start, then immediate) | smoke run, `uvicorn_8011.log` |
| `/ready` when model missing | 503 "Model is not loaded…" | `test_health.py` |
| `/ready` when database unreachable | 503 "Database is unreachable…" | `no_db_client` fixture tests |
| `/health` with database down | 200 but `status: degraded` (deliberate: liveness, not readiness) | `test_health.py` |
| Request id generated | `X-Request-ID` present on every response, including 401/404/429 | `test_phase17_1_auth.py` |
| Request id propagated | Supplied id echoed verbatim | same |
| Access log fields | method, path, status, duration_ms, client — no headers, bodies or keys | `middleware.py` |
| 500 hygiene | `INTERNAL_ERROR`, no traceback, no internal detail | `test_security.py` |
| Startup validation | production + no `API_KEY` → refuses to boot with an actionable message | `test_config_env.py` |
| Serialised logs | `LOG_JSON=true` supported; compose sets it in production | config/compose review |

## Files modified

- `backend/app/core/middleware.py` — access-log `client=` now uses `resolve_client_ip`.
- `backend/app/main.py` — passes `trusted_proxy_networks` to both middlewares (no endpoint change).

## Tests executed

| Command | Exit | Result |
|---|---|---|
| `python artifacts/phase_17_1/smoke_routes.py` | 0 | 24/24 routes 200 (health, ready, docs, openapi included) |
| `pytest backend/tests` | 1 | 274 passed / 10 skipped / 1 accepted failure (includes health and reliability tests) |

## Evidence

- `artifacts/phase_17_1/logs/smoke_routes.txt`
- `artifacts/phase_17_1/logs/uvicorn_8011.log`
- `artifacts/phase_17_1/logs/pytest_backend.txt`

## Limitations

- No metrics endpoint, no tracing, no log aggregation: observability is structured application logs
  plus health probes only. There is no alerting on `ratelimit` or `degraded` transitions.
- Log rotation is delegated to Docker (`max-size 20m`, `max-file 5`); it was not exercised.
- Log redaction is established by inspection of the log statements (there are few and none include
  request data), not by a runtime scan of captured logs under adversarial input.
- `/health` reporting 200 while degraded is intentional and documented, but a naive load balancer
  pointing at `/health` instead of `/ready` would route traffic to a degraded instance.

## Remaining work

Add Prometheus-style metrics (request count/latency by route, rate-limit rejections, limiter backend
errors, model load state) and alert on `/ready` 503; document that orchestrators must probe `/ready`.
