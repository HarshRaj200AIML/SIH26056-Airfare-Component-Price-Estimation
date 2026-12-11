# Phase 25 — Conformal Calibration

Evidence: `artifacts/phase_25/calibration.json`, artifact
`models/phase25/calibration/conformal_v1.json`. The Phase 3 artifact
`models/phase3/conformal.json` was read and left untouched.

## Method

Split conformal prediction on absolute residuals, Mondrian (grouped) by cabin:

1. Predict the validation split (45,004 rows) with the served model.
2. Per cabin, take `|predicted − actual|`.
3. Width = the empirical quantile at the requested level, using the finite-sample correction
   `ceil((n + 1) * level) / n`.
4. Measure coverage on the **test** split (45,033 rows) — never used to fit a width.

**Leakage guard (explicit):** widths are computed only from validation residuals. The test
split is read exactly once, for measurement. A unit test asserts the calibration function
cannot see test rows, and another asserts changing test data does not change the stored width.

## Levels measured (80 / 90 / 95 %)

### Per cabin (measured study; serving keeps the Phase 3 widths)

The prediction endpoint serves the Phase 3 artifact widths (₹1,871.15 / ₹9,971.65). The Phase 25
values below are the independently re-derived study and are reported by the reliability block as
`phase25-calibration` only when no served bounds exist. The two differ by ₹0.06 and ₹1.24.

| Cabin | Level | Half-width | Coverage | n | Mean width |
| --- | --- | --- | --- | --- | --- |
| Economy | 80 % | ₹1,871.09 | 83.42 % | 31,607 | ₹3,742.18 |
| Economy | 90 % | ₹2,773.75 | 90.87 % | 31,607 | ₹5,547.50 |
| Economy | 95 % | ₹4,086.65 | 95.64 % | 31,607 | ₹8,173.30 |
| Business | 80 % | ₹9,970.41 | 78.39 % | 13,426 | ₹19,940.82 |
| Business | 90 % | ₹13,639.23 | 87.04 % | 13,426 | ₹27,278.46 |
| Business | 95 % | ₹20,309.47 | 98.47 % | 13,426 | ₹40,618.94 |

### One-width-for-all (measured, not served)

| Level | Half-width | Coverage | Mean width |
| --- | --- | --- | --- |
| 80 % | ₹3,644.04 | 79.35 % | ₹7,288.08 |
| 90 % | ₹7,634.73 | 90.68 % | ₹15,269.46 |
| 95 % | ₹11,249.24 | 94.70 % | ₹22,498.48 |

A single global 80 % width covers only 43.92 % of Business rows while over-covering Economy
(94.40 %); this is the recorded justification for keeping Mondrian widths.

## Comparison with the Phase 3 artifact

| | Phase 3 | Phase 25 re-derived | Difference |
| --- | --- | --- | --- |
| Economy half-width (80 %) | ₹1,871.15 | ₹1,871.09 | −₹0.06 |
| Business half-width (80 %) | ₹9,971.65 | ₹9,970.41 | −₹1.24 |
| Measured coverage | 81.92 % | 81.92 % | 0.00 pp |

The differences come from the quantile convention (`ceil((n+1)α)/n` vs the Phase 3
interpolation). They are documented rather than "fixed": the Phase 3 file remains the served
artifact, and Phase 25's separately versioned file is what the reliability service reports so a
reader can audit how the widths were produced.

Note: some earlier Phase 3 documentation quotes Business ₹5,232.00. That figure is not in the
artifact and is not served; the artifact value (₹9,971.65) is the operative one. Flagged as a
documentation inconsistency in [15_LIMITATIONS_AND_BLOCKERS.md](15_LIMITATIONS_AND_BLOCKERS.md).

## Coverage by route

`route_calibration_research.json` measures coverage per route for the 29 routes with ≥ 500 test
rows. Mean cabin-level coverage on those routes: 81.74 %. Extremes:

| Route | n | Coverage at cabin width | MAE |
| --- | --- | --- | --- |
| Hyderabad→Bangalore | 1,450 | 32.76 % | ₹10,503.19 |
| Delhi→Kolkata | 1,804 | 69.07 % | ₹4,038.63 |
| Bangalore→Hyderabad | 1,926 | 76.58 % | ₹3,346.93 |
| Mumbai→Kolkata | 2,623 | 87.61 % | ₹1,734.37 |
| Bangalore→Delhi | 2,200 | 89.27 % | ₹2,170.24 |

Per-route widths are measured but not served; see
[04_ROUTE_SPECIFIC_MODEL_RESEARCH.md](04_ROUTE_SPECIFIC_MODEL_RESEARCH.md).

## Explicit limits

- Coverage holds under exchangeability of calibration and test rows. There is no temporal
  guarantee; the dataset has no booking timestamp.
- Measured coverage is 78.39 % for Business at 80 % nominal — a real under-coverage on this
  corpus, reported as measured, not adjusted away.
- An interval expresses model error, not a bookable fare range.
