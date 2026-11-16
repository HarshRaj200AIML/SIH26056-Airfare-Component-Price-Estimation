# Phase 5 — API Integration

Everything here was checked against the running Phase 4 service on 2026-11-15. The OpenAPI document
captured at that moment is stored at [`openapi.json`](./openapi.json) (3.1.0, 12 paths, 23 schemas).

---

## 1. How the browser reaches the API

| Mode | Base URL | Mechanism |
|---|---|---|
| Development (default) | `''` (same origin) | Vite proxy forwards `/api`, `/health`, `/ready`, `/openapi.json` to `http://127.0.0.1:8000` |
| Deployment | `VITE_API_BASE_URL=https://api.example.com` | absolute requests; the API's `CORS_ORIGINS` must include the frontend origin |

The proxy exists for a practical reason: a browser previewed from another machine resolves
`localhost:8000` to *its own* loopback, not the API host. Same-origin requests work in every preview and
in production behind a reverse proxy, and the env var covers the split-origin case.

## 2. Endpoints consumed

| Call | Endpoint | Used by |
|---|---|---|
| `api.health()` | `GET /health` | top-bar pill (60 s), dashboard, status page |
| `api.readiness()` | `GET /ready` | status page (15 s) |
| `api.predict(payload)` | `POST /api/v1/predict` | prediction form |
| `api.explain(payload)` | `POST /api/v1/predict/explain` | explanation page (`top_k: 12`) |
| `api.airlines()` | `GET /api/v1/airlines` | form dropdown, catalog panel |
| `api.routes()` | `GET /api/v1/routes` | derived city list |
| `api.cabins()` | `GET /api/v1/cabins` | cabin dropdown + interval widths |
| `api.stops()` | `GET /api/v1/stops` | stop dropdown |
| `api.modelInfo()` | `GET /api/v1/model-info` | dashboard KPIs, model page |
| `api.history({limit,offset})` | `GET /api/v1/predictions` | history, dashboard "recent" |
| `api.historyItem(id)` | `GET /api/v1/predictions/{id}` | history detail panel |

## 3. Request contract

```ts
interface PredictionRequestInput {
  airline: string          // one of 6 trained carriers
  source_city: string
  destination_city: string // must differ from source
  duration: number         // hours, > 0
  stops: 'zero' | 'one' | 'two_or_more'
  days_left: number        // 1–49 in the trained model
  cabin: 'Economy' | 'Business'
  departure_slot?: string  // omitted → API defaults to Morning and reports it
  arrival_slot?: string    // omitted → API defaults to Afternoon
}
```

Verification that the form sends exactly this shape (captured during the browser run):

```json
{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai",
 "duration":2.17,"stops":"zero","days_left":15,"cabin":"Economy"}
```

`extra="forbid"` on the backend means an accidental extra key is a 422 — which is why the form strips
empty optional slots instead of sending `""`.

## 4. Response contract highlights

* `prediction.estimated_fare` — the headline. `lower_bound`/`upper_bound` are the conformal bounds;
  `interval_empirical_coverage_pct` is the measured coverage (81.92 % global, 83.42 % Economy,
  78.39 % Business).
* `resolved_inputs.stops` is a **number** (`0/1/2`), not the request's string: the UI maps it with
  `stopLabel()` and never echoes the submitted string as the model's value.
* `resolved_inputs` also reveals applied defaults (`departure_slot: "Morning"`), and `warnings[]` names
  them (`DEPARTURE_SLOT_DEFAULTED to Morning`). The results page renders both.
* `disclaimer` is displayed verbatim; the UI never calls the interval a guaranteed range.
* `explanation.contributions[].contribution_inr` is signed; `positive_total_inr + negative_total_inr +
  baseline_fare` equals the estimate (asserted in the UI as `✓ matches the estimate`).
* `history` items carry `id`, `request_id`, `latency_ms`, `model_version` and a naive ISO `created_at`.

## 5. Error mapping

| Backend | UI behaviour |
|---|---|
| 422 `UNKNOWN_CATEGORY` / `OUT_OF_SUPPORT` / `VALIDATION_ERROR` | alert with the API's message; if `details.field` matches a form field, the message is also attached to that input |
| 401 | history shows "requires an API key" and the key panel |
| 404 | detail panel shows the API's `detail` string; retry offered |
| 413 | "request payload is too large" |
| 429 | "too many requests", honours `Retry-After` in the message context |
| 500 | generic service message, request-id prefix shown for support |
| 503 | dependency-specific copy: model unavailable vs history disabled/unreachable |
| network / timeout / abort | `NETWORK_ERROR`, `TIMEOUT`, `CANCELLED` — the last is silently ignored by hooks |

## 6. API key handling

* Read from `localStorage['sih26056.apiKey']` at request time; attached as `X-API-Key` **only** on
  `/api/v1/predictions*`.
* Entered through a masked input on the history page; a "Remove" action clears it.
* Never present in source, build output, logs or the repository; `.env*` files are git-ignored.
* The UI repeats the backend's single-tenant caveat: the key grants the entire history.

## 7. Verification performed

1. `curl` against the live API for every endpoint, with responses saved as test fixtures.
2. CORS preflight from `http://localhost:5173` → HTTP 200.
3. Through the dev proxy: `GET /health` → 200, `POST /api/v1/predict` → real fare `₹3,862.78`
   for `Vistara Delhi→Bangalore`, proving the browser-origin path reaches the real service.
4. In the browser (1440 px): filled the form, submitted, landed on `/results` with `₹3,390.58`, opened
   `/explain` and counted 12 Recharts bars and 12 table rows, opened a history record, read the model
   page metrics and the status page readiness message. Zero console errors.
5. Automated: 36 tests, with MSW serving recorded payloads on the real paths; `onUnhandledFrame: 'error'`
   means any request without a handler fails the suite, so an accidental new endpoint cannot slip by.

## 8. Not implemented (deliberate)

No retry-with-backoff, no request caching layer, no websockets, no GraphQL, no server-side rendering.
The endpoints are cheap (30–40 ms) and user-triggered; adding a cache would risk showing stale fares.
