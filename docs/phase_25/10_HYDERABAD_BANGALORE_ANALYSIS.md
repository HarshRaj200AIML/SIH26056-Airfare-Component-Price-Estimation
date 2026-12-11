# Phase 25 — Hyderabad–Bangalore Business Analysis

Mandatory weakness investigation. Evidence: `artifacts/phase_25/hyderabad_bangalore.json`
(all figures from the test split of the served Phase 3 model).

## Headline

| Slice | n | MAE | RMSE | Mean residual | Over-predicted | Coverage (80 %) |
| --- | --- | --- | --- | --- | --- | --- |
| Route, all cabins | 1,450 | ₹10,503.19 | ₹12,628.62 | **+₹10,170.18** | 87.03 % | 32.76 % |
| Route, Business only | 979 | ₹15,057.34 | ₹15,307.20 | **+₹14,906.73** | **97.96 %** | **7.76 %** |

The Phase 3 published figures (₹10,503.19 MAE, +₹10,170.18 bias, n = 1,450) reproduce exactly.
The Phase 24 candidate result (₹10,944.69 MAE, +₹10,622.14 bias) is a different model and is not
active.

## Error distribution (Business slice)

| Statistic | Value |
| --- | --- |
| Residual p05 | +₹9,591.94 |
| Residual p25 | +₹14,835.69 |
| Residual median | +₹15,929.08 |
| Residual p75 | +₹16,681.99 |
| Residual p95 | +₹17,164.09 |
| P90 absolute error | ₹17,014.75 |
| P99 absolute error | ₹17,185.50 |
| Actual fare range | ₹26,932 – ₹63,269 (median ₹38,099) |
| Predicted median | ₹54,284.53 |
| Bias ratio (`|residual|/MAE`) | 0.99 |

The entire residual distribution is positive and tightly banded: **even the 5th percentile is an
over-prediction of +₹9,592**. This is a level (bias) failure, not random noise — the model
systematically prices this Business segment well above what the corpus records.

## Cause

| Candidate | Evidence | Verdict |
| --- | --- | --- |
| Model behaviour | the same model is close to unbiased on other Business routes; the error is route-specific and one-sided | plausible contributor |
| Dataset representation | the Business slice on this route has a narrow actual-fare band (₹26.9k–₹63.3k, median ₹38.1k) while the model's Business regime elsewhere sits much higher | **most consistent explanation**: the route's Business fares are under-represented at that level |
| Data quality | no duplicated/negative/nonsensical fares found; ranges are plausible | no evidence of a data defect |

The honest statement: this is a representation/level problem for the segment, it is not caused
by an interval miscalibration (the interval is merely too narrow for the bias), and it is not
fixed by the calibration layer.

## Is route-specific calibration justified?

Measured, not assumed: route-level conformal widths were computed from validation residuals for
every route with ≥ 500 test rows. On Hyderabad→Bangalore the cabin width yields 32.76 %
coverage — a per-route width would be far wider — but a wider interval does not remove a +₹14.9k
bias; it only hides it. A bias correction would be a model change, which this phase may not
make. Therefore:

- per-route widths are **measured and published**, not served;
- no bias correction is applied;
- the route is classified `LOW` and disclosed wherever it appears.

## Specialist experiment

A Business-cabin refit (`p25_cabin_business`) was the one bounded experiment. On validation it
was worse than the global model (₹6,203.22 vs ₹6,153.71 MAE, +₹49.52) and was **not** activated.
No per-route model was trained: Hyderabad→Bangalore has 4,901 training rows, below the documented
`SPECIALIST_MIN_TRAIN_ROWS = 5000` threshold.

## What users see

- Dashboard: "Hyderabad–Bangalore Business" disclosure card with the measured figures, the
  one-sided residual distribution and the 7.76 % coverage, plus a dedicated weakness warning.
- Any prediction on this route: category `LOW`, outcome `PREDICTION_WITH_WARNING`, explanation
  naming the segment MAE relative to global.
- No promise of improvement and no adjusted fare.
