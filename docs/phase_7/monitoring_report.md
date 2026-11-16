# Phase 7 — Monitoring & Observability

**Implemented: structured JSON logs with request correlation, health/readiness probes, and measured
baselines with thresholds. Not implemented: hosted dashboards/alerts (no monitoring account available).**

## 1. What the application already exposes (verified)

| Signal | Where | Observed |
|---|---|---|
| Liveness + component status | `GET /health` | `{status, model{status,version}, database{status}, uptime_seconds}`; `ok` when both are up, `degraded` otherwise |
| Readiness | `GET /ready` | 200 when ready, **503** with per-check detail when a dependency is down |
| Structured request log | stdout, `LOG_JSON=true` | one line per request: `timestamp, level, logger, request_id, message` with `method, path, status, duration_ms, client` |
| Prediction audit line | logger `airfare.api.prediction` | `prediction_ok request_id=… fare=… latency_ms=… persisted=true` |
| Error lines | logger `airfare.api.errors` | `app_error code=UNAUTHORIZED message=…` with the same `request_id` |
| Correlation | `X-Request-ID` header | echoed if supplied, generated otherwise; appears in logs and in every error body |
| Startup validation | logger `airfare.api.model` / `airfare.api.app` | `model_loaded version=phase3-v1.0.0 in 1.16s`, `startup_complete model_status=ready version_match=True persistence_enabled=…` |

Sample line (production mode, this phase):

```json
{"timestamp":"2026-11-16T05:27:10.375Z","level":"INFO","logger":"airfare.api.middleware",
 "request_id":"93e3c8b6…","message":"request method=GET path=/health status=200 duration_ms=2.31 client=…"}
```

**Privacy:** logs contain no request bodies, no headers, no API keys, no coordinates of a user and no
prediction history contents — only method/path/status/duration/client and the generated request id.

## 2. Baselines from measured data (Phase 6 load tests)

| Metric | Baseline | Alert threshold (suggested) |
|---|---|---|
| `/predict` latency | p50 35 ms, p95 50 ms at 1–5 users | warn > 250 ms p95 for 5 min; page > 800 ms p95 |
| `/predict/explain` latency | median 140 ms, p95 ≈ 300 ms at 10 users | warn > 600 ms p95 |
| `/predictions` latency | 5 ms idle, 200 ms at 50 users | warn > 400 ms p95 |
| Aggregate throughput | 22 req/s @10 users, 72 req/s @50 users (1 core) | — |
| Error rate | 0 % across 4,524 requests | page > 1 % over 5 min |
| CPU (API process) | 93 % of one core @50 users | warn > 80 % sustained → add worker |
| Memory (API process) | 352 MiB flat, persistence on | warn > 700 MiB per worker |
| Database availability | `/ready` 503 when unreachable | page immediately (2 consecutive probes) |
| Model load failure | readiness 503, `/predict` 503 `MODEL_UNAVAILABLE` | page immediately on deploy |
| Crash/restart | process exit | page on any unexpected restart |

Why these numbers: they come from `docs/phase_6/evidence/load/*` on 8 vCPU/15 GiB with one worker;
thresholds are set well above observed p95 so a single slow request does not wake anyone.

## 3. What to wire (provider not available here)

| Need | Option | Notes |
|---|---|---|
| Uptime + TLS expiry | platform health checks, UptimeRobot/Better Stack free tier | probe `/ready` (not just `/`), 60 s interval |
| Log aggregation | platform log drain → Loki/CloudWatch/Datadog | JSON already structured; index `request_id`, `status`, `duration_ms` |
| Metrics | Prometheus + Grafana (or platform metrics) | a `/metrics` exporter is **not implemented**; deriving from logs is sufficient at this scale |
| Error reporting | Sentry (Python + React SDKs) | not installed; the generic 500 handler already logs `request_id` so an incident can be traced |
| Database monitoring | managed Postgres metrics (connections, disk, slow queries) | pool is small; watch connection saturation before scaling workers |
| Synthetic journey | cron `POST /predict` + assert `estimated_fare` | catches "process up, model broken" which pure HTTP checks miss |

## 4. Incident response procedure

1. **Detect** — alert on `/ready` ≠ 200, error rate > 1 %, or p95 latency over threshold.
2. **Triage (≤5 min)** — `GET /health` and `/ready`; read the newest JSON log lines filtered by
   `status>=500`; capture the `request_id` of a failing user report.
3. **Classify**:
   - `database.status=unavailable` → DB outage/pool exhaustion; predictions still serve (degraded),
     history is 503.
   - `model.status=unavailable` → artefact missing/version mismatch → roll back the deployment.
   - high latency + high CPU → saturation; add a worker/replica, then externalise the rate limiter.
   - 5xx spike with healthy deps → new release bug → roll back to the previous image digest.
4. **Mitigate** — rollback first, analyse after. Rollback = redeploy previous image tag; migrations are
   additive (`0001`), so a rollback does not restore schema changes — the only migration is the initial
   table, which is safe.
5. **Communicate** — one status message: what is affected (prediction / history / whole site), what
   users see, ETA.
6. **Post-incident** — add a regression test or alert for the failure mode; record timeline and cause.

## 5. Not implemented (honest list)

- No hosted dashboard, no alert destination, no on-call rota.
- No `/metrics` endpoint (Prometheus scraping not wired).
- No synthetic canary job running on a schedule.
- Tracing is request-id based, not OpenTelemetry spans.
