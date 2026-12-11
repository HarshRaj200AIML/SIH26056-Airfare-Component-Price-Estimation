# 13 — Dataset and Evaluation Limitations

## Dataset facts recorded by Phase 20

| Fact | Value |
|---|---|
| Original rows | 300,153 |
| Raw columns | 12 |
| Model features | 20 |
| Transformed columns | 75 |
| Independent test rows | 45,033 |
| Split | `group_random`, seed 42 |
| Split counts | train 210,116 · validation 45,004 · test 45,033 |
| Group overlap | none |
| Missing cells | 0 |
| Exact duplicate rows | 0 |
| Dataset fingerprint | `e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b` |
| Raw source hash | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |

The split is group-disjoint, not time-based. The test rows were not used to select the model (`test_split_used: false`).

## Limitations shown in the dashboard

1. The source corpus has no per-row departure date, so weekday, month, season, holiday and festival effects are not trained.
2. `days_left` is the published booking window, not a real calendar date or booking timestamp.
3. The dashboard reports historical model estimates only; it has no live airline prices, inventory or availability.
4. Test metrics describe one group-disjoint holdout split and do not guarantee future fare accuracy.
5. Segment metrics with small samples are less reliable; the recorded evidence set has a minimum segment size of 485 test rows.
6. Hyderabad–Bangalore Business is materially weak for every evaluated model.
7. HistGradientBoosting is experimental: better aggregate test MAE/RMSE/R² did not survive the pre-registered validation, CV and robustness checks.
8. No PostgreSQL, Redis, Docker or Caddy service is involved in this read-only dashboard.

## Additional interpretation guardrails

- A high R² is not the same as good fare accuracy; rupee errors are shown beside it.
- Route, airline and cabin results are error slices, not pricing-behaviour claims.
- The dashboard does not call the test metrics “production validation”; one holdout split is not a production guarantee.
- The original model’s Business bias and Hyderabad–Bangalore weakness remain visible and are not softened.

## UI placement

The dataset facts and limitations are in the final section, after the model, segment and residual evidence. The fingerprint is displayed in a monospace block so it can be independently checked. The API returns only human-readable source labels (not filesystem paths).

## Source evidence

- `artifacts/phase_20/data/dataset_audit.json`
- `artifacts/phase_20/metadata/selection.json`
- `artifacts/phase_20/metadata/residuals.json`
- API snapshot: `artifacts/phase_21/evidence/limitations.json`
