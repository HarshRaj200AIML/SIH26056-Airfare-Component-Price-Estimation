# 07 — Model Selection Explanation

## Conclusion

**Original Random Forest remains active.** The selected key in Phase 20 is `original_random_forest`; `retain_original: true`; the test split was not used to choose the model.

**HistGradientBoosting is experimental and not approved.** It has the best aggregate held-out test MAE, RMSE and R², but it did not satisfy the pre-registered selection criteria, and it regresses on several important segments.

## Recorded selection guards

| Guard | Requirement | Best candidate evidence | Individually met? |
|---|---|---|---|
| Validation MAE improvement | ≥ 0.25% | Gradient Boosting +0.0702% | No |
| CV MAE delta | ≤ 0.5% worse | HGB +0.1697% | Yes |
| Validation RMSE delta | ≤ 2.0% worse | Gradient Boosting −4.0976% | Yes |
| Train–validation gap | ≤ 2.0× baseline | Gradient Boosting 0.6034× | Yes |

Meeting an individual threshold does not approve a candidate. No candidate met all four.

## Candidate guard table

| Candidate | Validation MAE gain | CV delta | Validation RMSE delta | Gap ratio | Eligible |
|---|---:|---:|---:|---:|---|
| Tuned RF | −3.2437% | +1.6937% | +2.3088% | 1.0921× | No |
| Extra Trees | −4.4643% | +3.4854% | +3.6608% | 1.0452× | No |
| Gradient Boosting | +0.0702% | +1.9638% | −4.0976% | 0.6034× | No |
| HistGradientBoosting | +0.0044% | +0.1697% | −2.1785% | 1.1975× | No |

HGB's validation MAE improvement is only 0.0044%, far below the required 0.25%. Its CV delta and RMSE delta pass, and its gap ratio is within 2×, but the primary improvement guard fails.

## Why aggregate test gains were not sufficient

HGB test MAE is ₹2,581.32 versus ₹2,613.28 (−₹31.96, or −1.22%). Its test RMSE is ₹4,566.78 versus ₹4,739.32 and R² is 0.956472 versus 0.953121. Those are real aggregate improvements. They are not the whole decision:

- **Worse MDAPE:** 13.2325% versus 11.7669%.
- **Worse P90 absolute error:** ₹7,507.69 versus ₹7,186.82.
- **Higher mean bias:** +₹368.45 versus +₹297.78.
- **Economy MAE worse by 4.69%:** ₹1,260.13 versus ₹1,203.68 on 31,607 rows.
- **Nonstop MAE worse by 51.6%:** ₹1,073.44 versus ₹708.07 on 5,666 rows.
- **Segment inconsistency:** across 58 segments with n ≥ 100, HGB was better on 28 and worse on 30; across the 30 recorded routes it is 15/15; across six airlines it is better on 2 and worse on 4.

A small aggregate test gain can hide a robustness regression. The dashboard presents the test metrics, validation metrics, CV and segment evidence side by side so the user can see that distinction.

## Dashboard presentation

The selection panel shows:

1. The exact active-model statement.
2. Four guard cards with their thresholds and actual evidence.
3. A candidate table with recorded deltas and `not eligible` status.
4. A plain-language explanation of why a small aggregate gain is insufficient.
5. The test-split integrity statement (`test_split_used: false`).

No UI element labels HGB as approved. `StatusBadge` renders only `Original Random Forest` as `Active · approved`; all candidates render `Experimental · not approved`.

## Source evidence

- `artifacts/phase_20/metadata/selection.json`
- `artifacts/phase_20/model_comparison.csv`
- `artifacts/phase_20/segment_metrics.csv`
- `artifacts/phase_20/metadata/residuals.json`
- API snapshot: `artifacts/phase_21/evidence/overview.json`
