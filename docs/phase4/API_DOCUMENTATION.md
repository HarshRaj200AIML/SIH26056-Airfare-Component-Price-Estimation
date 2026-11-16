# Phase 4 — API Documentation

**Base URL (local):** `http://127.0.0.1:8000`
**Versioned prefix:** `/api/v1`
**Interactive docs:** `/docs` (Swagger UI) · `/redoc` (ReDoc) · `/openapi.json`

Every response below was captured from a running instance on 2026-11-15. Values are real model output,
not illustrations.

---

## 0. Conventions

* **Content type:** `application/json` for requests and responses.
* **Correlation:** every response carries `X-Request-ID`; supply your own to trace it.
* **Errors** share one envelope:

```json
{"success": false,
 "error": {"code": "OUT_OF_SUPPORT", "message": "days_left=60 is outside the trained booking window (1–49 days)",
           "details": {"field": "days_left", "min": 1, "max": 49}},
 "status": "validation_error",
 "request_id": "4b877e7ac8774c52b3d26078156ceaed"}
```

* **Status codes used:** 200, 401, 404, 413, 422, 429, 500, 503.

## 1. Endpoint summary

| Method | Path | Purpose | Auth |
|---|---|---|---|
| GET | `/` | Service banner + docs links | — |
| GET | `/health` | Process health, model + DB status (always 200) | — |
| GET | `/ready` | Readiness (503 unless model + DB are usable) | — |
| POST | `/api/v1/predict` | Fare estimate + conformal interval | — |
| POST | `/api/v1/predict/explain` | SHAP attribution for one input | — |
| GET | `/api/v1/airlines` | 6 supported airlines | — |
| GET | `/api/v1/routes` | 30 directional routes, filterable | — |
| GET | `/api/v1/cabins` | Cabins with their interval widths | — |
| GET | `/api/v1/stops` | Stop categories | — |
| GET | `/api/v1/predictions` | Paginated history | `X-API-Key` if `API_KEY` set |
| GET | `/api/v1/predictions/{id}` | One history record | `X-API-Key` if `API_KEY` set |
| GET | `/api/v1/model-info` | Model card data | — |

---

## 2. `POST /api/v1/predict`

### Request

All fields except the two slots are required. `extra="forbid"`: unknown fields are rejected.

| Field | Type | Rules |
|---|---|---|
| `airline` | string | one of the 6 trained carriers (case-insensitive) |
| `source_city` | string | one of the 6 trained cities |
| `destination_city` | string | must be a trained city and differ from `source_city` |
| `duration` | float (hours) | > 0 and ≤ 60 at the schema; the model accepts 0.83–47.75 h |
| `stops` | string | `zero` \| `one` \| `two_or_more` (also accepts `0`/`1`/`2`, `non-stop`) |
| `days_left` | integer | 1–365 at the schema; the model supports **1–49** |
| `cabin` | string | `Economy` \| `Business` (case-insensitive) |
| `departure_slot` | string, optional | `Early_Morning`, `Morning`, `Afternoon`, `Evening`, `Night`, `Late_Night`; defaults to `Morning` (reported in `warnings`) |
| `arrival_slot` | string, optional | same levels; defaults to `Afternoon` |

```json
{"airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
 "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy"}
```

### Response `200`

```json
{
  "success": true,
  "request_id": "b0166a3f0a6347819c794681f9cf674c",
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
  "model": {"name": "Random Forest", "version": "phase3-v1.0.0", "family": "bagging",
            "algorithm": "random_forest"},
  "resolved_inputs": {"airline": "IndiGo", "cabin": "Economy", "source_city": "Delhi",
                      "destination_city": "Mumbai", "duration": 2.17, "stops": 0, "days_left": 15,
                      "departure_slot": "Morning", "arrival_slot": "Afternoon"},
  "warnings": ["DEPARTURE_SLOT_DEFAULTED to Morning", "ARRIVAL_SLOT_DEFAULTED to Afternoon"],
  "disclaimer": "Model estimate from historical dataset patterns — not a live airline quotation. No departure date or booking timestamp exists in the training data, so no calendar, seasonal or future-date effect is modelled.",
  "persisted": true,
  "created_at": "2026-11-15T11:54:37.950260Z",
  "message": "Estimated airfare generated successfully."
}
```

**Reading the interval:** lower/upper come from the cabin's Mondrian conformal width (Economy ±₹1,871.15,
Business ±₹9,971.65 at 80% nominal). They describe model error on the training corpus. They are **not**
a price range an airline will honour.

**Frontend guidance:** show `estimated_fare` prominently, the interval as a secondary band, and the
`disclaimer` verbatim; never label the interval "guaranteed".

### Errors

| Status | Code | Trigger (real example) |
|---|---|---|
| 422 | `UNKNOWN_CATEGORY` | `airline="Emirates"` → `{"field":"airline","allowed":[...6 carriers...]}` |
| 422 | `OUT_OF_SUPPORT` | `days_left=60` → `{"field":"days_left","min":1,"max":49}` |
| 422 | `VALIDATION_ERROR` | `duration=-3`, `stops="five"`, missing field, unknown field |
| 413 | `PAYLOAD_TOO_LARGE` | body > `MAX_REQUEST_BYTES` (32 KiB default) |
| 429 | `RATE_LIMITED` | > `RATE_LIMIT_PER_MINUTE` (120 default) on `/predict*` |
| 503 | `MODEL_UNAVAILABLE` | model artefacts missing/failed to load |

Captured 422 for an unknown carrier:

```json
{"success": false,
 "error": {"code": "UNKNOWN_CATEGORY",
           "message": "airline='Emirates' is not a category the model was trained on",
           "details": {"field": "airline",
                       "allowed": ["Air India","AirAsia","Go First","IndiGo","SpiceJet","Vistara"],
                       "count_allowed": 6}},
 "status": "validation_error",
 "request_id": "3f350b52550c48a3b9911c9c1e05a13a"}
```

---

## 3. `POST /api/v1/predict/explain`

Same body as `/predict`, plus optional `top_k` (1–20, default 8).

### Response `200` (real, `top_k=5`)

```json
{
  "success": true,
  "request_id": "…",
  "prediction": {"estimated_fare": 3390.58, "currency": "INR",
                 "lower_bound": 1519.43, "upper_bound": 5261.73,
                 "interval_nominal_coverage": 0.8, "interval_empirical_coverage_pct": 81.92,
                 "interval_method": "split conformal (Mondrian by cabin)",
                 "interval_note": "…"},
  "model": {"name": "Random Forest", "version": "phase3-v1.0.0", "family": "bagging",
            "algorithm": "random_forest"},
  "baseline_fare": 21047.5,
  "contributions": [
    {"feature": "class", "label": "Class", "contribution_inr": -9122.73,
     "direction": "decreases_fare", "impact_share_pct": 46.67, "input_value": "Economy"},
    {"feature": "duration_minutes", "label": "Duration minutes", "contribution_inr": -2900.15,
     "direction": "decreases_fare", "impact_share_pct": 14.84, "input_value": "2.17 h (130 min)"},
    {"feature": "total_stops", "label": "Total stops", "contribution_inr": -1301.18,
     "direction": "decreases_fare", "impact_share_pct": 6.66, "input_value": "0"},
    {"feature": "is_nonstop", "label": "Is nonstop", "contribution_inr": -1264.05,
     "direction": "decreases_fare", "impact_share_pct": 6.47, "input_value": null},
    {"feature": "is_low_cost", "label": "Is low cost", "contribution_inr": -1200.11,
     "direction": "decreases_fare", "impact_share_pct": 6.14, "input_value": null}
  ],
  "positive_total_inr": 944.2,
  "negative_total_inr": -18601.12,
  "methodology": "SHAP TreeExplainer on the selected tree model, evaluated on this exact encoded row. …",
  "caveat": "Feature contributions explain how this model reached its estimate. They are not causal effects: …",
  "explanation_cached": false,
  "created_at": "2026-11-15T11:54:38.100000Z"
}
```

**Additivity holds:** `21,047.50 + 944.20 − 18,601.12 = 3,390.58` (the point estimate). The frontend can
render a waterfall from `baseline_fare` through the contributions.

`input_value` is `null` for derived features (`is_nonstop`, `is_low_cost`, `duration_per_stop`,
departure/arrival hour proxies) because they are computed from the submitted inputs, not entered by the
user.

**Caching:** identical inputs are served from an in-process LRU cache; the second call returns
`"explanation_cached": true` and is ~6× faster (34 ms vs 275 ms cold).

---

## 4. Catalog endpoints

```
GET /api/v1/airlines
{"count":6,"airlines":["Air India","AirAsia","Go First","IndiGo","SpiceJet","Vistara"]}

GET /api/v1/routes?source_city=Delhi
{"count":5,"routes":[{"route_id":"Delhi-Bangalore","source_city":"Delhi","destination_city":"Bangalore"},
                     {"route_id":"Delhi-Chennai",...},{"route_id":"Delhi-Hyderabad",...},
                     {"route_id":"Delhi-Kolkata",...},{"route_id":"Delhi-Mumbai",...}]}

GET /api/v1/cabins
{"count":2,"cabins":[
  {"cabin":"Business","interval_half_width_inr":9971.65,"measured_coverage_pct":78.39},
  {"cabin":"Economy","interval_half_width_inr":1871.15,"measured_coverage_pct":83.42}]}

GET /api/v1/stops
{"count":3,"stops":["zero","one","two_or_more"],
 "note":"Stop categories are the labels accepted by the Phase 3 inference contract."}
```

All catalog values are read from the model's `feature_schema.json` at runtime — never hard-coded — so a
retrained model changes them automatically. Filters on `/routes` are `source_city` and
`destination_city` (case-insensitive); an empty result returns `{"count":0,"routes":[]}`, not 404.

## 5. `GET /api/v1/model-info`

Returns the model card: name, version, family, target, selection rule, dataset summary (300,153 rows,
20 features, 6 airlines, 30 routes), the 13 numeric + 7 categorical feature lists, validation and test
metrics, interval methodology with per-cabin widths and coverage, the five documented limitations, and
`known_weaknesses` read from the Phase 3 diagnostics:

```json
"known_weaknesses": [
  "Business cabin bias +956.84 INR (n=13,426) — systematic over-prediction",
  "Hyderabad-Bangalore: test MAE 10,503.19 INR, bias +10,170.18 INR (n=1,450)",
  "Chennai-Bangalore: test MAE 5,084.27 INR, bias +870.99 INR (n=1,135)"
]
```

No filesystem paths, connection strings or secrets appear in the payload (asserted by a test).

## 6. History endpoints

```
GET /api/v1/predictions?limit=50&offset=0        # limit 1–200
GET /api/v1/predictions/{id}                     # integer id
```

```json
{"total": 902, "limit": 2, "offset": 0,
 "items": [{"id": 902, "request_id": "57f3d070b48a4c9694435de3de896b1d",
            "airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
            "duration_hours": 2.17, "stops": 0, "days_left": 15, "cabin": "Economy",
            "predicted_fare": 3390.58, "lower_bound": 1519.43, "upper_bound": 5261.73,
            "model_version": "phase3-v1.0.0", "latency_ms": 30.601,
            "created_at": "2026-11-15T11:53:52.080588"}]}
```

Newest first. `404 NOT_FOUND` for an unknown id; `503 DATABASE_UNAVAILABLE` when the database is down;
`401 UNAUTHORIZED` when `API_KEY` is configured and the header is missing or wrong.

**Access limitation (documented, not hidden):** this is a single-tenant prototype. There are no user
accounts and no per-user scoping, so every caller that passes the optional shared key sees the whole
history. Adding `X-API-Key` in a deployed environment is strongly recommended.

## 7. Health endpoints

```
GET /health   → 200 always while the process lives
{"status":"ok","service":"SIH26056 Airfare Price Estimation API","version":"1.0.0",
 "environment":"development","uptime_seconds":65.9,
 "model":{"status":"ready","loaded":true,"load_seconds":1.131,"version_match":true,
          "version":"phase3-v1.0.0","name":"Random Forest","conformal_intervals":true},
 "database":{"status":"ok","dialect":"sqlite","latency_ms":0.98,"required":true}}

GET /ready    → 200 only when model loaded AND (database ok OR persistence disabled)
{"ready":true,"checks":{...},"message":"Service is ready to serve predictions."}
```

Degraded states: model missing → `status:"degraded"`, `model.loaded:false`, `model.error` names the
failure; database unreachable → `database.status:"unavailable"` and `/ready` returns 503.

## 8. Versioning

Path-versioned (`/api/v1`). Additive changes (new optional fields, new endpoints) stay within v1;
removing or renaming a field or tightening validation is a v2 change. The response models are declared
in OpenAPI, so clients can generate typed SDKs.
