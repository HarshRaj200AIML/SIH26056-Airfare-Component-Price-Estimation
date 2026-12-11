# 05 — Backend API

All endpoints are `GET`, read-only and public like `/model-info`. They are covered by the existing sliding-window rate limiter (`protected_prefixes` includes `/api/v1/model-evaluation`). No endpoint accepts a file path, model name to load, or training payload.

## Endpoint list

| Method | Path | Response model | Notes |
|---|---|---|---|
| GET | `/api/v1/model-evaluation/overview` | `OverviewResponse` | Active model, best aggregate test candidate, statements, counts, selection summary |
| GET | `/api/v1/model-evaluation/models` | `ModelsResponse` | Five models with active/experimental status |
| GET | `/api/v1/model-evaluation/comparison` | `ComparisonResponse` | Five models plus metric definitions |
| GET | `/api/v1/model-evaluation/routes` | `RouteResponse` | Paginated, searchable, sortable route rows |
| GET | `/api/v1/model-evaluation/airlines` | `AirlineResponse` | Paginated, searchable, sortable airline rows |
| GET | `/api/v1/model-evaluation/cabins` | `CabinResponse` | Cabin rows plus Economy delta |
| GET | `/api/v1/model-evaluation/residuals` | `ResidualResponse` | Aggregate percentiles/deciles and unavailable flags |
| GET | `/api/v1/model-evaluation/experiments` | `ExperimentsResponse` | Recorded Phase 20 experiment history |
| GET | `/api/v1/model-evaluation/limitations` | `LimitationsResponse` | Dataset facts and limitations |

Every response includes `success`, `source: "phase_20"` and a note where useful. The UI relies on these fields; it does not combine them into an unofficial score.

## Query parameters

### `routes`

| Parameter | Type | Default | Validation |
|---|---|---|---|
| `candidate` | enum | `hist_gradient_boosting` | one of four candidate keys; active model is not accepted |
| `search` | string | — | max length 100; case-insensitive route substring |
| `sort` | enum | `difference` | `route`, `samples`, `baseline_mae`, `candidate_mae`, `difference`, `better` |
| `order` | enum | `desc` | `asc` / `desc` |
| `limit` | int | 50 | 1–100 |
| `offset` | int | 0 | ≥ 0 |

### `airlines`

Same shape with `sort` values `airline`, `samples`, `baseline_mae`, `candidate_mae`, `difference`, `better`.

### `cabins`

`candidate` enum, `limit` 1–20 (default 20), `offset` ≥ 0.

Invalid values are rejected by FastAPI with HTTP 422 before any artifact read.

## Error behaviour

- Missing/corrupt evidence: `503 EVALUATION_DATA_UNAVAILABLE` with a safe message and an artifact label. It does not expose a filesystem path or stack trace.
- Invalid query: `422 VALIDATION_ERROR` through the existing exception handler.
- Rate limit: `429 RATE_LIMITED` through the existing middleware; `Retry-After` is set.
- No fallback metrics are returned on error.

## Example

```bash
curl 'http://127.0.0.1:8011/api/v1/model-evaluation/overview'
curl 'http://127.0.0.1:8011/api/v1/model-evaluation/routes?candidate=hist_gradient_boosting&search=Hyderabad&sort=difference&order=desc&limit=8&offset=0'
```

Captured response examples are in `artifacts/phase_21/evidence/`. Route smoke output (HTTP status and payload bytes) is in `artifacts/phase_21/logs/route_smoke.txt`:

```text
overview HTTP=200 bytes=3975
models HTTP=200 bytes=2351
comparison HTTP=200 bytes=2714
routes HTTP=200 bytes=6795
airlines HTTP=200 bytes=1303
cabins HTTP=200 bytes=798
residuals HTTP=200 bytes=8781
experiments HTTP=200 bytes=3828
limitations HTTP=200 bytes=2057
invalid_limit HTTP=422
```

## Read-only guarantees

- `ModelEvaluationService` only opens named evidence files under `phase20_artifacts_dir`.
- No user input is concatenated into a path.
- No deserialisation of Python objects; JSON/CSV only.
- No training, fit, predict, model load or artifact write.
- No database write.
- Bounded pagination and bounded chart datasets.
- Existing exception handlers sanitise unexpected errors; no stack traces are returned.

## Route registration

`backend/app/main.py` constructs `ModelEvaluationService(settings.phase20_artifacts_dir)` in the lifespan and registers the router under the API prefix. The API tag is “model-evaluation”.
