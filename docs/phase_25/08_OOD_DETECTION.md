# Phase 25 — OOD Detection

Implementation: `backend/app/ml/reliability/ood.py`. Profile artifact:
`artifacts/phase_25/ood_profile.json` (built from the **train** partition, 210,116 rows).

This is **input** out-of-distribution detection: does this itinerary resemble the rows the model
was trained on? It is deliberately **not** fare-anomaly detection — that already exists in Phase
13 and answers a different question. A rare fare is not an error and is not flagged here.

## Four outcomes, never one "suspicious" label

| Kind | Meaning | Severity |
| --- | --- | --- |
| `invalid` | value outside the supported schema (e.g. unknown cabin). The predictor refuses it. | high |
| `unseen` | category or route never appeared in training | high for airline/city/cabin, medium for route and route+airline |
| `rare` | combination exists but has fewer than 30 training rows | medium |
| `unusual` | numeric value statistically unusual for this corpus | medium, high if > 3 IQR outside the band |

Every flag carries `dimension`, `value`, `kind`, `severity`, a human `explanation` and the
`reference` it was compared against — so the UI can show *which input* triggered a warning and
*why*, rather than a generic badge.

## Reference profile

| Dimension | Reference |
| --- | --- |
| Airlines | 6: Air India, AirAsia, Go First, IndiGo, SpiceJet, Vistara |
| Source / destination cities | 6 each (Bangalore, Chennai, Delhi, Hyderabad, Kolkata, Mumbai) |
| Cabins | Business, Economy |
| Directional routes | 30 |
| Route + airline pairs | 176, of which **4 are rare** (< 30 training rows) |
| `duration_minutes` band (1st–99th pct) | 80 – 1,715 min |
| `days_left` band (1st–99th pct) | 2 – 49 days |

Numeric rule: flag when the value falls outside the 1st–99th percentile band; severity `high`
when it lies further than 3 IQR beyond the band edge, otherwise `medium`.

## Tests (in `backend/tests/test_phase25_reliability.py`)

- Known itinerary → no flags.
- Unknown airline → `unseen` / high.
- Unknown cabin → `invalid` / high.
- Route absent from training → `unseen` / medium.
- Rare route+airline pair → `rare` / medium with the training row count.
- Duration and days-left outside the band → `unusual` with the reference band.
- Extreme duration (> 3 IQR outside) → `high` severity.
- Representative input → `summarize()` counts by kind and reports the correct highest severity.
- Flags are deterministic for repeated calls.

## What it does not do

- It does not treat every rare input as an error: `rare` and `unusual` produce
  `PREDICTION_WITH_WARNING`, not a rejection.
- It does not use the fare value or its residual.
- It does not claim a reason the model is wrong — only that the input is unlike training data.
- It does not re-derive categories from the model's feature importances.
