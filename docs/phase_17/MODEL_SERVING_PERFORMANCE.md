# Phase 17 — Model Serving & Inference Performance

## Scope

The real serving path: model loading, singleton lifecycle, feature transformation, prediction latency,
explainability latency, concurrency, thread safety, and where the route optimizer's time goes. No cache
that could return a stale price was added, and the prediction path was not modified.

## Baseline

| Item | Value |
|---|---|
| Artifact | `models/phase3/best_model.joblib` (8,153,468 bytes) |
| SHA-256 before | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| SHA-256 after all Phase 17 work | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` |
| Model | Random Forest, `phase3-v1.0.0`, 20 features, split-conformal intervals (Mondrian by cabin) |
| Load time observed | 15.15 s (`/ready` reports `load_seconds`) |
| Process | single uvicorn worker, model loaded once in the lifespan |

Same Delhi→Mumbai Economy request before and after the phase returned ₹6144.12 (band ₹4272.97–₹8015.27):
prediction behaviour is unchanged.

## Measurement method

- HTTP benchmark against the live API (`127.0.0.1:8011`), so numbers include the real middleware stack
  and loopback HTTP overhead — an upper bound on serving cost.
- 30 samples for `predict`, 15 for `explain`, 10 for the 12–16 endpoints, 5 for the optimizer, 20 for the
  cheap endpoints; 2 warm-up calls discarded before each measurement.
- Cold SHAP measured separately in-process with **unique payloads** and the rate limiter off, because
  `ExplanationService` caches by input (256 entries) and repeated identical requests are cache hits, not
  inference.
- Profiling: `cProfile` around one `POST /routes/optimize` through `TestClient`, with
  `ModelService.predict` wrapped in a counter to prove how many estimates one request performs.

Scripts: `artifacts/phase_17/bench_phase17.py`, `artifacts/phase_17/profile_optimizer_phase17.py`.

## Results (this machine, Windows 11 / MINGW64, Python 3.14.7, warm process)

| Operation | n | p50 ms | p95 ms | max ms | status |
|---|---:|---:|---:|---:|---|
| `POST /api/v1/predict` | 30 | 40.30 | 50.85 | 53.00 | 200 ×30 |
| `POST /api/v1/predict/explain` (warm cache) | 15 | 39.01 | 43.36 | 43.93 | 200 ×15 |
| `POST /api/v1/predict/explain` (**cold**, unique payload, in-process) | 8 | **186.4** | **442.4** | 442.4 | 200 ×8 |
| `POST /api/v1/advice` | 10 | 39.97 | 56.29 | 56.29 | 200 ×10 |
| `POST /api/v1/fare-calendar` | 10 | 275.47 | 308.10 | 308.10 | 200 ×10 |
| `POST /api/v1/anomalies/detect` | 10 | 38.25 | 45.54 | 45.54 | 200 ×10 |
| `POST /api/v1/routes/optimize` (unconstrained, 54 estimates) | 5 | **1894.47** | 1983.77 | 1983.77 | 200 ×5 |
| `POST /api/v1/routes/optimize` (budget + one airline) | 5 | 318.91 | 347.92 | 347.92 | 200 ×5 |
| `GET /api/v1/model-info` | 20 | 3.43 | 6.77 | 7.58 | 200 ×20 |
| `GET /health` | 20 | 3.08 | 4.67 | 5.22 | 200 ×20 |
| `POST /predict`, 8 concurrent clients × 3 | 24 | 346.75 | 393.12 | 393.94 | 23 ×200, 1 ×429 |

Concurrency: wall 1,059 ms for 24 requests → **22.65 req/s**. The single 429 is the shared default limiter
(120/min per IP) reached after the preceding benchmark sections, not a failure.

Full output: `artifacts/phase_17/logs/bench_phase17.txt` and `.json`.

## Where the optimizer time goes (cProfile, one request)

```text
route_optimizer.py:33(optimize_route)                      5.327 s cumulative
└─ route_optimizer_service.py:320(optimize)                5.327 s
   └─ 54 × route_optimizer_service.py:262(_estimate)       5.321 s
      └─ 54 × model_service.py:154(predict)                5.320 s
   └─ 30 × route_optimizer_service.py:277(_candidate)      0.003 s
   └─  1 × route_optimizer_service.py:96(rank_candidates)  0.001 s
```

- **54 model estimates per optimize request** — confirmed by an instrumented counter, matching the known
  Phase 12–16 profile (54 `_estimate` / 54 `predict` calls).
- Ranking, duration lookup and candidate assembly are ~4 ms combined: **99.9 % of the time is inference**.
- Under `cProfile` the request takes 5.33 s versus 1.89 s unprofiled — ~2.8× profiler overhead, so the
  profile is for attribution only, not latency.
- The constrained variant (one airline) drops to ~319 ms because it evaluates far fewer candidates. This
  is the honest reading of "5/10/20/30 route candidates" on this API: **candidate count is not a request
  parameter**; it is fixed by the catalog (6 carriers × 9 directional route pairs = 54). Timings for
  arbitrary 5/10/20/30 sets would be invented, so they are not reported. The measured per-estimate cost is
  ~35 ms (1,894 ms ÷ 54), which is what a smaller set scales from.

## Analysis

| Observation | Assessment |
|---|---|
| Single prediction p50 40 ms | feature construction + forest traversal; fine for an interactive UI |
| Cold SHAP p50 186 ms / p95 442 ms | the expensive path; the 256-entry cache makes repeats ~39 ms. Keyed on inputs, so it cannot return a *different* price |
| Fare calendar p50 275 ms | one estimate per booking window; the window set is a product decision |
| Optimizer p50 1.89 s | 54 sequential estimates — the one place batching would pay |
| 8 concurrent clients → p50 347 ms | ~8.6× single-request latency: the blocking model call saturates one event loop. This quantifies the async/sync finding |
| Thread safety | the forest is read-only after load (`predict` on a fitted estimator is thread-safe in scikit-learn); the explainer is behind the service's cache lock; no mutable global state in the prediction path |

## Changes made

**None.** No prediction, transformation, caching or model change was made in Phase 17. A batch-inference
refactor could not be measured at target concurrency (no load generator, no staging host), and shipping an
unmeasured refactor to a frozen prediction contract is risk without evidence.

## Options evaluated for a future phase

| Option | Expected gain | Risk |
|---|---|---|
| Batch the 54 optimizer rows into one `predict` call | large (near-linear) | touches the frozen feature path; must prove identical fares for all 54 rows |
| Reuse transformed feature rows for identical inputs | none today (54 distinct rows) | safe but no gain |
| Offload blocking calls to a thread pool | better p95 under concurrency | changes latency profile; needs a load test |
| Precompute calendar windows per route | moderate for `/fare-calendar` | a new cache policy; estimates depend only on `days_left`, so it is safe if scoped |
| Response-level caching | rejected | could return a stale price for a different request |

## Evidence

- `artifacts/phase_17/logs/bench_phase17.txt`, `bench_phase17.json`
- `artifacts/phase_17/logs/profile_optimizer_phase17.txt` (54 calls, 5.41 s total)
- `artifacts/phase_17/logs/profile_optimizer_app_frames.txt` (app frames only)
- Model checksum re-verified with `sha256sum` before and after.

## Limitations

- One machine, one worker, loopback; no staging host, no network hop, no TLS.
- No memory measurement (no tracemalloc/memray), so no RSS or allocation figures.
- Concurrency capped at 8 clients by the rate limiter and by scope.
- The 5/10/20/30-candidate matrix was **not** produced, because the API does not accept a candidate count.

## Remaining work

Batch the optimizer's 54 rows behind an equivalence test that asserts identical fares, then re-run this
benchmark and compare p50/p95 against the numbers above.
