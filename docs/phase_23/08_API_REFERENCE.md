# 08 — API Reference

Base: `/api/v1/data-intelligence` · Tag: `data-intelligence` · OpenAPI paths went 55 → **64**.
All endpoints require the optional shared API key (`X-API-Key`) exactly like `/predictions` and
`/batch-predictions`; when no key is configured the prototype is open (documented limitation carried
from Phase 4). Rate limiting applies to the whole prefix (default 120 requests/min per client).

Errors use the project's single envelope:

```json
{ "success": false, "error": { "code": "...", "message": "...", "details": {} },
  "status": "error", "request_id": "..." }
```

## GET `/providers`

Data-source status. **No database required** — it answers even when persistence is disabled.

```json
{ "providers": [ { "provider_id": "csv_upload", "kind": "file_upload", "available": true,
                   "configured": true, "reason": "...", "required_credentials": [],
                   "live_data": false }, … ],
  "live_data_available": false, "file_import_available": true,
  "message": "Live provider data is unavailable: no authorized fare provider is configured. …",
  "disclaimer": "Imported historical fare records with their source provenance. …" }
```

## GET `/quality`

Stored-observation aggregates + recent ingestion rejection/warning code counts + the check catalogue.

```json
{ "observations": { "total_observations": 6, "by_status": {"accepted":5,"warning":1},
                    "by_provider": {"sample_schema_example":6},
                    "by_cabin": {"Economy":5,"Business":1},
                    "route_count": 3, "airline_count": 3,
                    "earliest_observed_at": "…", "latest_observed_at": "…" },
  "ingestion": { "jobs_total": 2, "jobs_considered": 2,
                 "rejected_by_code": {}, "warnings_by_code": {"UNSUPPORTED_AIRLINE": 1} },
  "checks": [ { "code": "DUPLICATE_OBSERVATION", "label": "Duplicate observation",
                "severity": "rejected" }, … ],
  "data_classification": "imported_historical", "disclaimer": "…" }
```

## GET `/ingestions?limit=25&offset=0`

Owner-scoped job history, newest first. `limit` 1–100.

## POST `/ingestions/preview` (multipart)

Fields: `file` (`.csv` / `.xlsx`), optional `provider` (`csv_upload` \| `xlsx_upload`).

Returns `200` with the mapping report, the first `INGESTION_PREVIEW_ROWS` normalised rows, every
finding, the counts and `preview_only: true`, `inserted_rows: 0`. **Nothing is stored except the job
and its findings.**

## POST `/ingestions` (multipart)

Same fields; returns `201` with the job (counts, `attempt_count`, status) and `inserted_rows`.

## POST `/ingestions/provider`

Imports from the authorized provider. `503 PROVIDER_NOT_CONFIGURED` on this deployment (no provider
configured). No parameters; never accepts a URL or credential from the request.

## GET `/ingestions/{job_id}`

One job. Missing, malformed or another owner's id all return the same `404 NOT_FOUND` (`job_id`
8–64 chars), so ids cannot be probed.

## GET `/ingestions/{job_id}/report?limit=200&offset=0`

Row-level findings for one job: `row_number`, `source_row`, `severity`, `code`, `field`, `message`,
paginated (`limit` 1–500) with `total`/`limit`/`offset`.

## GET `/observations`

| Parameter | Type | Notes |
|---|---|---|
| `limit` / `offset` | int | 1–200, ≥ 0 |
| `origin`, `destination` | string(64) | exact match on canonical spelling |
| `airline` | string(64) | |
| `cabin_class` | `Economy` \| `Business` | |
| `provider` | string(32) | |
| `quality_status` | `accepted` \| `warning` | |
| `job_id` | string(64) | rows from one import |
| `observed_from`, `observed_to` | ISO-8601 | observation window |
| `min_fare`, `max_fare` | float ≥ 0 | fare window |

Ordered by observation time (newest first). Every item carries `is_live: false` and
`data_classification: imported_historical`.

## GET `/fare-history?origin=…&destination=…&cabin_class=…&limit=200`

Chronological observations for one directional route, monthly medians, and a summary. When the
route's observations span several currencies, `mixed_currency: true`, `summary: null`, `monthly: []`
and a note explaining why no aggregate was computed (adding USD to INR would be meaningless).

## Error codes introduced

| Code | Status | When |
|---|---|---|
| `SCHEMA_MISMATCH` | 422 | a required column is missing |
| `EMPTY_FILE`, `NO_DATA_ROWS`, `MISSING_HEADERS`, `DUPLICATE_HEADERS`, `TOO_MANY_ROWS`, `TOO_MANY_COLUMNS`, `CELL_TOO_LONG`, `UNSUPPORTED_ENCODING`, `CORRUPT_FILE`, `MALFORMED_CSV`, `MALFORMED_ROW`, `INVALID_WORKSHEET` | 413/422 | reused from the Phase 18 file validator |
| `PROVIDER_FILE_MISMATCH` | 422 | file format ≠ selected provider |
| `PROVIDER_NOT_CONFIGURED` | 503 | authorized provider unavailable/refused |
| `UNSUPPORTED_REQUEST` | 422 | unknown provider or unrecognised extension |
| `DATABASE_UNAVAILABLE` | 503 | persistence disabled or the database failed |
| `NOT_FOUND` | 404 | unknown/foreign job id |
| `RATE_LIMITED` | 429 | rate limit |
| `UNAUTHORIZED` | 401 | API key configured and wrong/missing |

## Verified live (real server, `127.0.0.1:8011`)

| Call | Result |
|---|---|
| `GET /providers` | 200, `live_data_available: false` |
| `POST /ingestions/preview` (6 rows) | 200, 5 accepted / 1 warning / 0 stored |
| `POST /ingestions` (same file) | 201, `inserted_rows: 6`, status `completed` |
| `GET /observations` | 200, `total: 6`, all `is_live: false` |
| `GET /fare-history?Delhi→Mumbai` | 200, 4 points, median ₹4,905.25, 2 monthly buckets |
| `GET /quality` | 200 |
| `GET /ingestions` | 200, `total: 2` (one preview, one import) |

Response bodies: `artifacts/phase_23/evidence/{preview,import,observations,fare_history,quality,ingestions}_response.json`.
