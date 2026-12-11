# Updated API documentation — Phase 12 to Phase 16

This document is additive: it records the endpoints added in Phases 12–16. The Phase 4/9/10/11 contracts
remain unchanged (`docs/phase_10/api_contract.md`, `docs/phase_9/data_contracts.md`, and the OpenAPI
schema served at `/openapi.json`).

Base URL: `/api/v1`. All responses carry `X-Request-ID`, and bodies that describe a computation echo the
same id as `request_id`.

## 1. Authentication model

| Endpoint group | Auth | Notes |
| --- | --- | --- |
| `/predict`, `/airlines`, `/routes`, `/cabins`, `/stops`, `/model-info`, `/advice`, `/predictions/*` | unchanged | public reads; history writes public |
| `/routes/optimize`, `/routes/alternatives` | none | read-only computation plus a persisted plan row |
| `/anomalies/detect`, `/anomalies/history`, `/anomalies/summary` | none | public, same policy as `/predict` |
| `/eco/estimate`, `/eco/compare`, `/eco/methodology` | none | public read-only calculation |
| `/alerts*`, `/notifications` | `X-API-Key` required when `API_KEY` is configured | owner-scoped; `require_api_key` |

Owner scope is `sha256(api_key)`, or `local-single-tenant` when no key is configured. **This is tenant
scoping, not user identity** — the project has no accounts.

Rate limiting: the shared middleware applies `RATE_LIMIT_PER_MINUTE` (default 120 / 60 s per client).
The expensive new prefixes are in the limited list: `/routes/optimize`, `/anomalies/detect`,
`/eco/estimate`, `/eco/compare`. Exceeding it returns `429` with `error.code = "RATE_LIMITED"`.

## 2. Phase 12 — routes

### `POST /api/v1/routes/optimize`

Request (`RouteOptimizeInput`, unknown fields rejected):

| Field | Type | Required | Constraint |
| --- | --- | --- | --- |
| `source_city` | string | yes | trained city |
| `destination_city` | string | yes | trained city, must differ |
| `cabin` | string | no | `Economy` \| `Business` (default `Economy`) |
| `days_left` | integer | no | 1–49, default 15 |
| `budget` | number | no | > 0 INR |
| `airlines` | string[] | no | trained carriers only |
| `max_duration_hours` | number | no | > 0 |
| `duration` | number | no | > 0, overrides corpus median |

Real response (trimmed, this machine):

```json
{
  "success": true,
  "request_id": "…",
  "source_city": "Delhi",
  "destination_city": "Mumbai",
  "cabin": "Economy",
  "days_left": 15,
  "supported": true,
  "direct_supported": true,
  "budget": 8000,
  "feasibility": "feasible",
  "candidates": [
    {
      "candidate_id": "direct-IndiGo-Delhi-Mumbai",
      "kind": "direct",
      "airline": "IndiGo",
      "stops": 0,
      "duration_hours": 2.17,
      "duration_source": "corpus_median",
      "duration_excludes_layover": false,
      "estimated_fare": 6584.65,
      "lower_bound": 4102.11,
      "upper_bound": 9067.19,
      "budget_status": "within",
      "headroom_inr": 1415.35,
      "rank": 1,
      "score": 41.2,
      "ranking_components": [{ "name": "fare", "value": 12.4, "note": "…" }],
      "warnings": [],
      "bookable": false
    }
  ],
  "recommended_candidate_id": "direct-IndiGo-Delhi-Mumbai",
  "ranking_method": "fare 0–40 + uncertainty 0–25 + budget 0–50 −8 preference + 100 duration breach",
  "persisted": true
}
```

Errors: `422 UNSUPPORTED_REQUEST` when no candidate can be priced; `422 VALIDATION_ERROR` for bad
fields; `429` under rate limiting.

### `GET /api/v1/routes/alternatives`

Query parameters as above (no `budget`). Returns candidates and the same ranking text; writes nothing.

### `GET /api/v1/routes/catalog` — intentionally not added

`GET /api/v1/routes` already publishes the trained directional catalogue (with airlines per route). A
second endpoint with a different shape would duplicate it; the SPA derives its city list from the
existing endpoint.

## 3. Phase 13 — anomalies

### `POST /api/v1/anomalies/detect`

```json
{
  "airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
  "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy",
  "observed_fare": 9500
}
```

Real response: `status: "scored"`, `classification: "normal"`, `severity: "none"`,
`direction: "high"`, `score: 1.4553`, `expected_fare: 5284`, `model_estimate: 5210.4`,
`baseline.reference_group: "Delhi→Mumbai · IndiGo · Economy"`, `baseline.sample_size: 9982`.

Insufficient evidence: `status: "insufficient_evidence"`, `classification: null`, `score: null`,
`baseline: null`, `persisted: false` with an explanatory `reason`.

### `GET /api/v1/anomalies/history?limit=&offset=&cabin=&classification=`

`{ total, limit, offset, items[] }`, newest first.

### `GET /api/v1/anomalies/summary`

`{ total_events, by_classification, by_cabin, insufficient_evidence_events, note }`.

## 4. Phase 14 — alerts (API key required)

```
POST   /alerts                     201 AlertRecord
GET    /alerts                     { total, limit, offset, items[] }
GET    /alerts/{alert_id}          200 AlertRecord | 404
PATCH  /alerts/{alert_id}          200 AlertRecord
DELETE /alerts/{alert_id}          204
POST   /alerts/{alert_id}/evaluate 200 AlertEvaluation
GET    /alerts/{alert_id}/events   200 { items[] }
POST   /alerts/evaluate            200 { evaluated, triggered, notifications_sent,
                                         notifications_skipped, results[], provider_status }
GET    /notifications              { total, limit, offset, items[], provider_status }
```

Create body: `source_city`, `destination_city`, `cabin`, `alert_type`
(`predicted_fare_below` | `predicted_fare_above` | `estimate_change` | `observed_fare_below`),
plus `threshold_fare` **or** `tolerance_pct`, and optional `name`, `airline`, `stops`, `days_left`,
`duration`, `cooldown_minutes` (default 360), `check_frequency`, `channel` (`in_app` | `email`),
`expires_at`.

Evaluation statuses: `triggered`, `not_triggered`, `paused`, `expired`, `duplicate_suppressed`,
`provider_inactive`, `no_previous_estimate`. `provider_inactive` is returned for
`observed_fare_below`, because no verified observation feed exists.

`provider_status` sample:

```json
{
  "providers": [
    { "provider": "in_app", "available": true, "note": "Stored in the notifications table." },
    { "provider": "email", "available": false, "requires_credentials": true,
      "note": "No SMTP credentials are configured, so email is skipped." }
  ],
  "default_channel": "in_app",
  "live_observation_source": { "available": false,
    "note": "No verified observation feed is configured; observed-fare alerts cannot fire." }
}
```

## 5. Phase 15 — eco

### `POST /api/v1/eco/estimate`

`{ source_city, destination_city, cabin?, passengers? (1–9), stops? (0–2) }` →
`distance_km 1239.9`, `co2_kg_per_passenger 187.24`, `co2e_kg_per_passenger 304.85`,
`co2e_kg_total`, `grams_co2e_per_passenger_km 245.9`, `cabin_multiplier`, `factor_source`,
`factor_version`, `methodology_version: "eco-2024-v1"`, `assumptions[]`, `limitations[]`.

### `POST /api/v1/eco/compare`

`{ routes: [{ source_city, destination_city, stops? }], cabin?, passengers? }` → ranked `rows[]` with
`difference_vs_lowest_kg` / `_pct`, `lowest`, `lowest_note`.

### `GET /api/v1/eco/methodology`

The whole method as data (factors, multipliers, uplift, per-stop uplift, city points, formula,
assumptions, limitations), so the UI cannot drift from the implementation.

## 6. Error envelope

Unchanged from Phase 4:

```json
{ "success": false, "error": { "code": "VALIDATION_ERROR", "message": "…", "details": [] },
  "request_id": "…" }
```

New code: `UNSUPPORTED_REQUEST` (422) — the request is well-formed but this model/corpus cannot answer
it (unsupported route, unknown city).

## 7. Compatibility

No existing endpoint, field, status code or error code was changed or removed in Phases 12–16.
