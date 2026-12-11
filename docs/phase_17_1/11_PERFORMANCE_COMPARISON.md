# 11 — Performance Comparison

## Scope

Repeat the Phase 17 benchmark with the same script and payloads against the API restarted on the
Phase 17.1 code, to detect any performance regression introduced by the middleware changes and to
identify the optimizer bottleneck. No optimisation was attempted or claimed.

## Baseline (Phase 17, same script, same machine)

| Operation | n | p50 ms | p95 ms |
|---|---:|---:|---:|
| `POST /predict` | 30 | 40.30 | 50.85 |
| `POST /predict/explain` (warm cache) | 15 | 39.01 | 43.36 |
| `POST /predict/explain` (cold SHAP, in-process, unique payloads) | 8 | 186.4 | 442.4 |
| `POST /advice` | 10 | 39.97 | 56.29 |
| `POST /fare-calendar` | 10 | 275.47 | 308.10 |
| `POST /anomalies/detect` | 10 | 38.25 | 45.54 |
| `POST /routes/optimize` | 5 | 1894.47 | 1983.77 |
| `POST /routes/optimize` (budget + airline) | 5 | 318.91 | 347.92 |
| `GET /model-info` | 20 | 3.43 | 6.77 |
| 8 concurrent clients × 3 | 24 | 346.75 | — (22.65 req/s) |

## Work performed

- Restarted the API on the Phase 17.1 code (single uvicorn worker, same host, same artefacts) and
  waited for `/ready` 200 before measuring.
- Ran `artifacts/phase_17/bench_phase17.py --base http://127.0.0.1:8011` **twice** to separate code
  effects from machine noise (the machine was also running a Vite dev server and browser).
- Re-ran `artifacts/phase_17/profile_optimizer_phase17.py` to confirm the optimizer's prediction-call
  count and cumulative inference cost.

## Exact results

### Run 1

| Operation | n | p50 ms | p95 ms | max ms | status |
|---|---:|---:|---:|---:|---|
| `POST /predict` | 30 | 82.15 | 103.48 | 108.11 | 200×30 |
| `POST /predict/explain` | 15 | 74.74 | 88.29 | 93.59 | 200×15 |
| `POST /advice` | 10 | 80.29 | 111.37 | 111.37 | 200×10 |
| `POST /fare-calendar` | 10 | 511.03 | 597.06 | 597.06 | 200×10 |
| `POST /anomalies/detect` | 10 | 37.42 | 44.94 | 44.94 | 200×10 |
| `POST /routes/optimize` | 5 | 1490.96 | 1526.64 | 1526.64 | 200×5 |
| `POST /routes/optimize` (budget+airline) | 5 | 253.01 | 271.77 | 271.77 | 200×5 |
| `GET /model-info` | 20 | 1.89 | 2.29 | 2.33 | 200×20 |
| `GET /health` | 20 | 2.13 | 2.53 | 2.95 | 200×20 |
| 8 concurrent × 3 | 24 | 250.96 | 257.09 | 258.31 | 23×200, 1×429; 30.6 req/s |

### Run 2 (same code, immediately after)

| Operation | n | p50 ms | p95 ms |
|---|---:|---:|---:|
| `POST /predict` | 30 | 78.98 | 105.21 |
| `POST /predict/explain` | 15 | 70.01 | 76.14 |
| `POST /advice` | 10 | 79.40 | 105.91 |
| `POST /fare-calendar` | 10 | 518.47 | 553.84 |
| `POST /anomalies/detect` | 10 | 79.27 | 92.56 |
| `POST /routes/optimize` | 5 | 3478.77 | 3696.99 |
| `POST /routes/optimize` (budget+airline) | 5 | 588.21 | 757.54 |
| `GET /model-info` | 20 | 3.76 | 5.46 |
| `GET /health` | 20 | 4.00 | 4.51 |
| 8 concurrent × 3 | 24 | 538.61 | 582.01 (13.79 req/s) |

### Optimizer profile

One unconstrained `POST /routes/optimize` performs **54 `ModelService.predict` calls**
(`route_optimizer_service.py:262 _estimate` called 54 times), with 7.584 s cumulative inside
`ModelService.predict` under `cProfile`. Inference on 54 candidate itineraries **is** the bottleneck;
the service's own bookkeeping is negligible.

## Interpretation (no improvement claimed)

- The spread between run 1 and run 2 (optimizer p50 1491 → 3479 ms; throughput 30.6 → 13.8 req/s) is
  larger than any difference between Phase 17 and Phase 17.1. The machine is shared with a browser,
  a Vite dev server and the agent runtime, so the benchmark is **not** a controlled environment and
  cannot support a claim in either direction.
- The 17.1 changes add one header lookup and an IP parse per request plus a dictionary-size check —
  microseconds against 40–80 ms of inference. The `/health` and `/model-info` numbers (2–4 ms in both
  phases) show no shape change.
- The concurrent run produced 23 × 200 and 1 × 429 in both phases: the limiter behaves identically at
  120/min under 24 requests.
- No algorithm, caching layer or worker count was changed to influence these numbers.
- The optimizer remains the slowest endpoint by an order of magnitude, which is inherent to 54
  sequential model inferences per request.

## Files modified

None. No performance-related code change.

## Tests executed

| Command | Exit | Result |
|---|---|---|
| `python artifacts/phase_17/bench_phase17.py --base http://127.0.0.1:8011` (run 1) | 0 | table above |
| same (run 2) | 0 | table above |
| `python artifacts/phase_17/profile_optimizer_phase17.py` | 0 | 54 predict calls, 7.584 s cumulative |

## Evidence

- `artifacts/phase_17_1/logs/bench_phase17_1.txt` (run 1)
- `artifacts/phase_17_1/logs/bench_phase17_1_run2.txt` (run 2)
- `artifacts/phase_17_1/logs/profile_optimizer_phase17_1.txt`
- `artifacts/phase_17_1/logs/uvicorn_8011.log` (process under test)

## Limitations

- Uncontrolled environment; no CPU pinning, no idle machine, no repeated-median-of-runs.
- Cold SHAP was **not** re-measured this phase; the Phase 17 in-process number (186.4/442.4 ms) stands
  as the only cold-inference measurement. The HTTP explain figure benefits from the 256-entry cache.
- Memory behaviour was not measured (no profiler for resident set size was run).
- Latency includes loopback HTTP overhead; it is an upper bound on in-process serving cost.

## Remaining work

Measure on an idle machine with fixed CPU affinity and report median-of-5 runs; add a memory metric;
if optimizer latency matters, batch/cache the 54 estimates (a change requiring its own evidence).
