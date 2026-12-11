# API reference — `/api/v1/batch-predictions`

All endpoints require `X-API-Key` when the deployment configures `API_KEY`, are rate-limited under
the batch prefix, and answer errors with the standard envelope
`{"success": false, "error": {"code", "message", "details"}, "request_id"}`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/limits` | Configured upload/prediction limits |
| GET | `/template` | CSV template from the model schema |
| POST | `/upload` | Multipart `file`; parse, map and validate |
| GET | `/{job_id}` | Job metadata |
| GET | `/{job_id}/preview` | Same body as upload: preview, mapping, summary |
| POST | `/{job_id}/validate` | Revalidate, optional `mapping` override |
| POST | `/{job_id}/predict` | Predict valid rows; optional evaluation flag |
| GET | `/{job_id}/results` | `limit`, `offset`, `query`, `sort`, `order` |
| GET | `/{job_id}/errors` | Invalid/failed rows with reasons (`limit`, `offset`) |
| GET | `/{job_id}/download/csv` | Results as UTF-8 CSV |
| GET | `/{job_id}/download/xlsx` | Results workbook (Predictions / Invalid rows / Metadata) |
| GET | `/{job_id}/download/errors` | Invalid/failed rows as CSV |
| DELETE | `/{job_id}` | Remove the in-memory job |

## Notable response fields
* `limits` — every configured bound, so the client can pre-check.
* `mapping` / `mapping_entries` — detected columns, missing required inputs, ignored fare columns,
  conversions and warnings.
* `validation` — total, blank, valid, warning, invalid and per-code counts.
* `issues` — up to `BATCH_MAX_ERRORS_RETURNED` rows with issues/warnings, in file order.
* `summary.distribution` — 8 buckets computed from real predictions.
* `pagination.sort` — allowlist: `row_number`, `source_row`, `predicted_fare`, `status`, `airline`,
  `source_city`, `destination_city`, `cabin`, `days_left`, `duration`; anything else → 422.
* `disclaimer`, `interval_note`, `retention_note` — the honesty text, sent by the server so the UI
  and exports cannot drift from it.

## Error codes added by this feature
`UNSUPPORTED_FILE_TYPE`, `EMPTY_FILE`, `FILE_TOO_LARGE` (413), `UNSUPPORTED_ENCODING`,
`CORRUPT_FILE`, `MISSING_HEADERS`, `DUPLICATE_HEADERS`, `TOO_MANY_COLUMNS`, `TOO_MANY_ROWS`,
`MALFORMED_CSV`, `MALFORMED_ROW`, `CELL_TOO_LONG`, `NO_DATA_ROWS`, `INVALID_WORKSHEET`.
A missing, expired or foreign job returns one identical `NOT_FOUND` message.
