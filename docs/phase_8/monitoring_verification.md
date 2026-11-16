# Stage 10 — Monitoring and Alerting

**Result: instrumentation PASS; alert destination NOT RUN** (no monitoring account, no host). Nothing
below is claimed as live.

## 1. Signals the application already emits

| Signal | Where | Format |
|---|---|---|
| Liveness | `GET /health` | JSON `{"status":"ok"}` |
| Readiness | `GET /ready` | 200 only when the model is loaded and the DB answers; 503 otherwise |
| Request log line | stdout via `RequestContextMiddleware` | under `LOG_JSON=true`: JSON with `time`, `level`, `logger`, **`request_id`**, `method`, `path`, `status`, `duration_ms`, `client` |
| Model load | startup log | `model_loaded version=phase3-v1.0.0 family=bagging in 1.70s` |
| Startup summary | startup log | `startup_complete model_status=ready version_match=True persistence_enabled=True` |
| Rate limiting | warning log | `rate_limited client=… path=…` |
| Predicted fares | **not logged** | deliberately: predictions are user data, only the row in PostgreSQL holds them |
| Container health | compose `healthcheck` on `api` (`curl -fsS /ready`) | Docker restarts an unhealthy container |
| Edge access logs | Caddy | JSON to stdout |

Verified on this host: `/ready` 200 in 4.8 ms; JSON log lines carry a per-request `request_id` that is
also returned in the `X-Request-ID` response header; no request body or API key is logged (grep of the
runtime log for the key returns nothing).

## 2. Baselines to alert against (measured, not guessed)

| Metric | Baseline | Warning | Critical |
|---|---|---|---|
| `/ready` success | 200 within 5 ms | 3 consecutive failures | 5 consecutive failures (5 min) |
| `/predict` p50 / p95 | 35 ms / 50 ms at 1–5 users | p95 > 250 ms for 5 min | p95 > 800 ms for 5 min |
| `/predict/explain` p95 | ≈ 140–300 ms | > 600 ms | > 1.5 s |
| 5xx rate | 0 % | > 2 % over 5 min | > 10 % over 5 min |
| Rate-limited share | 0 % | > 5 % of requests | sustained 429s for 10 min |
| DB connections | 2 workers × pool (≤ 10 each) | > 60 % of provider limit | > 85 % |
| Host CPU | 93 % of **one** core at 50 concurrent users | > 75 % of 2 vCPU for 10 min | > 90 % |
| Host RAM | 2 × ~352 MiB workers + edge | > 80 % | > 90 % |
| Disk | 40 GB volume, DB small | > 70 % | > 85 % (backups + logs are the growth) |
| Container restarts | 0 | 1 in 15 min | 3 in 15 min (crash loop) |
| Model load failure | never | any `startup_complete model_status=…` ≠ ready | container cannot become ready |

Note on the rate limiter: it is **per worker**, so the effective public limit is
`RATE_LIMIT_PER_MINUTE × workers`. Alert on 429 rate, not on the configured number.

## 3. What to install (no account required for the command, only for the destination)

Minimum viable monitoring for this deployment (both options are provider-free):

```bash
# 1. external uptime monitor — one HTTP check, latency stored, alert on 3 failures
#    target: https://<domain>/ready   interval: 60 s   expected: 200 and body {"status":"ready"}

# 2. host-level metrics + alerting, self-hosted, on the VPS
#    node_exporter for CPU/RAM/disk, cAdvisor for container metrics, Prometheus + Alertmanager
#    (or the provider's built-in metrics if the VPS has them)

# 3. log retention: compose already caps json-file logs at 20 MB × 5 per service;
#    ship to the provider's log drain or Loki if retention beyond that is needed
```

Alertmanager rules matching §2 (warning/critical pairs) and the incident steps below.

## 4. Incident response (the runbook the alerts point at)

1. **Readiness failing** → `docker compose logs --tail=100 api`; look for `model_loaded` absent, a
   `ValidationError` (misconfiguration), or DB connection errors. Check `pg_isready` against the DSN.
2. **Crash loop** → the container exits before ready: most likely `API_KEY` unset in production (now a
   deliberate fail-fast) or an unreachable database. The startup log names the cause without printing
   secrets.
3. **Latency spike** → check worker count and CPU; a single worker at 100 % is the documented ceiling
   (72 req/s). Scale vertically first; the model costs ~350 MiB per worker.
4. **DB saturated** → check for a missing index or an idle-in-transaction session; the page is small
   (`prediction_history`, 4 indexes).
5. **Rollback** → re-deploy the previous image tag (`IMAGE=<previous> docker compose up -d --no-deps
   api`), which the production workflow automates; a migration is **not** reversed.
6. **Data loss** → restore the most recent `pg_dump` (see `backup_restore_report.md`), then re-run the
   readiness and prediction smoke tests.

## 5. Status

| Item | State |
|---|---|
| Structured logs with request ids, no secrets | ✅ verified |
| Health/readiness probes suitable for external checks | ✅ verified |
| Baselines documented from real measurements | ✅ |
| Alert rules authored with warning/critical thresholds | ✅ (this document) |
| Alert destination configured and fired once | ⛔ **NOT RUN** — needs a monitoring account and a live host |
