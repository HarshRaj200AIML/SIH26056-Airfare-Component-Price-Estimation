# 10 — Cabin Analysis

## Recorded cabins

Only two cabin categories exist in the Phase 20 segment evidence: Economy and Business. The dashboard does not invent an “Other” cabin.

| Cabin | Test rows | Original MAE | HGB MAE | Original RMSE | HGB RMSE | Difference | Better |
|---|---:|---:|---:|---:|---:|---:|---|
| Business | 13,426 | ₹5,931.71 | ₹5,691.60 | ₹8,137.89 | ₹7,785.64 | −4.05% | Candidate |
| Economy | 31,607 | ₹1,203.68 | ₹1,260.13 | ₹1,967.49 | ₹1,991.49 | **+4.69%** | Original |

Recorded R² values:

- Economy: original 0.727190, HGB 0.720494.
- Business: original 0.607913, HGB 0.641121.

## Interpretation

HGB improves Business MAE by ₹240.11 (−4.05%) but worsens Economy MAE by ₹56.45 (+4.69%). Economy is the larger segment by test rows (31,607 vs 13,426), so this is not a negligible trade-off. The dashboard explicitly calls out the Economy regression in a warning panel and highlights the Economy row; it does not hide segment regressions behind the better aggregate test MAE.

The broader documented weakness is Business bias: the active model over-predicts Business substantially, and Hyderabad–Bangalore Business is recorded separately with very large positive bias. HGB improves some of that Business error but still over-predicts.

## UI behaviour

The cabin section is a table of recorded metrics. If a future evidence set includes a cabin with too few samples, the API/UI warning path marks it `small sample`; R² is omitted where not statistically meaningful in the source evidence. The section states that cabin error is model error, not an airline pricing claim.

## Source evidence

- `artifacts/phase_20/segment_metrics.csv` (`segment=class`)
- `artifacts/phase_20/metadata/residuals.json`
- API snapshot: `artifacts/phase_21/evidence/cabins.json`
