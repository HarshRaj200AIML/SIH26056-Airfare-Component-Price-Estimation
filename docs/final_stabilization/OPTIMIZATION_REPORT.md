# Route optimizer performance report (Phase E)

Date: 2026-11-24. Method: real API through `TestClient` against a scratch SQLite database, 7 rounds per
scenario (median + p95), then a single 30-candidate request profiled with `cProfile`
(`cumulative`, top 28). Script: `artifacts/final_stabilization/bench_route_optimizer.py`
(`--profile` switches the profile on). Nothing in the application imports this script.

Route: Delhi → Mumbai, Economy, 15 days left. In-process client, so the numbers exclude network and
uvicorn overhead.

## 1. Measured latency (ms)

| Scenario | Candidates | p50 | p95 | min |
| --- | ---: | ---: | ---: | ---: |
| 1 airline | 5 | 601.5 | 2,862.9 | — |
| 2 airlines (locked benchmark) | 10 | 1,207.9 | — | — |
| 4 airlines | 20 | 2,366.5 | — | — |
| all airlines | 30 | 3,468.6 | 3,671.9 | — |

Throughput ≈ 8.6 candidates/s; cost is linear in the number of candidates, with no visible
sub-linear scaling that would indicate wasted repeated work.

The 5-candidate p95 of 2.86 s is the **first request of the process** (model load, SHAP/explainer
warm-up, first SQLAlchemy engine connect). It does not recur; it is a cold-start cost, not steady state.

## 2. Where the time goes (30 candidates, one request)

| Symbol | Cumulative | Calls |
| --- | ---: | ---: |
| `RouteOptimizerService.optimize` | 8.16 s (profile overhead inflates the total) | 1 |
| `RouteOptimizerService._estimate` | 8.09 s | **54** |
| `ModelService.predict` → `pipeline.predict` | 4.72 s | 54 |
| `build_features` | 3.35 s | 54 |
| `ColumnTransformer.transform` (one-hot expansion) | 1.68 s | 54 |
| single `RandomForest.predict` (100 trees, per call) | ≈ 3.2 s total | 54 |

54 = 6 direct legs × (1 airline each) + 12 hub legs × 4 airlines. Each candidate is a distinct
(airline, origin, destination, duration) combination; the optimizer builds **6 direct + 24 connecting**
candidates and estimates each leg separately.

## 3. Duplicate-work audit

The hypothesis was that the optimizer re-estimates identical feature rows. It does not:

* `model.predict` is called once per candidate leg — 54 calls for 54 distinct legs.
* Hub distance/duration are computed once per hub outside the airline loop.
* The feature vector differs between every pair of calls (airline, route and duration all differ), so a
  per-request memoisation cache would hit ~0 % and is deliberately **not** added.
* `ModelService` already caches the loaded pipeline and the explanation artefacts (`explanation_cache_size
  = 256`), so no model reload happens per call.

## 4. Decision

**No optimizer optimization was implemented.** The only measurable win left is batching the 54 leg
estimates into a single `RandomForest.predict` call on a stacked feature matrix (one-hot encoding once).
That changes the shared model-serving path (`ModelService.predict`, used by `/predict`, `/explain`,
alerts, eco and anomaly flows) and the shape of every returned interval, so it is a correctness-risking
refactor, not a stabilization fix. Measured p50 (1.2 s for the default 2-airline request) is acceptable
for an interactive, explicitly "compare options" feature that users trigger deliberately.

## 5. Documented bottleneck and the safe next step

Bottleneck: **per-leg feature construction + one 100-tree forest prediction per leg** (≈ 150 ms/leg,
~3.3 s of the 3.5 s at 30 candidates).

Safe follow-up for a later, model-serving-focused change (not done here):

1. Extract a `build_feature_frame(itineraries) -> DataFrame` that vectorises N legs at once and reuses it
   from `build_features`.
2. Call `pipeline.predict` once on the stacked frame, then attach per-row intervals with the existing
   conformal offsets (unchanged maths).
3. Keep `/predict` behaviour bit-identical by comparing old vs new outputs on the 54-leg fixture before
   switching.
4. Re-run `bench_route_optimizer.py` and require a ≥ 2× p50 improvement at 30 candidates.

Expected ceiling: 3.4 s → ~1.5–2.0 s, because one-hot transform and tree traversal dominate and neither
disappears — only their per-call overhead does.

## 6. Reproduce

```bash
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe artifacts/final_stabilization/bench_route_optimizer.py
./.venv/Scripts/python.exe artifacts/final_stabilization/bench_route_optimizer.py --profile
```
