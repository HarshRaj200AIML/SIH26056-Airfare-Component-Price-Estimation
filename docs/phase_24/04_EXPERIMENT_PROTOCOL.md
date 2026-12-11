# Phase 24 — Experiment protocol

## 1. Rules this study is held to

1. Selection uses **validation only**. MAE is the primary key, RMSE the tie-break.
2. The test split is read **once per frozen candidate**, after the choice is fixed. No test number feeds a
   decision, a weight, a threshold or a narrative.
3. One candidate only may be frozen per study run; the frozen model is still not promoted.
4. Every experiment is reproducible from its record: seed, hyperparameters, dataset/split/schema
   fingerprints, library versions, thread count.
5. A failed experiment is recorded as failed, with its error. It is never retried silently into a success.
6. Metrics use the Phase 3 definitions (`src.evaluation.metrics.regression_metrics`) so numbers are
   comparable to the active model's published figures.

## 2. Budgets (hard bounds)

| Bound | Value | Why |
| --- | --- | --- |
| Candidates per family | 8 | explicit grid, no unbounded search |
| Grid size | RF 8, ET 5, HGB 6, GB 5 | 24 candidates total |
| Screening train rows | 60,000 | Phase 3's own tuning convention |
| Screening validation rows | 15,000 | keeps screening under ~14 s per candidate |
| Finalists per family | 2 | full-training refit is the expensive step |
| CV folds | 3, GroupKFold by itinerary | Phase 3 convention |
| CV rows | 60,000 | stability sample |
| Ensemble weight step | 0.1 | pairwise grid on validation |
| Threads | 8 (`PHASE24_JOBS`) | leaves headroom on a 12-CPU host |

There is no code path that can start a longer or wider search: the grid is a literal list in
`registry.candidate_grid()`, and the per-family cap is enforced after construction.

## 3. Metric definitions and the MAPE policy

`mae`, `rmse`, `r2`, `mape_pct`, `mdape_pct`, `p90_abs_error`, `bias_mean_error` come from
`regression_metrics` unchanged.

Added additively: `median_abs_error`, `p50/p95/p99_abs_error`, `max_abs_error`, `median_residual`,
`underprediction_rate`, `overprediction_rate`, `exact_hit_rate`, `mape_excluded_rows`.

**MAPE policy.** `APE = |y−ŷ| / |y| × 100` for `y ≠ 0`; rows with `y = 0` are excluded and counted in
`mape_excluded_rows` (none in this corpus — minimum fare is 1,105 INR). MAPE is a percentage error, **not
an accuracy**: it is unstable for small fares, so MdAPE and P90 error are always reported beside it. R² is
"variance explained", never "accuracy".

## 4. Segment policy

Segments are computed on the frozen candidate's test predictions by
`metrics.segment_frame` / `all_segments`:

`airline`, `source`, `destination`, `route`, `cabin`, `days_left_group` (0-3, 4-7, 8-14, 15-30, 31-60, 60+),
`duration_group` (≤90m, 91-180m, 181-360m, 361-720m, >720m), `price_band` (actual-price quartiles).

Every level is reported with `n`; levels below 50 rows are returned but flagged `sufficient_sample=false`
rather than dropped. `bias_stability.csv` pairs each level with the baseline so the change is visible.

## 5. The documented weak segment

Phase 3's published weakness is **Hyderabad→Bangalore, all cabins, test split** (n=1,450, MAE 10,503.19,
bias +10,170.18, median actual 38,099). Phase 24 reproduces that exact slice for the baseline and reports
the frozen candidate against it. The Business-only slice of the same route is a *different population*
(n=979); it is reported separately and no Phase 3 comparison is claimed for it.

## 6. Reproduction gate

Before screening, `stage_baseline` must satisfy MAE ±1.0 INR, RMSE ±1.0 INR, R² ±0.0005 against the Phase 3
record. It passed with delta 0.0000 on all three.

## 7. Commands

```bash
PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage prepare
PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage baseline
PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage screen
PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage finalize
PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py \
    --stage ensembles --stage freeze --stage cv --stage report
# or everything, in protocol order:
PYTHONPATH=. ./.venv/Scripts/python.exe backend/scripts/phase24/run_phase24.py --stage all
```

`--family <name>` limits screening to one family; `--force-prepare` rebuilds the cache.
