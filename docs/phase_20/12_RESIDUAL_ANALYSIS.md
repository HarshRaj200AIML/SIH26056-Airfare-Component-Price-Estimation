# Phase 20 — Residual Analysis

Residual = prediction − actual. Negative values are under-predictions. All figures are on the 45,033
independent test rows.

## Distribution

| Metric | Original | RF tuned | ExtraTrees | GradientBoosting | HistGradientBoosting |
|---|---:|---:|---:|---:|---:|
| MAE | **₹2,613.28** | ₹2,690.29 | ₹2,681.27 | ₹2,758.93 | ₹2,581.32 |
| RMSE | ₹4,739.32 | ₹4,828.06 | ₹4,832.05 | ₹4,853.00 | **₹4,566.78** |
| Median absolute error | ₹1,098.40 | **₹1,095.24** | ₹1,117.50 | ₹1,233.26 | ₹1,146.54 |
| P75 absolute error | **₹2,705.44** | ₹2,944.41 | ₹2,917.38 | ₹2,999.36 | ₹2,727.59 |
| P90 absolute error | **₹7,186.82** | ₹7,739.83 | ₹7,556.35 | ₹7,523.41 | ₹7,507.69 |
| P95 absolute error | ₹12,008.63 | ₹11,972.66 | ₹12,325.56 | ₹11,882.91 | **₹10,799.33** |
| P99 absolute error | **₹16,985.34** | ₹16,522.51 | ₹16,808.38 | ₹18,853.93 | ₹17,664.96 |
| Max absolute error | ₹52,268.02 | ₹52,499.77 | ₹56,413.00 | ₹52,947.81 | ₹53,399.61 |
| Mean error (bias) | **+₹297.78** | +₹286.67 | +₹274.70 | +₹409.36 | +₹368.45 |
| Residual std | ₹4,729.95 | ₹4,819.54 | ₹4,824.23 | ₹4,835.70 | **₹4,551.90** |
| Skew | −0.241 | −0.284 | −0.446 | −0.022 | −0.243 |
| Excess kurtosis | 9.20 | 8.34 | 9.35 | 8.32 | 9.26 |
| Under-prediction share | 41.06% | 40.96% | 40.77% | 41.05% | 40.33% |
| Prediction range | ₹1,190–₹89,029 | ₹1,112–₹91,069 | ₹1,268–₹90,126 | ₹1,025–₹91,309 | ₹1,527–₹87,576 |

## Error by actual-price decile

| Decile (cheapest→dearest) | Baseline MAE | Baseline bias | HGB MAE | HGB bias |
|---|---:|---:|---:|---:|
| 0 | **₹666.07** | +₹614.79 | ₹844.37 | +₹765.77 |
| 1 | ₹902.22 | +₹751.74 | **₹874.52** | +₹738.40 |
| 2 | **₹902.10** | +₹746.82 | ₹957.47 | +₹740.98 |
| 3 | **₹803.04** | +₹460.99 | ₹889.56 | +₹471.96 |
| 4 | **₹778.31** | −₹169.22 | ₹813.63 | −₹98.10 |
| 5 | ₹1,679.92 | −₹329.24 | **₹1,664.60** | −₹230.43 |
| 6 | **₹2,270.15** | −₹1,478.21 | ₹2,353.28 | −₹1,438.25 |
| 7 | ₹8,256.05 | +₹6,468.51 | **₹7,435.73** | +₹5,574.98 |
| 8 | **₹3,564.64** | +₹1,314.14 | ₹4,045.37 | +₹1,714.81 |
| 9 | ₹6,349.59 | −₹5,474.30 | **₹5,964.03** | −₹4,622.71 |

Both models systematically:

- over-predict the cheapest fares and most of decile 7;
- under-predict the top decile by ₹4.6k–₹5.5k;
- leave a large, non-random residual structure that no tested model removes.

HGB improves deciles 5, 7 and 9 but degrades the cheapest deciles, which contain most Economy rows.
This is why its MAE improves while its MDAPE and P90 worsen.

## Tail and extreme errors

- 1% of baseline errors exceed ₹16,985; HGB's P99 is ₹17,665.
- The maximum errors (₹52k–₹56k) occur in premium/Hyderabad–Bangalore itineraries.
- HGB has the best P95 (₹10,799) and RMSE, but not the best P99 or maximum. Its tail is improved but
  not eliminated.

## MAPE caveat

MAPE is reported for completeness, but it is unstable for low fares. The dataset minimum is ₹1,105,
so there is no division by zero, but percentage errors are dominated by cheap Economy rows. MDAPE is
the more robust percentage summary:

- baseline MDAPE 11.77%, HGB 13.23% — **the baseline is more accurate for the typical fare**, despite
  HGB's better mean absolute error.

## Conclusion

Residual analysis does not support activating HGB as a general replacement. The baseline has better
median error, better P90, lower bias and a more accurate Economy profile. HGB's gains are concentrated
in the expensive/Business tail and deciles 7–9, while it regresses at the cheap end and on nonstop
itineraries. The remaining ₹13k–₹15k Business bias on Hyderabad–Bangalore is a data/feature
limitation, not a tuning problem.
