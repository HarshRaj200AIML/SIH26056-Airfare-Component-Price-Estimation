# Phase 25.1 — Business Coverage Analysis

Evidence: `artifacts/phase_25_1/business_coverage.json`, recomputed from the recorded splits.

## The measured numbers

| Slice / level | Width | Coverage | n |
| --- | --- | --- | --- |
| Corpus, 80 % | cabin widths | 81.92 % | 45,033 |
| Economy, 80 % | ₹1,871.09 | 83.42 % | 31,607 |
| **Business, 80 %** | ₹9,970.41 | **78.39 %** | 13,426 |
| Business, 90 % | ₹13,639.23 | 87.04 % | 13,426 |
| Business, 95 % | ₹20,309.47 | 98.47 % | 13,426 |

Business under-covers by 1.61 pp at the nominal 80 % level; the corpus number is above nominal
because Economy over-covers by 3.42 pp and dominates the row count.

## Candidate causes, each measured

### 1. Calibration sample distribution / level shift (primary)

| Statistic | Validation (calibration) | Test (evaluation) |
| --- | --- | --- |
| n | 13,792 | 13,426 |
| Median absolute residual | ₹3,770.29 | ₹4,398.36 (+16.7 %) |
| 99th percentile absolute residual | ₹32,573.35 | ₹22,933.45 |

The width is fitted on validation residuals, but the test residuals are systematically larger at the
median. Split conformal guarantees coverage only under exchangeability, and these two partitions are
demonstrably not exchangeable at the median. That shift alone is enough to explain a shortfall of
this size; nothing was tuned on test to close it.

### 2. Outliers (minor)

Removing the top 1 % of test residuals raises Business coverage from 78.39 % to 79.18 % — a 0.79 pp
gain. So extreme rows contribute, but they are not the cause. 98.41 % of Business rows fall within
2× the width; the distribution has a heavy but continuous tail, not a few catastrophic points.

### 3. Route-level variation (large, and the reason a single width is a compromise)

Business coverage across the 30 routes (routes with ≥ 30 Business test rows):

| Route | n | Coverage | Median AE |
| --- | --- | --- | --- |
| Hyderabad→Bangalore | 979 | 7.76 % | ₹15,929.08 |
| Hyderabad→Chennai | 86 | 48.84 % | ₹10,534.70 |
| Chennai→Hyderabad | 244 | 56.97 % | ₹8,866.13 |
| Bangalore→Chennai | 337 | 97.63 % | ₹7,401.92 |
| Kolkata→Mumbai | 421 | 99.29 % | ₹1,163.37 |
| Hyderabad→Delhi | 96 | 100.00 % | ₹922.32 |

The single Mondrian Business width is far too narrow for the weak southern routes and far too wide
for several others. That is why route-specific widths are **measured** (Phase 25) but not served:
a per-route width would fix coverage on some routes by widening intervals on others, without any
validated improvement to the model. Widening a Business interval would also hide the Hyderabad
bias rather than remove it.

### 4. Limited cabin observations (not a factor)

13,426 Business test rows and 13,792 calibration rows are the second-largest group in the corpus;
the 95 % level is attainable, and width ordering is monotone (9,970 < 13,639 < 20,309). Small-sample
instability is not the cause.

### 5. Model behaviour

The Business model error is 4.9× Economy error (MAE ₹5,931.71 vs ₹1,203.68) and its residual
distribution is route-dependent. This is the underlying reason the cabin needs its own width; it
does not itself explain the 1.6 pp shortfall, which is a calibration/evaluation shift.

## Conclusion

Business under-coverage at 80 % is a **real, measured** property of this corpus, caused mainly by a
validation→test residual level shift, amplified by strong route-level heterogeneity. It is not
caused by too few observations and only marginally by outliers.

## What was not done

- No width was widened to reach 80 % on test (that would be tuning on the evaluation split).
- No per-route width was activated.
- No Business-specific model was promoted.
- No coverage guarantee is claimed for future data; the corpus has no temporal axis.

## What a user sees

The calibration table reports 78.39 % with n = 13,426, the interval note says bounds describe model
error rather than a guaranteed fare range, and weak Business segments are labelled `LOW` where the
evidence supports it.
