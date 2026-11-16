# 09 — API Specification (Task 9)

**Design only. Nothing here is implemented.** Base path `/api/v1`. Content type
`application/json; charset=utf-8`. Times are UTC ISO-8601; dates are `YYYY-MM-DD`. Amounts are decimal
strings/number with a separate `currency`. The OpenAPI document will be generated from Pydantic models
in Phase 2, and this file is the human-readable contract it must match.

## 9.1 Conventions

| Aspect | Rule |
|---|---|
| Auth | `Authorization: Bearer <jwt>`; endpoints marked **Public** need none, **User** require a valid token |
| Idempotency | `POST /predictions` accepts optional `Idempotency-Key`; same key within 24 h returns the original response |
| Pagination | Cursor-based: `?limit=20&cursor=<opaque>`; response `page: {next_cursor, has_more}` |
| Correlation | Every response carries `X-Request-Id`; clients may supply their own UUID |
| Errors | Envelope in §9.2 |
| Rate limits | Response headers `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`; 429 includes `Retry-After` |
| Versioning | Path version (`/v1`); breaking changes ⇒ `/v2`; additive fields are non-breaking |

## 9.2 Error envelope

```json
{
  "error": {
    "code": "VALIDATION_DATE_IN_PAST",
    "message": "Departure date must be today or later.",
    "request_id": "0f3c…",
    "details": [{"field": "departure_date", "issue": "past_date", "value": "2026-11-01"}]
  }
}
```

| HTTP | Codes used |
|---|---|
| 400 | `REQUEST_MALFORMED` |
| 401 | `AUTH_MISSING`, `AUTH_INVALID`, `AUTH_EXPIRED` |
| 403 | `AUTH_FORBIDDEN`, `AUTH_INSUFFICIENT_SCOPE` |
| 404 | `RESOURCE_AIRPORT_NOT_FOUND`, `RESOURCE_ROUTE_NOT_FOUND`, `RESOURCE_PREDICTION_NOT_FOUND`, `RESOURCE_ALERT_NOT_FOUND` |
| 409 | `CONFLICT_DUPLICATE_RESOURCE` |
| 422 | `VALIDATION_*` (see per-endpoint list) |
| 429 | `RATE_LIMIT_EXCEEDED` |
| 500 | `INTERNAL_ERROR` |
| 503 | `MODEL_UNAVAILABLE`, `SERVICE_DEGRADED` |

---

## 9.3 Endpoints

### 9.3.1 `GET /airports` — Public — resolve/autocomplete

**Query:** `q` (string, 2–40 chars, required), `limit` (1–10, default 10).
**Response 200:**
```json
{ "items": [
  { "iata_code": "DEL", "city": "Delhi", "city_code": "DEL",
    "name": "Indira Gandhi International", "country_code": "IN" } ] }
```
**Validation:** `q` shorter than 2 ⇒ 422 `VALIDATION_QUERY_TOO_SHORT`; no match ⇒ 200 with empty
`items` (not an error).
**Acceptance:** case/whitespace insensitive; prefix matches rank above substring matches.

### 9.3.2 `GET /airlines` — Public — carriers for a route

**Query:** `route` (`DEL-BOM`, required), `active_only` (bool, default true).
**Response 200:** `{ "items": [{ "code": "6E", "name": "IndiGo", "is_low_cost": true }] }`
**Errors:** 404 `RESOURCE_ROUTE_NOT_FOUND`; 422 `VALIDATION_ROUTE_FORMAT` if not `^[A-Z]{3}-[A-Z]{3}$`.

### 9.3.3 `POST /searches` — Public (anonymous allowed) — capture a search

**Request:**
```json
{ "origin": "DEL", "destination": "BOM", "departure_date": "2026-12-20",
  "cabin_class": "economy", "airline": null, "duration_minutes": null,
  "booking_date": null }
```
**Response 201:**
```json
{ "search_id": "uuid", "normalized": { "...": "echo" },
  "booking_reference_date": "2026-11-15", "days_left": 35 }
```
**Validation rules:** codes `^[A-Z]{3}$`; origin ≠ destination (`VALIDATION_ROUTE_SAME_ENDPOINT`);
date ≥ today (`VALIDATION_DATE_IN_PAST`) and ≤ +365 days (`VALIDATION_DATE_OUT_OF_HORIZON`);
`booking_date ≤ departure_date` (`VALIDATION_BOOKING_AFTER_DEPARTURE`); cabin in enum
(`VALIDATION_CABIN_INVALID`); duration 15–1500 min if supplied
(`VALIDATION_DURATION_IMPLAUSIBLE`); airport must exist (`RESOURCE_AIRPORT_NOT_FOUND`).
**Note:** `days_left` in the request body is rejected (`VALIDATION_DAYS_LEFT_NOT_ACCEPTED`) — it is
server-computed (FR-006).

### 9.3.4 `POST /predictions` — Public — fare estimate

**Request:** same body as `/searches`, or `{ "search_id": "uuid" }` to reuse a validated search.
**Response 201:**
```json
{
  "prediction_id": "uuid", "search_id": "uuid",
  "predicted_fare": 6480.50, "currency": "INR",
  "interval_lower": 5820.00, "interval_upper": 7310.25,
  "confidence": "high", "extrapolation_risk": false,
  "model_version": "xgb-2026-11-01-1",
  "interval_coverage_note": "80% nominal interval; empirical coverage reported in /models/active",
  "top_features": [
    { "feature": "days_left", "label": "Booking window (35 days before departure)",
      "contribution": 1240.10, "direction": "increases_fare" },
    { "feature": "cabin_class", "label": "Cabin: Economy",
      "contribution": -980.00, "direction": "decreases_fare" }
  ],
  "warnings": []
}
```
**Validation:** as 9.3.3, plus `search_id` must exist and belong to the caller (or be anonymous) ⇒
404/403; route must be known ⇒ for an unknown-but-parseable pair return 200 with
`confidence="low"`, `extrapolation_risk=true`, and `warnings: ["ROUTE_UNSEEN_IN_TRAINING"]` (FR-007).
**Errors:** 422 validation; 503 `MODEL_UNAVAILABLE`; 429 rate-limited.
**Latency target:** NFR-001.

### 9.3.5 `POST /predictions/compare` — Public — airline comparison

**Request:**
```json
{ "origin": "DEL", "destination": "BOM", "departure_date": "2026-12-20",
  "cabin_class": "economy", "duration_minutes": null,
  "airlines": ["6E", "AI", "UK"] }
```
**Response 200:**
```json
{ "search_id": "uuid", "days_left": 35, "currency": "INR",
  "items": [ { "airline": "6E", "predicted_fare": 5980.00,
               "interval_lower": 5400.00, "interval_upper": 6620.00,
               "delta_vs_cheapest": 0.00, "cheapest": true,
               "confidence": "high", "low_confidence": false } ],
  "model_version": "xgb-2026-11-01-1" }
```
**Validation:** `airlines` 1–8 unique codes, all present on the route
(`VALIDATION_AIRLINE_NOT_ON_ROUTE`); same date/cabin rules as above.
**Errors:** 422; 503.
**Latency target:** NFR-002.

### 9.3.6 `GET /analytics/fare-trend` — Public — trend series

**Query:** `route` (required), `airline` (optional), `cabin_class` (default economy), `metric`
(`median|p25|p75|mean`, default median), `bucket` (`days_left`, default).
**Response 200:**
```json
{ "route": "DEL-BOM", "metric": "median", "currency": "INR",
  "series": [ { "days_left": 60, "value": 5420.00, "n": 128, "suppressed": false },
              { "days_left": 59, "value": null, "n": 2, "suppressed": true } ],
  "coverage": "partial", "source": "observed", "window": { "from": "2022-02-11", "to": "2022-03-31" } }
```
**Validation:** unknown route ⇒ 200 with `coverage:"none"` and empty series (not an error);
`bucket` outside enum ⇒ 422 `VALIDATION_BUCKET_INVALID`.
**Rules:** buckets with `n < 3` are suppressed (`value: null`) — never interpolated (FR-010).

### 9.3.7 `GET /analytics/route-summary` — Public

**Query:** `route` (required), `window_days` (7–365, default 90).
**Response 200:** `{ "route", "currency", "n", "median", "p25", "p75", "min", "max",
"by_airline": [...], "by_departure_slot": [...], "by_month": [...], "coverage": "full|partial|none" }`
**Rules:** every aggregate carries `n`; percentile method documented as linear interpolation.

### 9.3.8 `GET /predictions/history` — User — paginated history

**Query:** `limit` (1–100, default 20), `cursor`, `from`/`to` (ISO dates, optional).
**Response 200:**
```json
{ "items": [ { "history_id": 123, "search": {"...": "..."},
               "prediction": { "predicted_fare": 6480.5, "currency": "INR",
                               "confidence": "high", "model_version": "..." },
               "created_at": "2026-11-15T09:12:00Z" } ],
  "page": { "next_cursor": "opaque", "has_more": true } }
```
**Rules:** strict `created_at DESC`; only the caller's rows; 401 if unauthenticated.

### 9.3.9 `DELETE /predictions/history/{history_id}` — User

**Response 204** on success; 404 if not owned (never 403 with existence disclosure).
**Rule:** removes the history row and its search; the model-side prediction row is anonymised (no
`user_id` linkage remains) for monitoring integrity.

### 9.3.10 `GET /models/active` — Public — transparency

**Response 200:**
```json
{ "model_version": "xgb-2026-11-01-1", "algorithm": "XGBoost (hist)",
  "trained_at": "2026-11-01T12:00:00Z",
  "train_period": ["2022-02-11", "2022-03-15"],
  "test_period": ["2022-03-16", "2022-03-31"],
  "metrics": { "mae": null, "rmse": null, "r2": null, "mape": null,
               "mdape": null, "p90_abs_error": null, "interval_coverage": null, "n_test": 0 },
  "feature_list": ["days_left", "..."],
  "known_limitations": ["Trained on a 2022 Indian domestic snapshot; not live pricing."] }
```
**Note:** `null` metrics are the honest representation before a model is registered. The endpoint must
never show placeholder numbers.
**Cache:** `Cache-Control: public, max-age=60`.

### 9.3.11 `GET /users/me/preferences` · `PUT /users/me/preferences` — User

**PUT request:** `{ "default_currency": "INR", "default_cabin": "economy",
"home_airport": "DEL", "preferred_airlines": ["6E"], "explanation_verbosity": "compact" }`
**Response 200** with the stored object and `updated_at`.
**Validation:** currency `^[A-Z]{3}$` (`VALIDATION_CURRENCY_INVALID`); home airport must exist
(`RESOURCE_AIRPORT_NOT_FOUND`); unknown keys rejected (`VALIDATION_UNKNOWN_FIELD`); array ≤ 5 codes.

### 9.3.12 `POST /alerts` · `GET /alerts` · `PATCH /alerts/{id}` · `DELETE /alerts/{id}` — User

**POST request:**
```json
{ "route": "DEL-BOM", "airline": "6E", "cabin_class": "economy",
  "departure_from": "2026-12-01", "departure_to": "2026-12-31",
  "threshold_amount": 5500.00, "currency": "INR" }
```
**Response 201:** the alert with `id`, `is_active`, `last_triggered_at: null`,
`evaluation_source: "stored_data"`.
**Validation:** `departure_to ≥ departure_from` (`VALIDATION_ALERT_DATE_RANGE`); ≤ 10 active alerts per
user (`VALIDATION_ALERT_LIMIT_REACHED`); threshold > 0.
**Rules:** all access scoped to the owner; foreign IDs return 404. Alerts are evaluated against stored
observations only — the response and UI must state `evaluation_source`.

### 9.3.13 `POST /predictions/{id}/feedback` — User — outcome reporting

**Request:** `{ "observed_fare": 6720.00, "note": "Saw this on the airline site" }`
**Response 201:** `{ "feedback_id": 12, "prediction_id": "...", "observed_fare": 6720.0,
"error_absolute": 239.5, "error_pct": 3.70 }`
**Errors:** 404 unknown prediction; 409 `VALIDATION_FEEDBACK_DUPLICATE`; 403 not the owner.

### 9.3.14 Operational endpoints — Public

| Method | Path | Purpose | Response |
|---|---|---|---|
| `GET` | `/healthz` | Liveness (process alive) | 200 `{"status":"ok"}` |
| `GET` | `/readyz` | Readiness (DB + model loaded) | 200 `{"status":"ready","model":"…"}` / 503 `{"status":"degraded","reason":"…"}` |
| `GET` | `/metrics` | Prometheus metrics | 200 text/plain (internal networks only) |

## 9.4 Contract-wide rules

1. **No endpoint returns `null` for a required field.** Optional-but-unknown values are `null` with an
   explicit `*_available: false` companion flag where ambiguity would mislead.
2. **No endpoint computes fares client-side.** The SPA displays what the API returns.
3. **Predictions are always persisted** with `model_version`; anonymous predictions persist with
   `user_id = NULL`.
4. **Errors never expose internals** (no stack traces, no SQL, no filesystem paths).
5. **Every list endpoint is paginated**, even if the initial implementation could return everything.

## 9.5 OpenAPI deliverables (Phase 2)

`/openapi.json` (generated), plus a checked-in `docs/openapi.yaml` snapshot updated in the same PR as
any contract change (NFR-020), so review can diff the contract without running the service.
