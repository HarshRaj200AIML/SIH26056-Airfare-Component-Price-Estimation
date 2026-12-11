# Phase 25 — Confidence Engine

Implementation: `backend/app/ml/reliability/decisions.py`.
Output is a **category plus the rules that fired** — never a percentage.

## Categories

| Category | Meaning |
| --- | --- |
| `HIGH` | adequate evidence, acceptable segment error, no material bias, valid calibration, no OOD flag |
| `MODERATE` | evidence exists but is limited, or bias is material, or an OOD flag is present, or calibration is unavailable |
| `LOW` | segment MAE more than 1.5× global MAE, or a high-severity OOD flag |
| `INSUFFICIENT_EVIDENCE` | the most specific segment has fewer than 30 rows, or no segment matched |
| `UNSUPPORTED_INPUT` | input outside the supported schema; no estimate is produced |

## Rules (in evaluation order)

1. **No matching segment** → `INSUFFICIENT_EVIDENCE`.
2. **n < 30** (`MIN_OBSERVATIONS`) → `INSUFFICIENT_EVIDENCE`.
3. `high_error` = segment MAE > `1.5 ×` global MAE (`WEAK_MAE_MULTIPLIER`).
4. `biased` = `|mean residual| / segment MAE ≥ 0.5` (`MATERIAL_BIAS_RATIO`).
5. `high_ood` = highest OOD severity `high`; `any_ood` = at least one flag.
6. `limited` = evidence bucket `limited` (30–99 rows).
7. `calibration_available` = a validated Phase 25 calibration artifact loaded.

Decision:

```
if high_error or high_ood              → LOW
else if limited or biased or any_ood
     or not calibration_available      → MODERATE
else                                   → HIGH
```

Every response also carries `rules: [{rule, passed, detail}]` with the actual numbers
(e.g. `segment MAE 10503.1901 vs global 2613.2787 (limit 1.5x)`), so a user can audit why a
category was assigned.

## Worked examples (real segments)

**Delhi→Mumbai | IndiGo | Economy** — n = 360, MAE ₹739.89, bias ₹164, coverage fine,
no OOD flag → `HIGH`.
Observed in the browser: "HIGH reliability: 360 historical observations, segment MAE 739.8881
INR, no material bias and no out-of-distribution flag."

**Bangalore→Chennai** — n = 1,474, MAE ₹2,931.81, bias −₹1,683.24
(`|bias|/MAE = 0.574 ≥ 0.5`) → `MODERATE` (biased, error otherwise acceptable).

**Hyderabad→Bangalore** — n = 1,450, MAE ₹10,503.19 vs global ₹2,613.28
(4.02× > 1.5×) → `LOW`.

**A rare route+airline pair** (training rows < 30) — OOD flag `rare`, severity medium →
`MODERATE`, outcome `PREDICTION_WITH_WARNING`.

## Why no numeric score

A number such as "87/100" invites the reading "87 % likely to be correct". No calibration study
in this phase supports that interpretation, so none is produced. The equivalent information is
published as separate, measured fields:

- evidence sufficiency (bucket + n),
- segment MAE / RMSE / P90 / bias / coverage,
- interval width and calibration status,
- OOD flags with dimensions,
- and the category derived from them.

`confidence_is_probability: false` is returned in every assessment payload as an explicit
machine-readable statement.

## Configurability

Thresholds live in `backend/app/ml/reliability/config.py` and can be overridden by environment
(`PHASE25_MIN_OBSERVATIONS`) or constructor arguments. Changing a threshold changes the
evidence version contract; bump `EVIDENCE_VERSION` when you do, so clients know the rules moved.

## Determinism

Pure functions of `(segment metrics, global MAE, OOD flags, calibration availability)`. No
randomness, no clock, no model call. Tests assert identical output for identical input and that
the category is always one of the five declared values.
