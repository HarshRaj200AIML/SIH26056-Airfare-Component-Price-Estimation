# Phase 20 — Performance Benchmark

## Training and tuning

| Model | Search | CV check | Full refit | Total |
|---|---:|---:|---:|---:|
| Original (Phase 3 recorded) | — | 45.96 s | 102.50 s | 148.46 s |
| RF tuned | 1,021.23 s | 145.89 s | 345.81 s | 1,512.93 s |
| ExtraTrees | 154.07 s | 84.21 s | 197.66 s | 435.94 s |
| GradientBoosting | 110.31 s | 62.05 s | 101.93 s | 274.29 s |
| HistGradientBoosting | 123.77 s | 11.72 s | 9.32 s | 144.81 s |

Total candidate tuning/refit time: about **39.5 minutes** on the local host, plus dataset reconstruction
and evaluation. RF tuning dominates because the winning sampled configuration used 200 unbounded-depth
trees with `max_features=0.7` and no bootstrap.

## Artifact size and load time

| Model | Bytes | Load (cold, local) |
|---|---:|---:|
| Original | 8,153,468 | 1,551.95 ms |
| RF tuned | 14,004,120 | 279.14 ms |
| ExtraTrees | 8,139,787 | 137.58 ms |
| GradientBoosting | 326,845 | 23.92 ms |
| HistGradientBoosting | 887,302 | 43.43 ms |

## Warm prediction latency

Measured in-process after three untimed warm-ups, including pipeline preprocessing:

| Model | 1 row median | 1 row P95 | 1,000 rows median |
|---|---:|---:|---:|
| Original | 44.03 ms | 59.57 ms | 49.47 ms |
| RF tuned | 56.85 ms | 81.65 ms | 66.89 ms |
| ExtraTrees | 44.52 ms | 63.32 ms | 45.86 ms |
| GradientBoosting | **7.32 ms** | **9.67 ms** | 18.61 ms |
| HistGradientBoosting | 10.89 ms | 14.10 ms | **16.79 ms** |

The single-row baseline is dominated by per-call pipeline overhead, not tree traversal; the 1,000-row
median is the more representative throughput figure. HGB is roughly 2.6× faster than the baseline for
1,000 rows and 4× faster for a single warm call, while being 9× smaller.

These are local wall-clock measurements, not a production SLA. The API adds validation, database
history writes and serialization on top of these model timings.

## Resource use

- No GPU, Redis, Celery, Docker, cloud workers or paid services.
- Search used `n_jobs=1`; forest estimators used `n_jobs=2`.
- Peak process working set observed during RF refit was roughly 0.6 GB (informational; not a formal
  memory benchmark).
- The dataset pickle is 95 MB; no parquet engine is installed.

## Caveats

- Timings vary with host load and are not comparable across machines.
- The canonical single-row latency in `baseline.json` (89.42 ms) is a cold first-call measurement; the
  warm benchmark above is the fairer steady-state figure.
- No load test, concurrency test or memory profiling was performed.
