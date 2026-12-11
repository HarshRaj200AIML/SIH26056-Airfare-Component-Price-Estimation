# Phase 25.1 — Conformal Calibration Reconciliation

Evidence: `artifacts/phase_25_1/calibration_reconciliation.json`,
`artifacts/phase_25_1/model_integrity.json`.

## The three Business values in circulation

| Value | Where it comes from | Status |
| --- | --- | --- |
| ₹5,232.00 | older Phase 3 narrative notes | **stale**; not present in any artifact, not computed by any code path |
| ₹9,971.65 | `models/phase3/conformal.json → half_width_by_cabin.Business` | **authoritative and served** |
| ₹9,970.41 | `models/phase25/calibration/conformal_v1.json` (re-derived study) | audit value, reported by the dashboard |

A repository-wide search for `5232`/`5,232` finds only the Phase 25 documents that flag the figure
as stale. No code, schema, fixture or API response contains it.

## Artifact comparison

| | Phase 3 artifact | Phase 25 artifact |
| --- | --- | --- |
| Path | `models/phase3/conformal.json` | `models/phase25/calibration/conformal_v1.json` |
| Method | split conformal, absolute residuals, Mondrian by cabin | same |
| Calibration split | validation (45,004 rows) | validation (45,004 rows) |
| Evaluation split | test (45,033 rows) | test (45,033 rows) |
| Nominal coverage | 0.80 | 0.80 / 0.90 / 0.95 |
| Quantile convention | `quantile_level_used = 0.800018`, interpolated width | `ceil((n+1)·level)/n` empirical rank |
| Economy half-width | ₹1,871.15 | ₹1,871.09 |
| Business half-width | ₹9,971.65 | ₹9,970.41 |
| Measured coverage | 81.92 % overall; Economy 83.42 %, Business 78.39 % | identical (same test rows) |

The two artifacts use the same residuals on the same split; only the finite-sample quantile rule
differs. The resulting gaps are ₹0.06 (Economy) and ₹1.24 (Business), i.e. 0.003 % and 0.012 % of
the width. They are not comparable as "different measurements"; they are the same measurement under
two rounding conventions.

## Which value is used where (after Phase 25.1)

| Surface | Width used | Label |
| --- | --- | --- |
| Prediction card (`/predict` → `/results`) | Phase 3 ₹1,871.15 / ₹9,971.65 | "split conformal (Mondrian by cabin)" |
| Reliability block in the prediction response | **the same bounds, verbatim** | `source: "served-phase3-conformal"` |
| Reliability dashboard calibration table | Phase 25 study (₹1,871.09 / ₹9,970.41, plus 90 % and 95 %) | "measured study" |
| `GET /api/v1/reliability/cabins` | Phase 25 study widths | audit |
| Direct `assess()` without served bounds | Phase 25 width | `source: "phase25-calibration"` |

Before 25.1 the prediction page showed both widths at once (card ₹1,871.15, panel ₹1,871.09), which
is the inconsistency this audit corrects.

## Economy values

| | Phase 3 | Phase 25 | Delta |
| --- | --- | --- | --- |
| Half-width | ₹1,871.15 | ₹1,871.09 | −₹0.06 |
| Measured coverage (test, n = 31,607) | 83.42 % | 83.42 % | 0.00 pp |
| Nominal interval width (2 × half-width) | ₹3,742.30 | ₹3,742.18 | −₹0.12 |

Both are reported. Nothing is hidden or rounded away. Note that the Phase 3 artifact's
`coverage_by_cabin.Economy.mean_width_inr` is ₹3,740.59, which is *not* `2 × 1,871.15`: Phase 3
measures the width of the emitted bounds, including the lower bound clamp at ₹1 for cheap fares.
The Phase 25 study reports `2 × half_width`. The two mean-width fields use different definitions
and should not be subtracted from each other; the nominal comparison above is the like-for-like one.

## 90 % and 95 % levels (Phase 25 study only)

| Cabin | Level | Width | Coverage |
| --- | --- | --- | --- |
| Economy | 90 % | ₹2,773.75 | 90.87 % |
| Economy | 95 % | ₹4,086.65 | 95.64 % |
| Business | 90 % | ₹13,639.23 | 87.04 % |
| Business | 95 % | ₹20,309.47 | 98.47 % |

Only the 80 % level is served, because that is the level the Phase 3 interval was calibrated for.
There is no temporal guarantee: the dataset has no booking timestamp.
