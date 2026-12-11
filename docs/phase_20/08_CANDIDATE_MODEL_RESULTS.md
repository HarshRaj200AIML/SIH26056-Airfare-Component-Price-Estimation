# Phase 20 — Candidate Model Results

All values are actual measurements from the Phase 20 artifacts. Test rows were not used for tuning or
selection.

## Validation and test metrics

| Model | CV MAE | Validation MAE | Validation RMSE | Test MAE | Test RMSE | Test R² | Test MDAPE | Test P90 abs | Test bias | Artifact |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Original RandomForest | **2,729.95** | 2,773.20 | 5,270.37 | 2,613.28 | 4,739.32 | 0.953121 | **11.77%** | **7,186.82** | **+297.78** | 8.15 MB |
| RF tuned | 2,776.18 | 2,863.15 | 5,392.06 | 2,690.29 | 4,828.06 | 0.951349 | 12.22% | 7,739.83 | +286.67 | 14.00 MB |
| ExtraTrees | 2,825.10 | 2,897.00 | 5,463.31 | 2,681.27 | 4,832.05 | 0.951268 | 12.42% | 7,556.35 | +274.70 | 8.14 MB |
| GradientBoosting | 2,783.56 | **2,771.25** | **5,054.42** | 2,758.93 | 4,853.00 | 0.950845 | 13.67% | 7,523.41 | +409.36 | 0.33 MB |
| HistGradientBoosting | 2,734.58 | 2,773.08 | 5,155.56 | **2,581.32** | **4,566.78** | **0.956472** | 13.23% | 7,507.69 | +368.45 | 0.89 MB |

Bold marks the best value in each column. Note that **no single model wins every column**: HGB wins test
MAE/RMSE/R², the baseline wins median error, tail error, bias and CV, and GB wins validation MAE/RMSE.

## Per-candidate assessment

### RF tuned

- Validation MAE worsened by 3.24% and RMSE by 2.31%.
- CV worsened by 1.69%; the tuned configuration is not an improvement.
- Test MAE ₹2,690.29, worse than baseline by 2.95%.
- Artifact grew from 8.15 MB to 14.0 MB (200 trees, no bootstrap).
- Fit time 345.8 s versus the baseline's recorded 102.5 s.
- **Rejected.**

### ExtraTrees

- Validation MAE ₹2,897.00, worst of the candidates (-4.46% vs baseline).
- CV ₹2,825.10 (+3.49%); test MAE ₹2,681.27 (+2.60%).
- Most stable CV across folds (std ₹14.36), but at a worse level.
- Artifact 8.14 MB; fit 197.7 s.
- **Rejected.**

### GradientBoosting

- Validation MAE ₹2,771.25, 0.07% better than baseline — below the 0.25% threshold.
- Validation RMSE ₹5,054.42, 4.10% better; test RMSE ₹4,853.00, 2.40% worse.
- CV ₹2,783.56 (+1.96%), outside the 0.5% guard.
- Test MAE ₹2,758.93 (+5.57%), the worst test MAE.
- Small artifact (0.33 MB) and fast fit (101.9 s), but no consistent gain.
- **Rejected.**

### HistGradientBoosting

- Validation MAE ₹2,773.08, a statistical tie with baseline (0.004% better); below the 0.25% guard.
- Validation RMSE 2.18% better; CV 0.17% worse (inside the 0.5% guard).
- Test MAE 1.22% better, RMSE 3.64% better, R² 0.956472 vs 0.953121.
- However: test MDAPE worse (13.23% vs 11.77%), P90 absolute error worse (₹7,507.69 vs ₹7,186.82),
  bias larger (+₹368.45 vs +₹297.78), canonical Economy prediction ₹5,106.70 versus ₹3,390.58.
- Segment analysis: better on Business (-4.05% MAE) and some routes, worse on Economy (+4.69% MAE),
  nonstop itineraries (+51.6% MAE), AirAsia (+12.1%), IndiGo (+7.8%) and SpiceJet (+8.9%).
- Artifact 0.89 MB, fit 9.3 s, fastest single-row inference (10.9 ms warm).
- **Not eligible under the pre-registered rule.** Its test-only aggregate gain is not consistent across
  robust error metrics or the largest cabin segment, so it is not evidence of a genuine overall
  improvement.

## Canonical candidate predictions

| Model | Canonical Economy estimate |
|---|---:|
| Original | **₹3,390.58** |
| RF tuned | ₹2,777.77 |
| ExtraTrees | ₹3,844.09 |
| GradientBoosting | ₹4,800.83 |
| HistGradientBoosting | ₹5,106.70 |

The served prediction remains ₹3,390.58. Candidate values are experimental and not exposed by the API.

## Conclusion

No candidate met all pre-registered eligibility guards. The original Phase 3 model remains the
selection winner; see [09_MODEL_COMPARISON.md](09_MODEL_COMPARISON.md) for the eligibility table and
[18_FINAL_HANDOVER.md](18_FINAL_HANDOVER.md) for the handover.
