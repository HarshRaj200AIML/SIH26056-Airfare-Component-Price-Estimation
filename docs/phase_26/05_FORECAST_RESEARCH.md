# 05 — Forecast research

Implementation: `backend/app/ml/experiments/phase26/experiments.py`.
Evidence: `artifacts/phase_26/forecast_research.json`, `artifacts/phase_26/experiments.json`,
`models/phase26/experiments/`, `/api/v1/temporal-intelligence/forecast-research`.

## Verdict first

```
TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA
```

There is no departure date and no booking timestamp, so there is no time index to forecast along and
no chronological split to evaluate one. The random group split is a leakage control, not a temporal
protocol. Phase 26 therefore did **not** invent a target, a date sequence or synthetic observations.

What *is* scientifically defensible on this corpus is a **conditional fare model across the booking
window**, plus a group-aware generalisation check and a quantile spread study. That is what was run,
as isolated research.

## Research question

> Does a modern conditional model that includes `days_left` beat the active Phase 3 Random Forest on
> recorded held-out rows, and can quantile regression produce a defensible spread?

This is a *conditional estimate* question, not a future time-series forecast. The docs and the UI say
so at every point where the experiments appear.

## Protocol

| Item | Rule |
|------|------|
| Preprocessing | The served Phase 3 `prep` transformer is reused as-is (same encoding, same 20 features) |
| Fitting data | Recorded train split only, deterministic 120,000-row subsample (`random_state=26`) |
| Calibration | Validation split only |
| Reporting | Test split, untouched until reporting |
| Leakage control | Phase 24 group-disjoint split (zero group overlap) |
| Route holdout | Six entire routes removed from the training sample and evaluated separately |
| Promotion | None. `promoted: false`, status `experimental_not_active` |
| Artifacts | `models/phase26/experiments/**`; never loaded by the API |

## Results

Reference model metrics are recomputed on the untouched test split, so the comparison is not a
quote from another phase.

| Experiment | Train n | Val MAE | Test MAE | Test RMSE | Test R² | Fit |
|------------|---------|---------|----------|-----------|---------|-----|
| Phase 3 Random Forest (reference) | 210,116 | ₹2,773.20 | **₹2,613.28** | ₹4,739.32 | 0.953121 | n/a |
| `p26_hgb_median` (HistGradientBoosting, squared error) | 120,000 | ₹2,780.78 | ₹2,628.72 | **₹4,604.24** | **0.955755** | 8.39 s |
| `p26_hgb_quantile` (P10/P90) | 120,000 | — | — | — | — | — |
| `p26_hgb_route_holdout` (24 routes → 6 unseen) | 120,000 | — | ₹4,291.36 | ₹6,836.75 | 0.907373 | 7.69 s |

### E1 — conditional median model

- Validation MAE is **₹7.58 worse** than the active model (2,780.78 vs 2,773.20), so it does not
  improve validation error.
- On test it is ₹15.44 worse on MAE but ₹135 better on RMSE and slightly higher R². The differences
  are small and split-dependent; none of them justifies a promotion decision.
- Segment behaviour: worst route Hyderabad–Bangalore at ₹9,375.92 (active: ₹10,503.19); Business and
  Economy metrics are recorded per cabin in the artifact.

### E2 — quantile spread

Two quantile models (0.1 and 0.9) produce an 80 % nominal band. Measured on the test split:

| Metric | Value |
|--------|-------|
| Empirical coverage (nominal 80 %) | **73.94 %** |
| Mean width | ₹7,603.78 |
| Median width | ₹3,892.18 |
| P90 width | ₹18,759.32 |
| Negative-width rows | 13 |
| Business coverage / width | 70.97 % / ₹16,840.50 |
| Economy coverage / width | 75.20 % / ₹3,680.21 |

The band under-covers at its nominal level, and 13 rows have a P90 below their P10 (quantile
crossing). Both facts are published rather than hidden. This band is therefore **not** a candidate
replacement for the Phase 25 served intervals, and it is not exposed as a prediction interval.

### E3 — route holdout

Six routes (Hyderabad–Bangalore, Delhi–Kolkata, Chennai–Bangalore, Kolkata–Chennai, Mumbai–Hyderabad,
Bangalore–Kolkata) were removed from training and evaluated on 7,860 held-out test rows.

| Model | MAE | RMSE | R² | Mean residual |
|-------|-----|------|----|---------------|
| HGB (routes unseen) | ₹4,291.36 | ₹6,836.75 | 0.907373 | +₹1,594.06 |
| Active Phase 3 | **₹4,260.79** | ₹7,102.88 | 0.900021 | +₹1,994.45 |

The experiment is ₹30.56 worse on MAE but ₹266 better on RMSE and less biased. Route-level
generalisation is close to the active model; there is no evidence that the experiment generalises
better.

## Conclusion

- No time-series forecasting was attempted because the data cannot support it.
- The conditional experiment does not beat the active model on validation MAE, which is the
  pre-declared comparison.
- The quantile band under-covers and shows crossings.
- Nothing is promoted; the Phase 3 Random Forest remains the served model, and Phase 25's calibration
  is unchanged.

Continue with `06_ROUTE_TREND_INTELLIGENCE.md`.
