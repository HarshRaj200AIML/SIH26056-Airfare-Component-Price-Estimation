# Phase 22 — 16 Performance and Reliability

Environment: local Windows machine, single uvicorn worker on `127.0.0.1:8011`, SQLite persistence,
model loaded once at startup (1.38 s). Measurements are local loopback, warm process, repeated
samples — **not** production load-test results.

Driver: `artifacts/phase_22/benchmark_api.py` → `artifacts/phase_22/evidence/performance.json`.

| Endpoint | n | Median ms | P95 ms | Min–max ms | Payload |
|---|---:|---:|---:|---|---:|
| `/health` | 10 | 6.67 | 9.68 | 4.24–11.83 | 374 B |
| `/api/v1/predict` | 12 | 87.18 | 98.56 | 66.46–110.26 | 1,130 B |
| `/api/v1/explanations/predict` | 10 | 82.45 | 97.66 | 69.82–107.09 | 4,983 B |
| `/api/v1/advice` | 8 | 97.21 | 110.37 | 75.49–114.56 | 2,539 B |
| `/api/v1/model-info` | 8 | 5.27 | 5.69 | 4.18–6.92 | 2,471 B |
| `/model-evaluation/overview` | 6 | 5.38 | 6.41 | 4.65–8.68 | 3,975 B |
| `/model-evaluation/models` | 6 | 5.38 | 5.46 | 4.07–7.72 | 2,351 B |
| `/model-evaluation/comparison` | 6 | 4.76 | 5.68 | 4.23–8.37 | 2,714 B |
| `/model-evaluation/routes` | 6 | 7.88 | 9.15 | 2.99–12.72 | 6,795 B |
| `/model-evaluation/airlines` | 6 | 8.75 | 9.04 | 6.32–10.00 | 1,303 B |
| `/model-evaluation/cabins` | 6 | 6.15 | 6.42 | 2.56–9.35 | 798 B |
| `/model-evaluation/residuals` | 6 | 6.09 | 6.78 | 5.10–9.10 | 8,781 B |
| `/model-evaluation/experiments` | 6 | 7.20 | 8.48 | 4.08–8.63 | 3,828 B |
| `/model-evaluation/limitations` | 6 | 6.15 | 7.14 | 4.75–10.94 | 2,057 B |

Single-shot Journey timings (cold, one sample each): predict 50.7 ms · explain 78.2 ms ·
advice 101.2 ms · fare-calendar 565.0 ms · route-optimizer 3,535.2 ms (first call, many candidate
evaluations) · anomaly 77.9 ms · eco 13.2 ms.

## Memory and build

- API process working set: **≈321 MiB** (329,032 KB), including scikit-learn, pandas, SHAP and the
  loaded Random Forest.
- Frontend production build: 1.5 MB dist, 43 assets; largest `index` 383.50 kB (125.00 kB gzip).

## Reliability

- Model load at startup 1.38 s; a missing model starts the API degraded instead of crash-looping
  (tested by `test_model_unavailable_app_starts_degraded`).
- No 5xx from any valid request across 69 journey assertions and 20 E2E tests.
- Invalid inputs consistently return 422 with a structured envelope; uploads larger than the cap and
  wrong extensions are rejected before parsing.
- Batch jobs are TTL-bound (30 min) and processing-capped (120 s) so one job cannot occupy a worker
  indefinitely.

## Not measured / not claimed

No load test, no concurrency stress, no Redis, no multi-worker, no container, no PostgreSQL latency,
no TLS or reverse-proxy performance. Those would require infrastructure that is not available here.
