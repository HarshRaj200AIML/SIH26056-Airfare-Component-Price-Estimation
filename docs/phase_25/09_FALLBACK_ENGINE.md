# Phase 25 — Safe Fallback Engine

Implementation: `decisions.fallback_decision()`; surfaced as `fallback` in the prediction
assessment and on the dashboard.

## Six outcomes

| Outcome | Serves a prediction | When |
| --- | --- | --- |
| `PREDICTION_AVAILABLE` | yes | HIGH evidence, no warning |
| `PREDICTION_WITH_WARNING` | yes | MODERATE / LOW / INSUFFICIENT_EVIDENCE, or any OOD flag |
| `INSUFFICIENT_ROUTE_EVIDENCE` | yes | route has fewer than the minimum rows for a route assessment |
| `OOD_WARNING` | yes | a high-severity OOD flag (unknown airline/city/cabin, extreme numeric value) |
| `CALIBRATION_UNAVAILABLE` | yes | no validated Phase 25 calibration artifact |
| `UNSUPPORTED_INPUT` | **no** | input outside the supported schema |

Order of evaluation is fixed: `UNSUPPORTED_INPUT` → `OOD_WARNING` → `INSUFFICIENT_ROUTE_EVIDENCE`
→ `CALIBRATION_UNAVAILABLE` → `PREDICTION_WITH_WARNING` → `PREDICTION_AVAILABLE`.

## Rules honoured

- **Never a fake confidence estimate.** The outcome carries the measured category and the rules
  that produced it.
- **Never silently substitute a different route.** The segment key reported is the one that was
  used; the estimate is the global model's estimate for the submitted itinerary.
- **Never silently switch models.** Only the Phase 3 model is loaded by the serving path.
- **Never invent a historical average.** Missing evidence yields a null, not a number.
- **Preserve valid predictions.** Warnings never remove the estimate; only schema-invalid input
  does, and that path already existed before Phase 25.
- **Safe explanation for every decision.** Each outcome returns a plain-language `reason`.
- **Warnings are not API failures.** The prediction endpoint returns `200` with a warning block;
  reliability endpoints return `503` only when their evidence artifacts are missing.

## Determinism

`fallback_decision` is a pure function of `(assessment, ood, calibration_available,
route_supported, input_supported)`. Identical inputs and the same evidence version always give
the same outcome and reason. Tests cover each branch and repeat-call equality.

## Backward compatibility

`PredictionResponse.reliability` is optional and defaults to `null`:

- Existing clients that ignore it are unaffected.
- If evidence cannot be loaded, the field is `null` and the estimate is served as before.
- No existing field changed name, type or meaning; the response contract is additive only.
