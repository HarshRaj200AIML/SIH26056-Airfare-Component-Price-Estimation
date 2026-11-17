# Phase 9 — Data Contracts

These are the contracts Phase 10–15 must implement. They follow the existing conventions exactly:
Pydantic models with `extra="forbid"`, the shared error envelope, `request_id` on every response, and
commercial values as `Decimal`-backed numerics (never floats in storage).

## 0. Shared envelope and provenance block

Every new response carries the existing envelope semantics plus one provenance object:

```jsonc
{
  "success": true,
  "request_id": "6b1f…",
  "generated_at": "2026-11-17T09:12:44Z",
  "provenance": {
    "source": "model_estimate",        // model_estimate | observation | verified_metadata | derived
    "model_version": "phase3-v1.0.0",
    "observed": false,                 // true only for real quotes/operational data
    "confidence": "medium",            // low | medium | high | unknown
    "generated_at": "2026-11-17T09:12:44Z",
    "limitations": ["No departure date in the training data; calendar values are day-offset scenarios."]
  }
}
```

Errors keep the existing shape (unchanged, so the current frontend error component works):

```jsonc
{"success": false, "error": {"code": "VALIDATION_ERROR", "message": "…", "details": {"fields": […]}},
 "status": "validation_error", "request_id": "6b1f…"}
```

Rules: `extra="forbid"` on every request; 422 for schema violations; 503 for model/database
unavailability; 429 with `Retry-After`; pagination `{"total", "limit", "offset", "items"}`.

## 1. `POST /api/v1/advice` — Buy now vs wait

Request:

```jsonc
{
  "airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
  "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy",
  "quoted_fare": 4100.00,          // optional; must be > 0 when present
  "max_budget": 5000.00,           // optional; must be > 0 when present
  "risk_preference": "medium"      // low | medium | high (default medium)
}
```

Response:

```jsonc
{
  "success": true, "request_id": "…", "generated_at": "…",
  "decision": "wait",              // book | wait | insufficient_evidence
  "estimated_fare": 3390.58,
  "prediction_interval": {"lower_bound": 1519.43, "upper_bound": 5261.73,
                          "nominal_coverage": 0.80, "empirical_coverage_pct": 81.92},
  "comparison": {"quoted_fare": 4100.00, "delta_inr": 709.42,
                 "delta_pct": 17.29, "quoted_within_interval": true},
  "potential_savings": null,       // only when defensible; see decision_engine_design.md
  "confidence": "low",
  "rationale": "The quote sits inside the model's own error band, so no reliable saving can be claimed.",
  "key_factors": ["class", "airline", "days_left"],
  "budget": {"max_budget": 5000.00, "within_budget": true},
  "limitations": ["…"],
  "provenance": { … }
}
```

Contract rule: `potential_savings` is non-null **only** when the quote lies outside the interval and
the difference is expressed as a range, never as a guaranteed amount.

## 2. `POST /api/v1/calendar` — Day-offset calendar

Request:

```jsonc
{
  "source_city": "Delhi", "destination_city": "Mumbai",
  "airlines": ["IndiGo", "Vistara"],     // 1..6, default all supported
  "cabin": "Economy",
  "days_left_start": 7, "days_left_end": 21 // 1..49, end-start+1 <= 31
}
```

Response:

```jsonc
{
  "success": true, "request_id": "…", "generated_at": "…",
  "axis": "days_left",                       // never "date"
  "date_effects_available": false,
  "basis": "scenario",                       // scenario | date
  "cells": [
    {"days_left": 7, "airline": "IndiGo", "estimated_fare": 4102.10,
     "lower_bound": 1900.00, "upper_bound": 6300.00,
     "label": "highest" | "lowest" | "typical"}
  ],
  "cheapest": {"days_left": 16, "airline": "IndiGo", "estimated_fare": 3210.44},
  "airline_summary": [{"airline": "IndiGo", "min": 3210.44, "max": 4102.10}],
  "limitations": ["Values are day-offset scenarios; the corpus has no weekday, month or holiday effect."]
}
```

`axis` and `date_effects_available` are mandatory fields precisely so a UI cannot present this as a
weekday calendar.

## 3. `POST /api/v1/routes/alternatives`

```jsonc
// request
{"source_city": "Delhi", "destination_city": "Bangalore", "cabin": "Economy",
 "max_stops": 1, "include_alternative_airports": true}
// response item
{"rank": 1, "kind": "direct", "stops": 0, "via_city": null,
 "estimated_fare": 5400.00, "lower_bound": 4300.00, "upper_bound": 7100.00,
 "distance_km": 1709.0, "duration_hours": 2.75,
 "data_quality": "verified_metadata",
 "bookable": false,                       // always false: no schedule/availability data exists
 "label": "estimated itinerary — not a bookable ticket"}
```

Contract rule: `bookable` is `false` on every candidate until a schedule/inventory source exists, and
only verified airport/route metadata may appear (no invented connections).

## 4. `POST /api/v1/budget/plan`

```jsonc
// request
{"source_city": "Delhi", "destination_city": "Mumbai", "total_budget": 6000.00,
 "cabin": "Economy", "max_stops": 1, "flexibility_days": 3}
// response
{"success": true, "feasibility": "feasible",   // feasible | infeasible | insufficient_evidence
 "selected": {"rank": 2, "kind": "connecting", "stops": 1, "estimated_fare": 4980.00,
              "within_budget": true, "margin": 1020.00},
 "rejected": [{"rank": 1, "reason": "over_budget"}],
 "alternatives_considered": 6,
 "objective": "min(estimated_fare) subject to budget, stops and route validity",
 "deterministic": true,
 "limitations": ["…"]}
```

Contract rule: an infeasible plan returns `200` with `feasibility:"infeasible"` and an explicit reason
list; it never returns a route as if it satisfied the budget.

## 5. `POST /api/v1/anomaly/score`

```jsonc
// request
{"airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
 "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy",
 "observed_fare": 9800.00}
// response
{"success": true, "classification": "highly_unusual",   // normal | unusual | highly_unusual
 "score": 4.812, "method": "robust_z", "expected_fare": 3390.58,
 "residual_pct": 189.0,
 "reference_group": "Economy|Delhi-Mumbai", "reference_size": 412,
 "data_sufficiency": "sufficient",   // insufficient below the minimum reference size
 "explanation": "The quote is 189 % above the model estimate…",
 "caveat": "An unusual fare is not evidence of fraud or error.",
 "limitations": ["…"]}
```

## 6. `POST /api/v1/eco/estimate`

```jsonc
// request
{"source_city": "Delhi", "destination_city": "Mumbai", "cabin": "Economy",
 "passengers": 1, "stops": 0, "aircraft_type": null}
// response
{"success": true, "distance_km": 1148.0, "emissions_kg_co2e": 155.21,
 "per_passenger_km_g": 135.23,
 "factor": {"source": "DEFRA/BEIS GHG conversion factors", "version": "2026",
            "basis": "per passenger-km, with cabin multiplier and RFI uplift"},
 "data_quality": "approximate",      // operational | estimated | approximate
 "comparison": [{"option": "Economy direct", "emissions_kg_co2e": 155.21},
                {"option": "Business direct", "emissions_kg_co2e": 434.59}],
 "tradeoff": {"price_delta_inr": 0.0, "emissions_delta_kg": 279.38},
 "limitations": ["Aircraft type unknown; no per-flight operational data available."]}
```

## 7. Alert endpoints (authenticated)

```jsonc
// POST /api/v1/alerts
{"source_city": "Delhi", "destination_city": "Mumbai", "airline": null, "cabin": "Economy",
 "max_estimated_fare": 4000.00, "check_frequency": "daily", "expires_at": "2026-12-31T00:00:00Z"}
// → 201 {"alert_id": "…", "status": "active", "created_at": "…", "owner_scope": "api_key"}

// PATCH /api/v1/alerts/{alert_id}   {"status": "paused"} | {"max_estimated_fare": 3800.00}
// DELETE /api/v1/alerts/{alert_id}  → 204
// GET    /api/v1/alerts?limit=20&offset=0&status=active
// GET    /api/v1/alerts/{alert_id}/events?limit=20&offset=0
```

Rules: `alert_id` is a uuid4 string; every query filters by `owner_key`; a foreign or unknown id
returns **404** (not 403) so ids cannot be probed; list responses are paginated; `expires_at` must be
in the future at creation.

Event shape:

```jsonc
{"event_id": 12, "alert_id": "…", "triggered": true, "evidence": "model_estimate",
 "estimated_fare": 3800.00, "threshold_at_event": 4000.00, "dedup_key": "sha256:…",
 "created_at": "…", "detail": "model estimate below threshold; no live fare was observed"}
```

## 8. Explanation contract (extended, backward compatible)

The Phase 4 payload is unchanged and Phase 8's `other_contributions_inr` / `contributions_omitted`
remain optional. Phase 13 adds:

```jsonc
{"reconciliation": {"baseline_fare": 21047.50,
                    "visible_contributions_sum": 12074.51,
                    "omitted_contributions_sum": -978.56,
                    "estimated_fare": 32143.45,
                    "residual": 0.00,
                    "exact": true},
 "feature_importance": [{"feature": "class", "share_pct": 48.48}],
 "model_limitations": ["…"]}
```

## 9. Validation catalogue (shared)

| Field | Rule |
|---|---|
| `days_left` | 1–49 (corpus range), integer |
| `duration` | > 0, ≤ 24 (hours) |
| `stops` | `zero|one|two_or_more` (existing normaliser) |
| `cabin` | `Economy|Business` (existing normaliser) |
| cities/airlines | must exist in the model's feature schema |
| `quoted_fare`, `max_budget`, `total_budget`, `max_estimated_fare` | > 0, ≤ 1,000,000 |
| `risk_preference` | `low|medium|high` |
| `check_frequency` | `hourly|daily|weekly` |
| `expires_at` | tz-aware ISO-8601, future |
| calendar span | 1 ≤ end−start+1 ≤ 31 cells |
| `max_stops` | 0–2 |

## 10. Idempotency

- Every persisted result has a server-generated `request_id` (uuid4) returned to the client and stored
  with the row; replaying a request creates a new row (results are cheap and audit-worthy).
- Alert evaluation is the exception: it is idempotent by `(alert_id, dedup_key)`.
- Alert creation is **not** deduplicated by design (a user may legitimately hold two alerts for the
  same route with different thresholds); the response returns the existing id if an identical active
  alert exists for the same owner, route, cabin and threshold.
