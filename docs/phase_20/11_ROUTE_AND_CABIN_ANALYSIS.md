# Phase 20 — Route and Cabin Analysis

All segment metrics come from `artifacts/phase_20/segment_metrics.csv` on the same 45,033 test rows.
R² is omitted where a segment has fewer than 50 rows or zero target variance; **no segment here is
below 50 rows** (minimum n = 485), so no route estimate is being presented from a small sample.

## Cabin

| Cabin | n | Baseline MAE | HGB MAE | HGB change |
|---|---:|---:|---:|---:|
| Business | 13,426 | ₹5,931.71 | ₹5,691.60 | **−4.05%** |
| Economy | 31,607 | ₹1,203.68 | ₹1,260.13 | **+4.69%** |

HGB's aggregate test gain is driven by Business; it is **worse on Economy**, which is the majority of
test rows. A model that is better only on premium fares is not a general replacement.

## Airline

| Airline | n | Baseline MAE | HGB MAE | HGB change |
|---|---:|---:|---:|---:|
| Air India | 12,436 | ₹2,616.51 | ₹2,485.36 | **−5.01%** |
| Vistara | 17,286 | ₹3,861.21 | ₹3,793.61 | **−1.75%** |
| Go First | 3,314 | ₹1,253.92 | ₹1,281.46 | +2.20% |
| IndiGo | 7,696 | ₹1,205.33 | ₹1,299.64 | **+7.82%** |
| SpiceJet | 1,381 | ₹1,325.89 | ₹1,443.35 | **+8.86%** |
| AirAsia | 2,920 | ₹1,074.41 | ₹1,204.86 | **+12.14%** |

The pattern is consistent with cabin: HGB improves full-service carriers and degrades low-cost
carriers, whose fares are concentrated in Economy.

## Stops

| Stops | n | Baseline MAE | HGB MAE | HGB change |
|---|---:|---:|---:|---:|
| 0 (nonstop) | 5,666 | ₹708.07 | ₹1,073.44 | **+51.60%** |
| 1 | 37,686 | ₹2,895.92 | ₹2,800.52 | **−3.30%** |
| 2+ | 1,681 | ₹2,698.45 | ₹2,749.59 | +1.89% |

The nonstop regression is the single largest relative deterioration. The baseline is markedly better
at the simplest, most common itinerary type.

## Routes

Worst HGB regressions (n ≥ 100):

| Route | n | Baseline MAE | HGB MAE | Change |
|---|---:|---:|---:|---:|
| Kolkata–Chennai | 1,263 | ₹1,338.92 | ₹1,813.85 | **+35.47%** |
| Delhi–Chennai | 1,432 | ₹2,191.76 | ₹2,609.91 | +19.08% |
| Delhi–Hyderabad | 1,179 | ₹3,274.22 | ₹3,766.53 | +15.04% |
| Hyderabad–Delhi | 1,173 | ₹828.46 | ₹941.31 | +13.62% |

Largest HGB improvements:

| Route | n | Baseline MAE | HGB MAE | Change |
|---|---:|---:|---:|---:|
| Bangalore–Kolkata | 870 | ₹1,937.55 | ₹1,668.24 | −13.90% |
| Hyderabad–Bangalore | 1,450 | ₹10,503.19 | ₹9,136.10 | −13.02% |
| Bangalore–Delhi | 2,200 | ₹2,170.24 | ₹1,957.53 | −9.80% |
| Hyderabad–Mumbai | 1,635 | ₹3,250.30 | ₹2,936.86 | −9.64% |

Across 58 segments with n ≥ 100, HGB is better on 28 and worse on 30. This is not a broad improvement.

## Documented weak segment: Hyderabad–Bangalore Business

| Model | n | MAE | RMSE | Bias |
|---|---:|---:|---:|---:|
| Original | 979 | ₹15,057.34 | ₹15,307.20 | **+₹14,906.73** |
| RF tuned | 979 | ₹14,411.84 | ₹14,651.99 | +₹14,264.90 |
| ExtraTrees | 979 | ₹14,326.09 | ₹14,557.02 | +₹14,176.60 |
| GradientBoosting | 979 | ₹15,390.06 | ₹15,887.36 | +₹15,190.09 |
| HistGradientBoosting | 979 | **₹12,981.65** | **₹13,770.06** | +₹12,870.59 |

This segment is genuinely weak for **every** model: each over-predicts by roughly ₹13k–₹15k, and the
best MAE is still ₹12,982. HGB improves it by 13.8% but remains far from usable. The segment is large
enough (979 rows) to be a real finding, not noise. The likely cause is the model's inability to
separate peak Business pricing on this route from the rest of the Business distribution; the dataset
has no date, flight number or remaining-seat signal to explain it.

## Full route ranking

The complete 30-route baseline table is in `segment_metrics.csv`; the weakest baseline routes are:

| Route | n | MAE | R² |
|---|---:|---:|---:|
| Hyderabad–Bangalore | 1,450 | ₹10,503.19 | 0.414725 |
| Chennai–Bangalore | 1,135 | ₹5,084.27 | 0.917787 |
| Chennai–Hyderabad | 485 | ₹4,173.05 | 0.922294 |
| Delhi–Kolkata | 1,804 | ₹4,038.63 | 0.933214 |
| Chennai–Mumbai | 1,248 | ₹3,406.76 | 0.949354 |

The Hyderabad–Bangalore R² of 0.415 is the clearest signal that the feature set does not explain that
route/cabin combination.

## Limitations

- Segment metrics are single-split estimates; no confidence intervals were computed.
- Time-slot segments are coarse published bins, not observed clock times.
- No segment result justifies activating HGB; the Economy and nonstop regressions are larger in row
  count than the Business improvement.
