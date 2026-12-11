# 12 — Performance Report

`artifacts/phase_23/benchmark_ingestion.py` → `artifacts/phase_23/evidence/performance.json`.
Measured through the real app factory over TestClient against a throwaway SQLite database on this
development machine. **Not a production capacity figure, and not a PostgreSQL measurement.**

## 12.1 Ingestion latency

| Case | Repeats | Median | Samples |
|---|---|---|---|
| Cold preview (first call, includes catalogue load) | 1 | **220.9 ms** | — |
| 10 rows — preview | 5 | **22.8 ms** | 26.0, 18.1, 21.5, 28.3, 22.8 |
| 10 rows — import | 5 | **27.0 ms** | 40.8, 30.1, 27.0, 22.5, 22.2 |
| 500 rows — preview | 3 | **112.0 ms** | 114.4, 112.0, 95.4 |
| 500 rows — import | 3 | **243.2 ms** | 581.6, 243.2, 133.7 |

Interpretation:

- Parsing + normalisation + quality cost ~0.22 ms/row at 500 rows (112 ms).
- The first import of 500 rows costs ~580 ms because it performs 500 inserts, each in its own
  savepoint; subsequent (duplicate-only) imports drop to ~134–243 ms.
- Per-row savepoints are the deliberate cost of "one colliding row must not abort the file". At the
  2,000-row upload limit the extrapolated first import is roughly 2 s — bounded, synchronous and
  acceptable for an import action, but it is why the row limit exists.

## 12.2 Read latency

| Endpoint | Measured |
|---|---|
| `GET /observations?limit=50` | **13.2 ms** |
| `GET /fare-history` (route aggregate + monthly) | **20.4 ms** |
| `GET /quality` (aggregates + recent job codes) | **29.3 ms** |

All three use the indexes created in `0004` (`(origin,destination)`, `observation_timestamp_utc`,
`source_provider`, `cabin_class`). At the sample size measured, SQLite is dominated by connection and
Python overhead rather than query cost; the indexes matter at scale, which the schema is built for.

## 12.3 Frontend

- New page is a lazy route chunk; `npm run build` reports 43 assets and completes in ~600–950 ms.
- Page issues four parallel requests on load (providers, quality, ingestions, observations); all
  returned in < 150 ms against the live API (provider call 138 ms including middleware, quality and
  observations in the 13–30 ms range).
- No client-side polling, timers or heartbeat.

## 12.4 Cost controls (why these numbers stay bounded)

| Control | Value |
|---|---|
| Max upload | 5 MiB |
| Max rows per file | 2,000 |
| Max columns | 40 |
| Max cell chars | 512 |
| Insert attempts | 3 (with ≤ 0.20 s total backoff) |
| Rate limit | 120 req/min per client (shared Phase 4 limiter) |
| Report page size | ≤ 500 issues |

## 12.5 Honest caveats

- Numbers come from a single process with a local SQLite file; PostgreSQL with a network round trip
  will be slower per statement.
- The import measurement excludes network transfer of the upload (TestClient).
- No load test, no concurrency test and no soak test was performed. There is no queue, so throughput
  is one synchronous import per worker at a time.
