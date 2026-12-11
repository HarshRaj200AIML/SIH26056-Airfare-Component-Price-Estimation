# Phase 25.1 — Hyderabad–Bangalore Metric Reconciliation

Evidence: `artifacts/phase_25_1/hb_population.json`, recomputed from
`artifacts/phase_24/cache/prepared_phase24.joblib` and the served model.

## The apparent discrepancy

| Source | Figure | Population |
| --- | --- | --- |
| Phase 3 documentation | n = 1,450, MAE ₹10,503.19, bias +₹10,170.18 | test split, **all cabins** on Hyderabad→Bangalore |
| Phase 25 H–B card | n = 979, MAE ₹15,057.34, bias +₹14,906.73 | test split, **Business only** on the same route |

Both are correct. They answer different questions.

## Row counts per split (recomputed)

| Split | Route rows | Business | Economy | Business + Economy |
| --- | --- | --- | --- | --- |
| train | 4,901 | 1,275 | 3,626 | 4,901 |
| validation | 1,503 | 436 | 1,067 | 1,503 |
| **test** | **1,450** | **979** | **471** | **1,450** |

So **1,450 = 979 + 471** on the test split. There is no filtering difference, no split difference
and no directionality difference: the 979 rows are a strict subset of the 1,450.

## Directionality

Routes are directional and modelled as such. Hyderabad→Bangalore has 1,450 test rows and is weak;
Bangalore→Hyderabad has 1,926 test rows and is `HIGH` (MAE ₹3,346.93). They are separate segments;
Phase 25 never merges them.

## Metric populations (verified)

| Metric | Value | Population |
| --- | --- | --- |
| n = 1,450 | test | route, all cabins |
| MAE ₹10,503.1901 | test | route, all cabins |
| bias +₹10,170.1763 | test | route, all cabins |
| over-predicted 87.03 % | test | route, all cabins |
| coverage 32.76 % | test, 80 % cabin widths | route, all cabins |
| n = 979 | test | route, Business |
| MAE ₹15,057.3366 | test | route, Business |
| bias +₹14,906.7263 | test | route, Business |
| over-predicted 97.96 % (reported as 98.0 %) | test | route, Business |
| coverage 7.76 % | test, 80 % cabin width | route, Business |
| residual p05 +₹9,591.94 … p95 +₹17,164.09 | test | route, Business |

Every metric in a row above uses the population in its row: MAE, bias, over-prediction and
coverage are all computed on the same rows within each slice. No metric mixes populations.

## Why Business is the worse slice

Fares on this route are unusually low exactly where the model expects premium Business pricing:

- actual Business fares on the test rows: ₹26,932 – ₹63,269, median ₹38,099;
- predicted Business median: ₹54,284.53.

The residual distribution is one-sided (even the 5th percentile is +₹9,591.94), so the Business
slice inherits the route's level error and amplifies it. All-cabins error is diluted by 471 Economy
rows whose error is far smaller (Economy slice MAE ₹1,037.14, coverage 84.71 %).

## Does the weak segment ever get HIGH?

| Check | Result |
| --- | --- |
| Service assessment, Hyderabad→Bangalore Business (IndiGo) | `LOW`, fallback `PREDICTION_WITH_WARNING` |
| Service assessment, same itinerary with Air India | `LOW` |
| Slice scan across all 24 `route_airline_cabin` groups on the four weak routes | 0 Business slices `HIGH`; 4 `HIGH` slices exist, all Economy with low slice MAE (₹626 – ₹2,383) |
| Live API prediction (Hyderabad→Bangalore, IndiGo, Business) | `LOW`, `route_context.weak: true` |
| Browser panel | shows `LOW`, "route cabin: Hyderabad-Bangalore|Business", n = 979, MAE ₹15,057, bias ₹14,907, plus the route-level warning |

The 4 `HIGH` Economy slices are not a leak of this weakness: their own populations have MAE below
1.5× global and negligible bias. Phase 25.1 adds the route context so those predictions still
disclose that the route is weak (see
[05_RELIABILITY_DECISION_AUDIT.md](05_RELIABILITY_DECISION_AUDIT.md)).

## Documentation correction

Phase 25's H–B document reported both counts without spelling out the population arithmetic in one
place. This audit adds the explicit reconciliation above; the Phase 25 numbers themselves were
already correct and are unchanged.
