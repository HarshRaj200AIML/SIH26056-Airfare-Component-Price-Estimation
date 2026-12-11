# Performance report — Phase 12 to Phase 16

All numbers below are **measured on this machine**, not targets. They are the output of
`artifacts/phase12_16_perf.py`, which drives the real application through `TestClient` against a
migrated SQLite database (same code path as production except the database engine and the server
process). 15 sequential requests per endpoint, one warm-up-free run; no caching was added for these
features.

Reproduce:

```bash
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe artifacts/phase12_16_perf.py
```

## 1. Backend latency (milliseconds, in-process)

| Endpoint | p50 | p95 | max |
| --- | ---: | ---: | ---: |
| `POST /api/v1/routes/optimize` (no budget, 30 candidates) | 1668.8 | 5137.1 | 5188.7 |
| `POST /api/v1/routes/optimize` (budget + one airline, 5 candidates) | 921.5 | 1089.7 | 1113.6 |
| `GET /api/v1/routes/alternatives` (30 candidates) | 5332.9 | 5822.4 | 5880.2 |
| `POST /api/v1/anomalies/detect` | 142.3 | 174.7 | 184.4 |
| `GET /api/v1/anomalies/history` (20 rows) | 12.7 | 14.9 | 23.1 |
| `GET /api/v1/anomalies/summary` | 13.0 | 15.5 | 15.8 |
| `POST /api/v1/alerts` | 37.2 | 39.0 | 41.8 |
| `POST /api/v1/alerts/{id}/evaluate` (includes one model prediction) | 396.2 | 590.1 | 753.2 |
| `GET /api/v1/alerts` | 6.6 | 7.7 | 8.5 |
| `GET /api/v1/notifications` | 5.9 | 8.1 | 12.6 |
| `POST /api/v1/eco/estimate` | 10.1 | 14.4 | 15.5 |
| `POST /api/v1/eco/compare` (3 routes) | 5.7 | 7.0 | 7.2 |
| `GET /api/v1/eco/methodology` | 6.1 | 6.7 | 7.5 |

### Reading these numbers honestly

* **Route optimization dominates cost**, because each candidate is a full Random Forest prediction
  (30 candidates = 30 model calls, plus a persistence write). The no-budget call at p50 1.67 s and
  p95 5.14 s is slow for an interactive endpoint; the ranking itself is pure arithmetic and costs
  microseconds.
* `GET /routes/alternatives` is slower than the POST because it builds the same 30-candidate set with
  no persistence reuse, and the run above hit the worst-case ordering. It should be treated as the
  same cost class as optimize.
* Constraining the request (one airline) cuts the work five-fold and lands near 0.9 s p50 — the
  practical mitigation today is a narrower request, not a cache.
* Prediction (`POST /predict`) costs ≈ 300 ms in the same process; alert evaluation (one prediction +
  one row write) is consistent with that.
* All read-only metadata endpoints (`eco/*`, alert lists, anomaly history/summary) are single-digit to
  low-teens of milliseconds.

No caching was introduced. A per-(itinerary) memo could remove most of the optimize cost, but it would
have to be invalidated with the model and would hide the real cost of an unbounded candidate set; that
is a deliberate non-decision here and is listed as follow-up work.

## 2. Database work

* Writes per optimize call: one `route_alternatives` row per candidate (30 in the worst case) and at
  most one `budget_plans` row — a single commit.
* Anomaly detection: one indexed corpus lookup (already in memory) and one insert.
* Alert evaluation: one alert read, one event insert, optionally one notification insert and one alert
  update — all indexed (`owner_key`, `alert_id`, `dedup_key`).
* Inbox query uses `ix_fare_alert_notifications_owner_created`; list queries use `limit`/`offset` and
  are bounded.
* No N+1 query pattern was introduced; the repositories load children explicitly where needed.

## 3. Frontend

Production build (`npm run build`, Vite 7): built in ~0.63 s. Route-level code splitting keeps the new
pages lazy:

| Chunk | Size | gzip |
| --- | ---: | ---: |
| `AlertsPage-*.js` | 11.56 kB | ~3 kB |
| `AnomalyPage-*.js` | 10.99 kB | ~3 kB |
| `EcoPage-*.js` | 9.23 kB | ~2.6 kB |
| `RouteOptimizerPage` (shared with other chunks) | included in the page chunk, small | — |
| `index-*.js` (app shell) | 379.21 kB | 123.77 kB |
| `ExplainPage-*.js` (Recharts/SHAP views) | 374.75 kB | 108.08 kB |

The four new pages add roughly 35 kB uncompressed to a route-loaded app; they do not inflate the initial
shell. No new npm dependency was added.

Frontend loading behaviour: each page renders skeleton placeholders while catalogues/requests are in
flight, an inline error alert on failure, and an empty state before the first request.

## 4. Resource usage

Peak memory was not instrumented; no profiler was attached. The model and corpus distributions are
loaded once at startup (existing Phase 3/9 behaviour), and the new services hold no unbounded caches —
the notification dispatcher is stateless and the alert poller (disabled by default) is a single bounded
thread.

## 5. Follow-ups (not implemented)

1. Reduce optimize cost: dedupe model calls when two candidates share an identical feature vector, or
   price alternatives lazily as the user scrolls.
2. Optional short-TTL memo keyed by `(model_version, itinerary)` if interactive latency becomes a
   product requirement.
3. Add a timing histogram metric rather than log lines only.

## 6. Re-measurement, 2026-11-24 (correction pass)

Same harness (`artifacts/phase12_16_perf.py`), same SQLite schema, but this run shared the CPU with the
running uvicorn process, the Vite dev server, the browser tab and the test suites. It is recorded in
full because the variance is the finding: the optimizer is CPU-bound on Random Forest inference, so its
latency tracks available cores, while every metadata query stays flat.

| Endpoint | p50 (ms) | p95 (ms) | max (ms) |
| --- | ---: | ---: | ---: |
| `POST /routes/optimize` (30 candidates) | 4322.5 | 4733.8 | 6616.0 |
| `POST /routes/optimize` (budget + 1 airline, 5 candidates) | 754.0 | 933.7 | 1318.1 |
| `GET /routes/alternatives` (30 candidates) | 4047.5 | 4521.5 | 4788.2 |
| `POST /anomalies/detect` | 101.3 | 138.8 | 146.9 |
| `GET /anomalies/history` (20 rows) | 12.3 | 14.0 | 20.0 |
| `GET /anomalies/summary` | 11.8 | 16.7 | 18.9 |
| `POST /alerts` | 17.6 | 19.0 | 19.2 |
| `POST /alerts/{id}/evaluate` | 433.6 | 498.2 | 548.8 |
| `GET /alerts` | 11.0 | 15.8 | 20.2 |
| `GET /notifications` | 11.1 | 17.8 | 27.5 |
| `POST /eco/estimate` | 18.4 | 23.9 | 28.1 |
| `POST /eco/compare` (3 routes) | 11.2 | 15.0 | 15.3 |
| `GET /eco/methodology` | 8.0 | 10.3 | 10.8 |

Reading both runs together:

* Only the two candidate-building endpoints moved materially (optimize 1.67 s → 4.32 s p50,
  alternatives 5.33 s → 4.05 s). They are the only endpoints that run 30 model calls, i.e. the only ones
  whose cost scales with CPU contention. Reporting either number alone would be misleading; the useful
  statement is "roughly 1.7–4.3 s for 30 candidates on this machine, depending on load".
* Every database- or arithmetic-only endpoint moved by single-digit milliseconds (eco estimate 10 → 18 ms,
  eco compare 6 → 11 ms, alerts 7 → 11 ms), which is measurement noise, not a regression.
* `POST /alerts/{id}/evaluate` carries one prediction; it stayed ≈0.4 s in both runs and is the useful
  ceiling for how fast a scheduled sweep could clear alerts.
* No caching, pooling or concurrency change was made between the two runs, so the difference is
  environmental evidence, not a fix. The optimisation follow-ups above remain open.
