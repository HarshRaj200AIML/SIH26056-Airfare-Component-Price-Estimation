# Phase 22 — 13 Complete User Journey Testing

Executed against the real local application:

- API: `http://127.0.0.1:8011` (uvicorn, current code, model loaded, SQLite persistence)
- UI: `http://127.0.0.1:5175` (Vite dev server, proxies `/api` to 8011)

Driver: `artifacts/phase_22/verify_journeys.py` → **69/69 assertions passed**, exit 0.
Machine-readable results: `artifacts/phase_22/evidence/journeys.json`.
Playwright additionally drove the same journeys through the browser: **20/20 passed**.

No mock handler or fixture was used as proof of integration.

## Journey A — Single prediction

| Step | Result |
|---|---|
| Application/UI opens | 200, SPA shell renders |
| Navigate to prediction page | `/predict` reachable from sidebar |
| Valid inputs submitted | 200 |
| Returned fare | **₹3,390.58** (canonical) |
| Interval | **₹1,519.43 – ₹5,261.73**, nominal 0.8, empirical 81.92% |
| Formatting | `currency: INR`, disclaimer present |
| Invalid inputs rejected | unknown airline, negative `days_left`, zero duration, bad stops, missing cabin, extra field, identical origin/destination → **all 422** |

## Journey B — Prediction explanation

| Step | Result |
|---|---|
| Generate + open explanation | 200 |
| Baseline | numeric baseline fare returned |
| Feature contributions | ranked, non-empty |
| Additivity | reconstructed fare within tolerance (`reconciled`) |
| Grounded prose | deterministic template + `grounded: true` answer to “What lowered my fare the most?” |
| Boundary | causal disclaimer present; features/health endpoints OK |

## Journey C — Batch prediction

CSV **and** XLSX both completed: upload → mapping → preview → validate → predict → results →
CSV export → XLSX export → errors endpoint. Invalid rows were flagged, an `.exe` upload was rejected
with 422. Details in report 07.

## Journey D — Fare intelligence

| Feature | Result |
|---|---|
| Buy Now vs Wait | `insufficient_evidence` with `quote_within_band` and a full rationale |
| Fare Calendar | ranked booking windows; `days_left` axis, not dates |
| Route Optimizer | supported route, ₹6,000 budget, ranked candidates, stated method |
| Anomaly Detection | classification + reason, no fraud claim |
| Price Alerts | create → list → evaluate → delete, owner-scoped |
| Eco Intelligence | estimate with units + assumptions; two-route comparison |

## Journey E — Model evaluation

`/model-evaluation` opened in the browser, rendered live values, five models, active vs experimental
status, 30 routes, 6 airlines, 2 cabins, experiment history and limitations. All nine endpoints 200;
UI proxy to the evaluation API 200.

## Reliability during journeys

All calls succeeded within the configured rate limit. No 5xx was produced by a valid request. The
only 5xx observed during this phase came from a script that bypassed the app lifespan — a test-harness
mistake, not an application defect, corrected before the recorded run.
