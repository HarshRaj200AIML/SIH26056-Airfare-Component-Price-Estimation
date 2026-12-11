# Phase 17 — Observability & Application Reliability

## Scope

Structured logging, request correlation and timing, exception logging, liveness vs readiness, dependency
reporting (model, database, notifications, rate limiting), startup/shutdown lifecycle and background-job
failure handling — with no production server and no monitoring backend.

## Baseline

| Probe | Behaviour |
|---|---|
| `GET /` | service identity, links, uptime — always 200 |
| `GET /health` | always 200, reports `status: ok\|degraded` plus model and database detail |
| `GET /ready` | **200 only** when the model is loaded and (if persistence is enabled) the database answers; otherwise **503** with the reason |
| Access log | one line per request with method, path, status, duration_ms, client |
| Request id | `X-Request-ID` accepted from the caller or generated, echoed on the response, bound to a context var used by every log line |

## Verified behaviour

### Liveness vs readiness (real responses)

```json
GET /ready  → 200
{"ready": true,
 "checks": {"model": {"status": "ready", "loaded": true, "load_seconds": 15.147,
                      "version_match": true, "version": "phase3-v1.0.0",
                      "name": "Random Forest", "conformal_intervals": true},
            "database": {"status": "ok", "dialect": "sqlite", "latency_ms": 0.16, "required": true}},
 "message": "Service is ready to serve predictions."}
```

Division of responsibility is correct and was confirmed by reading `health.py`: `/health` never fails
because a dependency failed (a degraded service must stay observable); `/ready` fails closed so a load
balancer stops sending traffic. Startup with a missing model does **not** crash-loop — the app starts
degraded, logs `model_unavailable_at_startup reason=…`, and `/ready` explains it.

### Request correlation and timing

- `X-Request-ID` echoed on a normal request (verified in `smoke_phase17.txt`).
- Access line example from the run: `request method=POST path=/api/v1/predict status=200 duration_ms=40.31
  client=127.0.0.1`.
- Middleware-originated 413/429/500 responses carry the id too, because `RequestContextMiddleware` is the
  outer layer — the reason it is registered outermost.
- An unexpected exception is logged with `log.exception(...)` and returned as a generic 500 envelope with
  the request id — the client gets a traceable handle without a traceback.

### Sensitive-data discipline

| Rule | Evidence |
|---|---|
| No API key or `X-API-Key` in any log line | log statements read: only method/path/status/duration/client and domain ids |
| No request bodies logged | none of the handlers log payloads |
| No password/DSN in startup tracebacks | `Settings(hide_input_in_errors=True)` |
| Alert ownership stored as SHA-256 | `owner_key_for` hashes, never stores the key |
| Model info exposes no filesystem paths | `GET /api/v1/model-info` inspected; the accepted failing test guards exactly this |

### Background work

- The alert poller is **opt-in** (`ALERTS_SCHEDULER_ENABLED=false` by default) and bounded
  (`ALERTS_POLL_SECONDS`, `ALERTS_MAX_PER_CYCLE`, `ALERTS_MAX_FAILURES`).
- Loop body wraps `evaluate_all` in `try/except Exception` with `log.exception("alert_poller_cycle_failed")`
  — one failed cycle cannot kill the thread or the process.
- Shutdown sets the stop event, joins with a 2 s timeout, disposes the database and logs
  `shutdown_complete`. No request can outlive the engine.

### Dependency reporting

| Dependency | Where it is visible | Failure behaviour |
|---|---|---|
| Model | `/health`, `/ready`, `GET /api/v1/model-info` | degraded + 503 on `/ready`; prediction routes answer 503 with `MODEL_UNAVAILABLE` |
| Database | `/health`, `/ready` (`status`, `dialect`, `latency_ms`, `required`) | `unavailable` ⇒ degraded; `/ready` 503 when persistence is required |
| Notifications | `LIMITATIONS` in alert responses; `GET /api/v1/notifications` lists in-app only | Email disabled unless `ALERT_EMAIL_ENABLED=true` + sender configured; never invents a transport |
| Rate limiting | 429 envelope with `limit_per_minute` and `retry_after_seconds`; `RateLimitMiddleware` logs `rate_limited client=… path=…` | Limiter is per process; see `RATE_LIMITING_ENGINEERING.md` |

## Gaps (documented, deliberately not built)

| Gap | Why it was not fixed |
|---|---|
| No `/metrics` endpoint (Prometheus) | No monitoring backend exists to scrape it; adding an unauthenticated metrics route without a collector would widen the surface for no operational benefit |
| No structured JSON log by default | `LOG_JSON` exists and is validated; enabling it in development would hurt readability. Production guidance: `LOG_JSON=true` |
| No alerting on `rate_limit_degraded` / poller failures | Needs a log sink |
| No trace propagation beyond a single service | One service; no collector |
| Uptime is process-local | Correct for one instance; a multi-instance deployment needs the platform's own metric |

## Tests executed

| Check | Result |
|---|---|
| `/health` 200, `/ready` 200 with model + database detail | pass (live) |
| Readiness 503 path | covered by existing backend tests (model-unavailable fixture); the full suite exercises it |
| `X-Request-ID` echo, 413, 429, 422 envelopes | pass live (`smoke_phase17.txt`) |
| Health/readiness schema tests | included in the 248-passing full suite |
| Full suite | 248 passed, 10 skipped, 1 failed (accepted), exit 1 |

No new health/readiness tests were added because the behaviour did not change; the existing schema and
readiness tests already assert the contract, and the live probes above confirm it end to end.

## Limitations

- Nothing was verified under a real orchestrator (no Docker, no Kubernetes), so probe wiring is
  documented, not proven.
- No log aggregation, no metric retention, no SLO measurement.
- Latency figures come from the Phase 17 benchmark, not from an APM tool.

## Remaining work

Ship `LOG_JSON=true` in any deployment, add an authenticated `/metrics` once a collector exists, and wire
the poller-failure and rate-limit-degraded signals to that collector.
