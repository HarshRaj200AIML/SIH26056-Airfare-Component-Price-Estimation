# Phase 19 — Performance Benchmarks

Measured on 2026-11-28 against the live API at `127.0.0.1:8011` with the real model already loaded.
Samples are wall-clock HTTP round trips, so they include request parsing, prediction, SHAP, existing
SQLite persistence and JSON serialisation.

| Operation | Repeats | Min | Median | Max |
|---|---:|---:|---:|---:|
| Explain one row, `top_k=12` | 5 | 32.20 ms | **49.40 ms** | 56.20 ms |
| Predict only (`/api/v1/predict`) | 5 | 34.98 ms | **46.90 ms** | 53.44 ms |
| Explain 10 rows (`/explanations/batch`) | 2 | 390.59 ms | 870.58 ms | 1,350.57 ms |

The batch response's own `duration_ms` was **374.04 ms** for the sampled run.

## Interpretation

- Single-row explanation cost is close to prediction cost on this machine. The existing explanation
  cache and the small single-row tree traversal keep SHAP overhead low; database persistence is a
  large share of both endpoints.
- Batch time scales roughly linearly with row count and is bounded by the 10-row / 30-second limits.
  The two batch samples differ substantially (390 ms vs 1,351 ms), consistent with shared-CPU
  scheduling on a developer machine; the median is reported rather than a best-case claim.
- The first explanation after startup pays explainer construction; later calls reuse it.

## Method and limitations

- HTTP loopback measurement with `time.perf_counter`, 5 repeats for single calls and 2 for batch.
- No `psutil` is installed, so no peak-memory figure is claimed. Response payload size is small
  (tens of kilobytes) but was not separately profiled.
- This is a developer-machine benchmark, not a production capacity claim. No concurrent-load,
  Postgres, Redis or container test was performed because those services are unavailable here.
- No performance regression is claimed relative to Phase 18 because the Phase 18 benchmark measured
  batch prediction, not SHAP explanation. The predict-only sample above is the fair local baseline.

Raw data: `artifacts/phase_19/evidence/benchmark_phase19.json` and
`prediction_explanation_verification.json`.
