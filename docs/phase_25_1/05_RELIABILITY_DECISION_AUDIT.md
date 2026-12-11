# Phase 25.1 — Reliability Decision Audit

Evidence: `artifacts/phase_25_1/decisions_audit.json`, produced by invoking the real
`ReliabilityService` against the recorded evidence.

## Rules under test

```
n < 30 or no segment                    → INSUFFICIENT_EVIDENCE
MAE > 1.5 × global MAE, or high OOD     → LOW
limited (30–99), or bias ≥ 0.5 × MAE,
  or any OOD, or calibration unavailable → MODERATE
otherwise                               → HIGH
```

Thresholds: `WEAK_MAE_MULTIPLIER = 1.5`, `MATERIAL_BIAS_RATIO = 0.5`,
`MIN_OBSERVATIONS = 30`; global MAE ₹2,613.2787, so the weak-error limit is ₹3,919.92.

## Case matrix

| Case | Input | Selected slice | Category | Fallback | Verdict |
| --- | --- | --- | --- | --- | --- |
| Strong route, adequate evidence | Delhi→Mumbai, IndiGo, Economy, 2.17 h | `route_airline_cabin`, n = 360, MAE ₹739.89 | `HIGH` | `PREDICTION_AVAILABLE` | correct |
| **HB Business** | Hyderabad→Bangalore, IndiGo, Business | `route_cabin`, n = 979, MAE ₹15,057.34 | `LOW` | `PREDICTION_WITH_WARNING` | correct |
| HB Business, second carrier | Hyderabad→Bangalore, Air India, Business | `route_cabin`, n = 979 | `LOW` | `PREDICTION_WITH_WARNING` | correct |
| HB Economy (favourable slice) | Hyderabad→Bangalore, IndiGo, Economy | `route_airline_cabin`, n = 188, MAE ₹626.10 | `HIGH` | `PREDICTION_AVAILABLE` | correct for the slice; **route context now disclosed** |
| Rare pair | Vistara on Hyderabad→Bangalore, Economy | `route_cabin`, n = 471, MAE ₹1,037.14 | `HIGH` | `PREDICTION_AVAILABLE` | correct: the pair has ≥ 30 training rows, so no OOD flag fires |
| Unseen city (route unrepresented) | Pune→Delhi, IndiGo | route not indexed | `LOW` | `OOD_WARNING` | correct: high-severity unseen flags |
| Unsupported airline | Emirates, Delhi→Mumbai | route slice selected | `LOW` | `OOD_WARNING` | correct at service level; the API rejects this payload with 422 first |
| Unusual duration | Delhi→Mumbai, 40 h | `route_airline_cabin` | `MODERATE` | `PREDICTION_WITH_WARNING` | correct: medium-severity numeric flag |
| Unusual days_left | Delhi→Mumbai, 1 day | `route_airline_cabin` | `MODERATE` | `PREDICTION_WITH_WARNING` | correct: 1 is below the 1st percentile (2) |
| Missing calibration | any, calibration dir empty | — | `MODERATE` | `CALIBRATION_UNAVAILABLE` | correct |

Determinism: repeated calls return byte-identical assessments (regression test
`test_assessment_is_deterministic`).

## The one real finding: HIGH slices on weak routes

Scanning all 24 `route_airline_cabin` groups belonging to the four weak routes:

| Route | LOW | MODERATE | HIGH | INSUFFICIENT |
| --- | --- | --- | --- | --- |
| Hyderabad→Bangalore | 2 | 3 | 1 | 0 |
| Delhi→Kolkata | 1 | 5 | 1 | 0 |
| Chennai→Bangalore | 2 | 4 | 1 | 0 |
| Chennai→Hyderabad | 1 | 0 | 1 | 1 |

The four `HIGH` slices are all Economy with genuinely low slice error:

| Slice | n | MAE | Bias | Route category |
| --- | --- | --- | --- | --- |
| Hyderabad-Bangalore\|IndiGo\|Economy | 188 | ₹626.10 | ₹72.56 | LOW |
| Delhi-Kolkata\|Go First\|Economy | 147 | ₹1,549.27 | ₹528.74 | LOW |
| Chennai-Hyderabad\|IndiGo\|Economy | 236 | ₹1,579.53 | ₹778.58 | LOW |
| Chennai-Bangalore\|Air India\|Economy | 132 | ₹2,382.62 | −₹796.04 | LOW |

**Decision: not forced to a lower category.** Each slice's own MAE is under the 1.5× limit, its bias
is under 0.5 × MAE, its sample is 132–236 rows, and its coverage is acceptable. Relabelling them
LOW would contradict the measurement and would be the artificial adjustment the audit brief
forbids. What was wrong was the *silence*, not the label: a user could see `HIGH` while the
dashboard said the route was weak.

Phase 25.1 therefore adds `route_context` to every assessment:

```json
"route_context": {
  "route": "Hyderabad-Bangalore", "n": 1450, "mae": 10503.1901,
  "bias": 10170.1763, "category": "LOW", "weak": true
}
```

and the prediction panel prints:

> Route-level evidence is weak: Hyderabad-Bangalore has a historical MAE of ₹10,503 over 1,450 test
> rows. This itinerary's more specific slice is shown above; the route warning still applies.

## Unreachable branches (documented, not defects)

| Branch | Why it cannot fire with this corpus |
| --- | --- |
| `INSUFFICIENT_ROUTE_EVIDENCE` | all 30 recorded routes have ≥ 30 test rows; the branch stays for datasets with a thin route |
| `UNSUPPORTED_INPUT` | schema-invalid payloads are rejected by the predictor with `422` before any assessment; the outcome exists for direct service callers |

## Confidence is never a probability

`confidence_is_probability: false` is returned in every assessment; the schema parses it; the UI
prints "A category, not a probability"; no numeric score exists anywhere in the decision path.
