# Phase 25 — Uncertainty Engine

Four uncertainty concepts are kept separate everywhere in the code, API and UI. Collapsing them
is what produces the "90 % confident" claims this phase refuses to make.

| Concept | Question answered | Source |
| --- | --- | --- |
| Point prediction | what fare does the model estimate? | Phase 3 Random Forest |
| Prediction interval | how wide is model error around that estimate? | validation-calibrated conformal width |
| Empirical reliability | how has the model actually behaved on this slice? | test-split segment metrics |
| Data sufficiency | are there enough rows to say anything? | sample-count buckets |
| OOD status | does the input look like training data? | training-distribution profile |

## Point prediction

Unchanged. Same model, same preprocessing, same canonical value (₹3,390.58 for the benchmark
itinerary) and same rounding. Phase 25 adds fields; it does not move the number.

## Prediction interval

Serving keeps the Phase 3 design: half-width per cabin (Mondrian), 80 % nominal, calibrated on
validation residuals.

Interval = `[max(0, fare − half_width), fare + half_width]`, with:
- `nominal_coverage` = 0.80,
- `empirical_coverage` = 81.92 % measured corpus-wide on test,
- `half_width` per cabin, from the **served Phase 3 artifact**: Economy ₹1,871.15,
  Business ₹9,971.65,
- the Phase 25 re-derivation (₹1,871.09 / ₹9,970.41) is published in the calibration study as an
  audit value; it differs only by the finite-sample quantile convention and is never what the
  served bounds use,
- `method` = "split conformal, absolute residuals, Mondrian by cabin",
- `calibration_split` = validation, `evaluation_split` = test.

The prediction response now reports the served bounds verbatim (`source:
"served-phase3-conformal"`), so the reliability block can never disagree with the estimate card.
A direct `assess()` call without served bounds falls back to the Phase 25 width and labels it
`source: "phase25-calibration"` (Phase 25.1 correction).

The interval is a statement about model error on this corpus under exchangeability. It is not a
ticket-price range and not a future guarantee. That sentence appears in the API payload
(`note`) and in the UI beside every interval.

## Empirical reliability

Per segment from test residuals: MAE, RMSE, median AE, P90 AE, bias, over/under-prediction
share, coverage, sample size. Shown as a table, a category and an explanation — never as a
score out of 100.

## Data sufficiency

Buckets `<30 / 30–99 / 100–499 / 500+`. A bucket is printed next to every metric. A prediction
whose most specific slice is below the minimum returns `INSUFFICIENT_EVIDENCE` and the fallback
`INSUFFICIENT_ROUTE_EVIDENCE`, while still serving the global estimate.

## OOD status

Input-side only (see [08_OOD_DETECTION.md](08_OOD_DETECTION.md)). Reported as flags with the
dimension, the supplied value and the training reference, plus a severity of `none`, `medium` or
`high`.

## How they combine (deterministic)

```
fare            ← Phase 3 model
interval        ← calibration artifact, if available, else null + CALIBRATION_UNAVAILABLE
evidence_status ← bucket(segment row count)
category        ← decisions.reliability_decision(segment, global_mae, ood, calibration)
outcome         ← decisions.fallback_decision(category, ood, calibration, route_supported)
```

Identical inputs and identical evidence version always produce the identical category, outcome
and explanation. There is no randomness, no model inference in the decision path and no time
dependency.

## Abstention without failure

The system can say "this estimate is weak" or "there is not enough evidence" **without**
refusing to answer. That is intentional: the fare is always served, the limitation is disclosed,
and only schema-invalid input produces `UNSUPPORTED_INPUT` and no estimate.
