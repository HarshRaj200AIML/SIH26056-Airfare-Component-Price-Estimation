# Phase 10 — `/api/v1/advice` contract

The Phase 9 data contract (`docs/phase_9/data_contracts.md` §1) fixed the shape; this document records
what was implemented and verified. Everything below was observed on a running instance against
PostgreSQL 16 and model `phase3-v1.0.0`.

## 1. Endpoint

```
POST /api/v1/advice
Content-Type: application/json
```

* Public, like `/api/v1/predict`: no API key is required or read.
* Rate limited by the existing middleware — 60 requests / 60 s per client by default, shared with
  `/predict`; exceeding it returns `429` with `error.code = "RATE_LIMITED"` and `Retry-After`.
* Response header `X-Request-ID` carries the same id as the body's `request_id`.
* OpenAPI: documented under the `advice` tag with both example payloads.

## 2. Request

`AdviceRequest` **extends** `PredictionRequest`, so the itinerary fields, their support ranges and
their validators are identical to `/predict` (`extra="forbid"` — unknown fields are rejected).

| Field | Type | Required | Constraints |
| --- | --- | --- | --- |
| `airline` | string | yes | one of the six trained carriers |
| `source_city` | string | yes | trained city, must differ from destination |
| `destination_city` | string | yes | trained city, directional route must exist |
| `duration` | number | yes | > 0, ≤ 60 h, finite |
| `stops` | `zero` \| `one` \| `two_or_more` | yes | trained categories |
| `days_left` | integer | yes | 1–49 |
| `cabin` | string | yes | `Economy` \| `Business` |
| `departure_slot`, `arrival_slot` | string | no | trained slots; API default reported in `warnings` |
| `quoted_fare` | number | no | > 0, ≤ 1,000,000 INR, finite |
| `max_budget` | number | no | > 0, ≤ 1,000,000 INR, finite |
| `risk_preference` | `low` \| `medium` \| `high` | no | default `medium` |

Example:

```json
{
  "airline": "IndiGo",
  "source_city": "Delhi",
  "destination_city": "Mumbai",
  "duration": 2.17,
  "stops": "zero",
  "days_left": 15,
  "cabin": "Economy",
  "quoted_fare": 6500,
  "max_budget": 5000,
  "risk_preference": "medium"
}
```

## 3. Response `200`

```json
{
  "success": true,
  "request_id": "af73acf4a0ca4c0f8a187b8d293786b7",
  "generated_at": "2026-11-17T06:39:02Z",
  "decision": "wait",
  "reason_code": "quote_above_band",
  "confidence": "low",
  "prediction": {
    "estimated_fare": 3390.58,
    "currency": "INR",
    "lower_bound": 1519.43,
    "upper_bound": 5261.73,
    "interval_nominal_coverage": 0.8,
    "interval_empirical_coverage_pct": 81.92,
    "interval_method": "split conformal (Mondrian by cabin)",
    "interval_note": "model-error bounds from split conformal prediction, not a guaranteed airfare range"
  },
  "model": {"name": "Random Forest", "version": "phase3-v1.0.0", "family": "bagging", "algorithm": "random_forest"},
  "quote_comparison": {
    "quoted_fare": 6500,
    "delta_inr": 3109.42,
    "delta_pct": 91.71,
    "position": "above",
    "within_interval": false,
    "lower_bound": 1519.43,
    "upper_bound": 5261.73
  },
  "potential_savings": {
    "low_inr": 1238.27,
    "high_inr": 3109.42,
    "note": "A possible overpayment against the model estimate, not a guaranteed saving: the model does not forecast fares, so a cheaper price cannot be promised."
  },
  "budget": {"max_budget": 5000, "within_budget": false, "headroom_inr": -1500},
  "rationale": "The quoted 6,500.00 INR is above the model's upper bound of 5,261.73 INR, so it is poor value against the model's expectation of 3,390.58 INR. WAIT here means \"do not accept this quote yet\" — it is not a forecast that the fare will fall.",
  "key_factors": ["quote_above_model_band", "interval_width_110.37pct_of_estimate", "risk_medium_tolerance_1.0", "budget_below_estimate_by_1580.42"],
  "limitations": ["The model estimates a fare from historical patterns; it does not forecast future prices.", "..."],
  "provenance": {
    "source": "model_estimate",
    "observed": false,
    "model_version": "phase3-v1.0.0",
    "confidence": "low",
    "generated_at": "2026-11-17T06:39:02Z",
    "limitations": ["..."]
  },
  "persisted": true,
  "scenario_id": "af73acf4a0ca4c0f8a187b8d293786b7",
  "recommendation_id": 6,
  "created_at": "2026-11-17T06:39:02Z"
}
```

Note the example's budget interaction: with `max_budget: 5000` present and the quote above it, rule 4
(`over_budget`) fires rather than rule 6. The `potential_savings` block appears because the quote is
also above the interval's upper bound; the decision remains `wait`.

### Field semantics

| Field | Meaning |
| --- | --- |
| `decision` | `book` \| `wait` \| `insufficient_evidence` — nothing else |
| `reason_code` | the rule that fired: `no_quote`, `interval_too_wide`, `budget_below_estimate`, `over_budget`, `quote_below_band`, `quote_above_band`, `quote_within_band`, `interval_unavailable` |
| `confidence` | `low` \| `medium` \| `high` \| `unknown`; from interval width only |
| `quote_comparison` | `null` when no quote was supplied; `position` is relative to the risk-adjusted band |
| `potential_savings` | only when the quote exceeds the interval; a range, never a promise |
| `budget` | `null` values when no budget was supplied |
| `key_factors` | machine-readable evidence strings (`quote_*`, `interval_width_*`, `risk_*`, `budget_*`) |
| `limitations` | restated on every response; identical to `provenance.limitations` |
| `persisted`, `scenario_id`, `recommendation_id` | persistence outcome; ids are `null` when not stored |
| `provenance.observed` | always `false`: estimates are not observations |

## 4. Errors

All errors use the Phase 4 envelope (`success: false`, `error.code`, `error.message`, optional
`error.details`, `status`, `request_id`).

| Status | `error.code` | Cause |
| --- | --- | --- |
| 422 | `VALIDATION_ERROR` | schema violation (e.g. `days_left = 0`, `quoted_fare = 0`, unknown field) |
| 422 | `UNKNOWN_CATEGORY` | airline/city/cabin not in the trained model (`details.field`, `details.allowed`) |
| 422 | `OUT_OF_SUPPORT` | value outside the model's support range |
| 429 | `RATE_LIMITED` | rate limit exceeded (`Retry-After` header) |
| 503 | `SERVICE_UNAVAILABLE` | model not loaded / not ready |

A database outage is deliberately **not** an error: the advice is returned with `persisted: false` and
both ids `null` (verified with an unreachable DSN in `test_advice_survives_database_outage`).

## 5. Persistence mapping

| Response / engine value | `fare_scenarios` | `fare_recommendations` |
| --- | --- | --- |
| `request_id` | `scenario_id` (+ `origin_kind='api'`) | `request_id`, `scenario_id` (FK) |
| resolved itinerary | `airline`, `source_city`, `destination_city`, `duration_hours`, `stops`, `days_left`, `cabin` | — |
| `model.version` | `model_version` | `model_version` |
| `decision`, `confidence` | — | `decision`, `confidence` |
| quote present? | — | `evidence = 'quoted_fare'` / `'model_estimate'` |
| `prediction` | — | `estimated_fare`, `lower_bound`, `upper_bound` |
| `quote_comparison.quoted_fare` | — | `quoted_fare` |
| `potential_savings.high_inr` | — | `potential_savings` (upper edge of the range) |
| request `risk_preference` | — | `risk_preference` |
| `rationale` | — | `rationale` (max 512 chars) |

`origin_kind` is `api` for this endpoint; `calendar` / `route` / `budget` are reserved for later
phases. `recommendation_id` is the row id returned to the caller.

## 6. Identity: a shared API key is not a user

Advice rows are **not** user-scoped. The `X-API-Key` used by the history endpoints is a single shared
deployment secret; it identifies the deployment, not a person, so it is never stored on — or derived
into — an advice record. No credential column exists on either table (asserted by a test). Clients must
not treat `/advice` history as private travel data; a per-user feature would need real authentication,
which is out of Phase 10 scope.

## 7. Compatibility

`/predict`, `/predict/explain`, `/predictions`, `/airlines`, `/routes`, `/cabins`, `/stops`,
`/model-info`, `/health` and `/ready` are unchanged; a regression test asserts the `/predict` response
keys and a working `/predict/explain` after `/advice` was added. `/advice` adds no new port, service,
secret or environment variable.
