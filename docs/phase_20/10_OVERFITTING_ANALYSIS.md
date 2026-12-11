# Phase 20 — Overfitting and Generalization Analysis

## Train / validation / test gaps

| Model | Train MAE | Validation MAE | Test MAE | Train–validation gap | Gap vs baseline | CV MAE std | CV−train gap |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | ₹2,056.47 | ₹2,773.20 | ₹2,613.28 | ₹716.72 | 1.00× | ₹50.35 | ₹759.31 |
| RF tuned | ₹2,080.43 | ₹2,863.15 | ₹2,690.29 | ₹782.73 | 1.09× | ₹41.03 | ₹743.77 |
| ExtraTrees | ₹2,147.86 | ₹2,897.00 | ₹2,681.27 | ₹749.14 | 1.05× | ₹14.36 | ₹706.71 |
| GradientBoosting | ₹2,338.74 | ₹2,771.25 | ₹2,758.93 | ₹432.51 | 0.60× | ₹40.02 | ₹527.00 |
| HistGradientBoosting | ₹1,914.78 | ₹2,773.08 | ₹2,581.32 | ₹858.29 | 1.20× | ₹26.54 | ₹898.48 |

“Gap” is held-out error minus train error, so positive means the model does worse out of sample.

## Interpretation

- **No candidate shows catastrophic overfitting.** Every train–validation gap is within 2× baseline.
- **HGB has the lowest train error and the largest gap.** Its train MAE is ₹1,914.78 versus baseline
  ₹2,056.47, and its validation gap is 1.20× baseline. Its test MAE is the best, but its validation
  MAE is a tie and its CV is slightly worse. This pattern is consistent with a model that fits the
  training distribution harder and gets a split-specific test benefit, not with a uniformly better
  learner.
- **GradientBoosting generalizes most tightly** (gap ₹432.51, 0.60× baseline), but its absolute
  validation error is only 0.07% better and its test MAE is the worst. A small gap does not make it
  the best model.
- **ExtraTrees is the most stable across CV folds** (std ₹14.36), but its mean CV MAE is 3.49% worse.
  Stability at a worse level is not superiority.
- **RF tuned is worse on every held-out partition** and has the largest artifact. Tuning moved the
  model away from the baseline's regularization.

## Residual patterns

- Baseline test residuals: mean +₹297.78, std ₹4,729.95, skew −0.241, kurtosis 9.20.
- HGB test residuals: mean +₹368.45, std ₹4,551.90, skew −0.243, kurtosis 9.26.
- Both models over-predict the cheap deciles and decile 7, and under-predict the most expensive
  decile. HGB improves the top decile but worsens the cheap deciles.
- Extreme errors remain large for both (baseline max ₹52,268; HGB max ₹53,400), driven by the
  Hyderabad–Bangalore Business segment and the long Business fare tail.

## Conclusion

The experiment does not support replacing the baseline. HGB's test-only aggregate advantage is offset
by worse robust error metrics, a larger generalization gap, worse Economy/nonstop behaviour and a
validation result indistinguishable from baseline. No candidate is both more accurate and more stable.
