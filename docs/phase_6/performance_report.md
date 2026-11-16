# Phase 6 — Performance & Load Report

All numbers below were measured in this environment on 2026-11-15 with Locust against the real API
backed by PostgreSQL. Evidence: `docs/phase_6/evidence/load/` (`u{1,5,10,25,50}_stats.csv`,
`*_stats_history.csv`, `summary.csv`, `summary.json`, `resource_sample_50u.json`).

## 1. Environment and test conditions

| Item | Value |
|---|---|
| Host | Linux 6.1.102 (container), Ubuntu 24.04 userland |
| CPU / RAM | 8 vCPU, 15 GiB (`free -g`: 13 GiB available) |
| Python | 3.12.3, uvicorn **single worker** (`uvicorn … --port 8010`, no `--workers`) |
| Database | PostgreSQL 16.2 on `127.0.0.1:5433`, same host |
| Model | Random Forest `phase3-v1.0.0`, loaded once at startup |
| Rate limiting | disabled for the benchmark (`RATE_LIMIT_PER_MINUTE=0`) so the limiter is not the bottleneck |
| Persistence | **enabled** — every prediction writes a row (realistic write pressure) |
| Load generator | Locust 2.x `FastHttpUser`, same host, 30 s per scenario after warm-up |
| Profile | weights 4 predict · 2 catalogs · 2 history · 1 explain · 1 model-info · 1 health, 0.2–0.8 s think time |
| Warm-up | one predict + one explain before each run (excluded from statistics) |

## 2. Aggregate results (30 s per scenario, 0 failed requests)

| Users | Requests | Throughput | p50 | p90 | p95 | p99 | Avg | Max | Failures |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 70 | 2.4 /s | 3 ms | 43 ms | 140 ms | 150 ms | 20 ms | 151 ms | 0 |
| 5 | 314 | 10.9 /s | 31 ms | 130 ms | 150 ms | 200 ms | 36 ms | 275 ms | 0 |
| 10 | 652 | 22.5 /s | 22 ms | 110 ms | 160 ms | 210 ms | 36 ms | 310 ms | 0 |
| 25 | 1,389 | 47.9 /s | 58 ms | 270 ms | 340 ms | 460 ms | 101 ms | 529 ms | 0 |
| 50 | 2,099 | 72.3 /s | 240 ms | 560 ms | 660 ms | 850 ms | 278 ms | 1,081 ms | 0 |

Aggregate mixes cheap GETs with the expensive explain call; the per-endpoint view is what matters.

## 3. Per-endpoint behaviour

| Endpoint | 1 user (med / max) | 50 users (med / max) | Reading |
|---|---|---|---|
| `POST /api/v1/predict` | 35 ms / 49 ms | 310–340 ms / 1,265 ms | CPU-bound inference; queues past ~25 users |
| `POST /api/v1/predict/explain` | 140 ms / 151 ms | 350 ms / 1,077 ms | ~4× predictive cost; SHAP tree traversal |
| `GET /api/v1/predictions` | 5 ms | 200 ms / 949 ms | DB read under write pressure |
| `GET /api/v1/airlines`, `/cabins` | 1–2 ms | 2–13 ms | effectively free |
| `GET /api/v1/model-info` | 3 ms | 3–5 ms | in-memory payload |
| `GET /health` | 3 ms | 200 ms / 643 ms | cheap, but waits behind inference in the single event loop |

Real totals at 50 users: 2,099 requests, 72.3 req/s aggregate, **0 errors**, 0 timeouts.

## 4. Resource utilisation (50 users, 20 s sample)

| Metric | Value |
|---|---|
| CPU consumed by the API process | 19.0 s over 20.4 s wall = **93 % of one core** |
| Resident memory | 352 MiB at both start and end (**flat**) |
| Machine | 8 vCPU available, so ~1/8 of the box used |

`docs/phase_6/evidence/load/resource_sample_50u.json`.

## 5. Comparison with the Phase 4 baseline

| Metric | Phase 4 baseline | Phase 6 (1 user) | Verdict |
|---|---|---|---|
| Prediction p50 | ≈ 35.4 ms | 35 ms | matches |
| Prediction p95 | ≈ 50.1 ms | 49 ms | matches |
| Explanation (cold) | ≈ 275 ms | 140–151 ms observed as median at 1 user, max 151 ms | better than baseline on this input set |
| Explanation (cached) | ≈ 34 ms | not reproduced | the Phase 6 profile randomises `days_left`, so the explanation cache rarely hits; cached-path timing was **not** re-measured and is not claimed |

The prediction path is unchanged from Phase 4 in both code and latency; adding PostgreSQL writes did
not move p50 at low concurrency.

## 6. Bottlenecks identified

1. **Single uvicorn worker / GIL.** At 50 users the process is CPU-saturated at one core while 7 cores
   idle. Inference is Python/NumPy heavy; concurrency gives queueing, not parallelism. Fix: run
   `--workers N` (each loads its own model copy, ~350 MiB RSS each) behind a proxy, or a dedicated
   inference service.
2. **Model inference is the cost driver**, not the database. `/health` and `/model-info` degrade in
   latency at 50 users mostly because they wait behind inference in the same event loop.
3. **Explain is ~4× predict.** Expected (SHAP), but it doubles the tail: at 50 users explain max
   1.08 s. Caching by input tuple would help; today the cache key is rarely reused.
4. **Database writes are not the bottleneck** up to 72 req/s on this host; `predictions` reads are.
5. **Rate limiter is in-process** and was disabled here; enabling it will cap throughput at
   `RATE_LIMIT_PER_MINUTE` per worker regardless of hardware.

## 7. Capacity guidance (measured, not extrapolated)

- Single worker, this hardware: **comfortable** to ~10 concurrent users (p95 ≤ 160 ms, 22 req/s);
  **degraded but correct** to 25 (p95 340 ms); **saturated** at 50 (p95 660 ms, p99 850 ms, 93 % of
  one core).
- Memory is not a constraint: steady 352 MiB with persistence enabled.
- No errors, no dropped requests and no connection-pool exhaustion at any level tested, including
  2,099 requests in 30 s against PostgreSQL.

## 8. How to reproduce

```bash
bash qa/restart_api.sh pg            # PostgreSQL-backed API on :8010, rate limit off
bash qa/run_load.sh 30s              # 1, 5, 10, 25, 50 users → docs/phase_6/evidence/load/
./.venv/bin/python -c "import json;print(json.load(open('docs/phase_6/evidence/load/summary.json')))"
```

## 9. Not measured

- 100+ users (the single worker was already saturated at 50).
- Multi-worker or multi-host scaling.
- Cold-start latency inside a container (Docker blocked, see `docker_verification.md`).
- Distributed load generation (client and server share host and CPU).
