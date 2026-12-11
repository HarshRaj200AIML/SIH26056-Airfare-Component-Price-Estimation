# Phase 20 — Executive Summary

## Status

**COMPLETE**, with one documented pre-existing backend failure and the original model retained.

## Core result

Phase 20 trained and evaluated four new candidates against the protected Phase 3 RandomForest on the
same 210,116 training rows, 45,004 validation rows and 45,033 untouched test rows.

| Model | CV MAE | Validation MAE | Test MAE | Test RMSE | Test R² |
|---|---:|---:|---:|---:|---:|
| Original RandomForest | **₹2,729.95** | ₹2,773.20 | ₹2,613.28 | ₹4,739.32 | 0.953121 |
| RF tuned | ₹2,776.18 | ₹2,863.15 | ₹2,690.29 | ₹4,828.06 | 0.951349 |
| ExtraTrees | ₹2,825.10 | ₹2,897.00 | ₹2,681.27 | ₹4,832.05 | 0.951268 |
| GradientBoosting | ₹2,783.56 | **₹2,771.25** | ₹2,758.93 | ₹4,853.00 | 0.950845 |
| HistGradientBoosting | ₹2,734.58 | ₹2,773.08 | **₹2,581.32** | **₹4,566.78** | **0.956472** |

**No candidate cleared all four pre-registered selection guards.** HistGradientBoosting came closest
(CV within 0.17%, validation RMSE 2.18% better) but its validation MAE improvement was only 0.004%,
far below the required 0.25%. GradientBoosting had the best validation MAE and smallest generalization
gap, but its CV was 1.96% worse and its test MAE was the worst.

## The honest HGB caveat

HGB is the only candidate with a better independent-test MAE, RMSE and R². That gain is **not a
consistent overall improvement**:

- test MDAPE is worse (13.23% vs 11.77%);
- P90 absolute error is worse (₹7,507.69 vs ₹7,186.82);
- mean bias is larger (+₹368.45 vs +₹297.78);
- Economy MAE is worse (+4.69%) and nonstop MAE is much worse (+51.6%);
- AirAsia, IndiGo and SpiceJet are worse;
- validation is a statistical tie and CV is slightly worse;
- the canonical Economy estimate moves from ₹3,390.58 to ₹5,106.70.

Using that test result to reverse a selection locked before test access would violate the phase's
test-isolation rule. HGB is therefore a candidate for a **new pre-registered confirmation study**, not
an activated replacement.

**NO SUPERIOR CANDIDATE FOUND — ORIGINAL MODEL RETAINED.**

## Baseline protection

| Check | Result |
|---|---|
| Original SHA-256 before/after | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` (unchanged) |
| Original size | 8,153,468 bytes (unchanged) |
| Feature order / 75 transformed columns | unchanged |
| Canonical estimate | ₹3,390.58 (unchanged) |
| Canonical interval | ₹1,519.43 – ₹5,261.73 (unchanged) |
| Active API version | `phase3-v1.0.0` (unchanged) |
| Candidate isolation | all four candidates only under `artifacts/phase_20/models/` |

## Dataset and leakage

- 300,153 rows, 0 missing, 0 exact duplicates, 0 removed.
- Split 210,116 / 45,004 / 45,033, group-disjoint by itinerary; overlap 0.
- Dataset fingerprint `e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b`.
- Reconstructed validation/test metrics reproduce Phase 3 to four decimals.
- Test rows used in training: 0. Selection written before test access.
- No temporal features invented; no date exists in the source.

## Acceptance criteria

| # | Criterion | Status |
|---:|---|---|
| 1 | Original hash unchanged | Pass |
| 2 | Original pipeline preserved | Pass |
| 3 | Canonical prediction unchanged | Pass |
| 4 | Dataset integrity verified | Pass |
| 5 | No test-set leakage | Pass |
| 6 | Multiple candidates evaluated | Pass (4 new + baseline) |
| 7 | Cross-validation completed | Pass |
| 8 | Independent test comparison completed | Pass |
| 9 | Overfitting assessed | Pass |
| 10 | Segment-wise evaluation documented | Pass |
| 11 | Candidate artifacts isolated | Pass |
| 12 | Phase 18 functional | Pass (37/37) |
| 13 | Phase 19 functional | Pass (35/35) |
| 14 | Full regression executed | Pass (with 1 documented pre-existing failure) |
| 15 | Documentation and evidence present | Pass (19 reports + evidence) |

## Verification snapshot

- Dedicated Phase 20 tests: **17 passed**.
- Full backend: **363 passed, 10 skipped, 1 pre-existing failure**.
- Frontend: **72 passed**, typecheck and production build pass.
- Playwright: **18 passed**.
- Bandit: **0 findings**; npm audit production: **0 vulnerabilities**; pip-audit: **8 pre-existing
  advisory entries in 3 packages**.
- Final integrity: **all 11 checks pass**.

## Where to look

- [01 Workspace and baseline](01_WORKSPACE_AND_BASELINE_AUDIT.md)
- [02 Dataset](02_DATASET_AUDIT.md)
- [03 Leakage](03_DATA_QUALITY_AND_LEAKAGE.md)
- [09 Comparison](09_MODEL_COMPARISON.md)
- [11 Route and cabin](11_ROUTE_AND_CABIN_ANALYSIS.md)
- [16 Regression](16_BACKEND_AND_FRONTEND_REGRESSION.md)
- [18 Final handover](18_FINAL_HANDOVER.md)
- Evidence: `artifacts/phase_20/evidence/`
