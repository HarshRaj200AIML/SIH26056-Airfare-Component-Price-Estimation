# Phase 20 — Model Comparison

## Primary comparison

| Model | CV MAE | Validation MAE | Validation RMSE | Test MAE | Test RMSE | Test R² |
|---|---:|---:|---:|---:|---:|---:|
| Original RandomForest | **2,729.95** | 2,773.20 | 5,270.37 | 2,613.28 | 4,739.32 | 0.953121 |
| RF tuned | 2,776.18 | 2,863.15 | 5,392.06 | 2,690.29 | 4,828.06 | 0.951349 |
| ExtraTrees | 2,825.10 | 2,897.00 | 5,463.31 | 2,681.27 | 4,832.05 | 0.951268 |
| GradientBoosting | 2,783.56 | **2,771.25** | **5,054.42** | 2,758.93 | 4,853.00 | 0.950845 |
| HistGradientBoosting | 2,734.58 | 2,773.08 | 5,155.56 | **2,581.32** | **4,566.78** | **0.956472** |

## Robust and operational comparison

| Model | CV MAE std | Test MDAPE | Test P90 abs | Test bias | Artifact | Warm 1-row latency | Fit time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | ₹50.35 | **11.77%** | **₹7,186.82** | **+₹297.78** | 8.15 MB | 44.0 ms | 102.5 s |
| RF tuned | ₹41.03 | 12.22% | ₹7,739.83 | +₹286.67 | 14.00 MB | 56.8 ms | 345.8 s |
| ExtraTrees | **₹14.36** | 12.42% | ₹7,556.35 | +₹274.70 | 8.14 MB | 44.5 ms | 197.7 s |
| GradientBoosting | ₹40.02 | 13.67% | ₹7,523.41 | +₹409.36 | **0.33 MB** | **7.3 ms** | 101.9 s |
| HistGradientBoosting | ₹26.54 | 13.23% | ₹7,507.69 | +₹368.45 | 0.89 MB | 10.9 ms | **9.3 s** |

## Eligibility against the pre-registered rule

The rule required **all** of:

1. validation MAE improvement ≥ 0.25%;
2. CV MAE no more than 0.5% worse than baseline;
3. validation RMSE no more than 2% worse than baseline;
4. train–validation gap no more than 2× baseline.

| Model | Validation MAE gain | CV delta | Validation RMSE delta | Gap ratio | Eligible |
|---|---:|---:|---:|---:|---|
| RF tuned | −3.24% | +1.69% | +2.31% | 1.09× | No |
| ExtraTrees | −4.46% | +3.49% | +3.66% | 1.05× | No |
| GradientBoosting | +0.07% | +1.96% | −4.10% | 0.60× | No |
| HistGradientBoosting | +0.004% | +0.17% | −2.18% | 1.20× | No |

The closest candidate is HistGradientBoosting: its CV is inside the guard and RMSE is better, but its
validation MAE improvement is only 0.004%, far below the 0.25% threshold. GradientBoosting has the
best validation MAE and smallest generalisation gap, but its CV is 1.96% worse and its test MAE is the
worst of the five.

## Identification requested by the brief

| Question | Answer |
|---|---|
| Best overall model | **No unambiguous winner.** HGB wins test MAE/RMSE/R²; the original wins CV, MDAPE, P90, bias and the Economy segment. |
| Best validation model | GradientBoosting by MAE (₹2,771.25) and RMSE (₹5,054.42); its MAE edge is 0.07%. |
| Most stable model | ExtraTrees by CV fold standard deviation (₹14.36), but at a worse MAE level. |
| Best generalisation | GradientBoosting by train–validation gap (₹432.51, 0.60× baseline). |
| Segment regressions | HGB: Economy +4.69% MAE, nonstop +51.6%, AirAsia +12.1%, IndiGo +7.8%, SpiceJet +8.9%. Baseline is the safer broad model. |

## Decision

`selection.json` was written before the test slice was read. It records:

- `selected: "original_random_forest"`
- `retain_original: true`
- `test_split_used: false`

The active model, API version, canonical prediction and Phase 18/19 paths remain unchanged. Candidate
artifacts are isolated under `artifacts/phase_20/models/` and are not loadable by the API.

## Why the HGB test result does not trigger activation

The HGB test gain is real on this split, but it is **not a consistent overall improvement**:

- its median absolute percentage error is worse (13.23% vs 11.77%);
- its 90th-percentile absolute error is worse (₹7,507.69 vs ₹7,186.82);
- its mean bias is larger (+₹368.45 vs +₹297.78);
- it is worse on Economy, the majority cabin, and on nonstop itineraries;
- its canonical Economy estimate is ₹5,106.70 vs ₹3,390.58;
- its validation gain is 0.004% and its CV is worse.

Using the test result to reverse a selection locked before test access would violate the experiment's
own isolation rule. The honest conclusion is that HGB is a promising candidate for a **new,
pre-registered confirmatory experiment**, not a proven replacement.
