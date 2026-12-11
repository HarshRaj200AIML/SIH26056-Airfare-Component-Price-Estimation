# 11 — Residual and Error Analysis

## Available evidence

Phase 20 recorded aggregate residuals on 45,033 test rows, not per-row residuals. The dashboard uses exactly the available aggregates.

### Baseline versus HGB

| Metric | Original Random Forest | HistGradientBoosting |
|---|---:|---:|
| MAE | ₹2,613.28 | ₹2,581.32 |
| RMSE | ₹4,739.32 | ₹4,566.78 |
| MDAPE | 11.7669% | 13.2325% |
| Median absolute error | ₹1,098.40 | ₹1,146.54 |
| P90 absolute error | ₹7,186.82 | ₹7,507.69 |
| P95 absolute error | ₹12,008.63 | ₹10,799.33 |
| P99 absolute error | ₹16,985.34 | ₹17,664.96 |
| Mean bias | +₹297.78 | +₹368.45 |
| Under-prediction share | 41.0566% | 40.3304% |
| Over-prediction share | 58.9434% | 59.6696% |

Positive bias means the model predicts above the actual fare on average (over-prediction). The active model over-predicts more than it under-predicts; HGB does so slightly more often and with a larger mean bias.

## Charts shown

1. **Absolute-error percentiles** — P90 and P99 per model, real values.
2. **Error by actual price decile** — MAE in each actual-fare decile for the active model and HGB, real values.
3. **Documented weak segment** — Hyderabad–Bangalore Business rows with MAE, RMSE and mean bias.

The decile chart is a genuine recorded aggregate: Phase 20 saved 5 models × 10 actual-price deciles. It is not a reconstructed per-row histogram.

## Explicit unavailable states

### Residual distribution histogram

> Phase 20 saved aggregate residual metrics and price-decile errors, not per-row residuals. A genuine histogram would require re-running the test predictions, which this read-only dashboard does not do.

### Actual versus predicted

> Per-row actual and predicted values were not persisted in the Phase 20 evidence, so this chart cannot be drawn without fabricating data.

Both cards render an “Unavailable in this evidence set” notice with the reason. There is no synthetic distribution, no random noise and no fallback chart.

## Documented weak segment

| Model | Rows | MAE | RMSE | Mean bias |
|---|---:|---:|---:|---:|
| Original Random Forest | 979 | ₹15,057.34 | ₹15,307.20 | +₹14,906.73 |
| HistGradientBoosting | 979 | ₹12,981.65 | ₹13,770.06 | +₹12,870.59 |

The exact source rows are in `artifacts/phase_20/metadata/residuals.json:weak_segment_hyderabad_bangalore_business`; the dashboard reports the values it receives. Both models over-predict this segment heavily, which is a data/segment limitation rather than evidence that HGB is a safe replacement.

## Source evidence

- `artifacts/phase_20/metadata/residuals.json`
- API snapshot: `artifacts/phase_21/evidence/residuals.json`
