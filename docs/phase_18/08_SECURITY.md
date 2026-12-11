# Security review — batch upload

## Upload surface
* **Extension allowlist**, then a **content check**: CSV must decode as UTF-8/UTF-16/CP1252 and
  contain no NUL bytes; XLSX must start with the ZIP magic and open in read-only mode. The declared
  MIME type is recorded as a warning only — it is client-controlled.
* **Limits are enforced while reading**: bytes, rows, columns, cell length, jobs and processing time.
* **No path from the client is used for storage.** There is no storage: bytes stay in memory.
* **Workbook defence**: `read_only=True`, `data_only=True`, `keep_links=False`, first worksheet only,
  size/row/column caps before and during iteration, `workbook.close()` in `finally`.
* **No zip extraction to disk**, so traversal and decompression-to-disk attacks have no target.
* **Random ids**: `uuid.uuid4().hex`; the id is never derived from the filename or the user.

## Authorisation and ownership
`require_api_key` is applied to the router exactly like history/alerts. Jobs are scoped by
`owner_key_for(settings.api_key)` (a SHA-256 derivative; the key itself is never stored). Missing,
expired and foreign jobs return **one identical 404** so ids cannot be probed. With no API key the
deployment is explicitly single-tenant; this is ownership scoping, not accounts.

## Spreadsheet formula injection
Every text cell written by `batch_export` goes through `guard_text`: a value whose first non-space
character is `=`, `+`, `-`, `@`, tab or CR is prefixed with `'`. Numbers are written as numbers.
This applies to CSV, the Predictions sheet, the Invalid rows sheet and metadata values.

## Logging
Log lines contain counts, format, job-id prefix (8 chars) and durations. They never contain cell
values, filenames with content, or API keys.

## Rate limiting / size middleware
`BodySizeLimitMiddleware` gained per-path limits: only `/batch-predictions/upload` receives
`BATCH_MAX_UPLOAD_BYTES + 64 KiB` (multipart headroom); every other path keeps the 32 KiB global cap.
The batch prefix was added to `RateLimitMiddleware.protected_prefixes`.

## Residual risks (documented)
Like the rest of the application, the body cap reads `Content-Length`; a chunked request without a
declared length is bounded only after it is in memory by the parse-level file-size check. The
request is short-lived and the bytes are released with it, but this is a real residual risk.
In-process rate limiting and job state multiply per worker. There is no malware scanning of uploaded
files beyond format/container validation, and no per-user quota beyond the global limits. Excel
itself may still interpret a guarded cell as text beginning with an apostrophe — that is the intended
trade-off.
