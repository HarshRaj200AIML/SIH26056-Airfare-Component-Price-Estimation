# 10 — Security Review

## 10.1 Authentication and authorisation

| Control | Implementation |
|---|---|
| Shared API key | `Depends(require_api_key)` on the whole router, same as `/predictions` and `/batch-predictions`. Compared with `secrets.compare_digest` (no prefix timing leak). Absent key while one is configured ⇒ `401 UNAUTHORIZED`. |
| Owner scoping | Every job read/write filters `owner_key = sha256("alerts:" + api_key)`, the Phase 14/18 mechanism. A job id from another key returns the same `404` as a non-existent one — no existence oracle. |
| Production guard | `API_KEY` remains mandatory when `ENVIRONMENT=production` (Phase 17 rule, unchanged). |

Evidence: `test_api_key_is_required_when_configured` (401 without header, 201 with) and
`test_owner_scoped_jobs_are_invisible_to_another_key` (foreign job → 404, foreign list → 0).

## 10.2 Secrets

- `FARE_PROVIDER_API_KEY` is read from settings only. It is never logged, never returned, and never
  accepted from a request. `/providers` returns the *names* of missing variables
  (`FARE_PROVIDER_NAME`, …), never values.
- `test_responses_do_not_leak_secrets_or_paths` asserts that no response contains `bearer `, a
  Windows path, `traceback`, `sqlalchemy` or a `postgresql+` URL, and that the configured key (if any)
  never appears.
- Error bodies are produced by the Phase 4 handlers: a stable code, a safe message, a request id. No
  driver text, stack trace or internal path.

## 10.3 Upload handling

| Risk | Mitigation |
|---|---|
| Oversized body | Global `MAX_REQUEST_BYTES` plus a per-path raised cap for the two ingestion uploads (`INGESTION_MAX_UPLOAD_BYTES + 64 KiB`); the file is measured again after parsing. |
| Type confusion | The extension is checked, then the **content** (UTF-8/UTF-16 decodability for CSV, `PK\x03\x04` + a real workbook open for XLSX). A declared MIME type is never trusted; a mismatch is a warning. |
| Zip bomb / truncated archive | `openpyxl` open failures are caught and reported as `CORRUPT_FILE`; `keep_links=False`, `read_only=True`, `data_only=True`. |
| Resource exhaustion | Row, column, cell-length and total-size limits; parsing is in-memory (no temp files to leak or leave behind). |
| Malicious workbook macros | `.xlsm`/`.xlsb`/`.xls` refused with an explanatory message. |
| Formula / CSV injection | A cell beginning `=`, `+`, `-`, `@` can never become a numeric field: `observed_fare = "=1+1"` is rejected as `INVALID_NUMBER`. Text fields are stored verbatim and only ever returned as JSON strings — this API has no CSV/XLSX export, so no spreadsheet re-interpretation path exists. Verified by `test_formula_injection_payloads_are_stored_as_inert_text`. |
| Path traversal | Only `Path(filename).name` is used, and only for the extension and a display label. Nothing is written to disk. |

## 10.4 Injection

- All SQL goes through SQLAlchemy expressions from bound parameters; no string-built SQL and no
  user-supplied column/table names. Sort/filter options are not exposed as free-form SQL here (the
  observation search is a fixed set of typed query parameters).
- Values are never `eval`ed; timestamps are parsed with `datetime.fromisoformat` / explicit formats.

## 10.5 Denial-of-service and rate limiting

The whole `/data-intelligence` prefix is in the rate limiter's protected prefixes. Parsing is bounded
by the limits above; the retry policy is capped at 3 attempts with short delays, so a failing database
cannot amplify load.

## 10.6 Data protection

- No personal data is collected: the schema has no passenger, contact or payment fields, and no
  request body of this feature contains one.
- `source_reference` is a provider record id; it is stored as text, length-bounded, and control
  characters are rejected.
- Owner isolation applies to jobs and reports. Observations are a shared research corpus, consistent
  with the single-tenant prototype (the same model as `prediction_history`, documented since Phase 4).

## 10.7 Tested security behaviours

`MISSING_REQUIRED_FIELD`, `INVALID_TEXT`, `INVALID_NUMBER`, `PROVIDER_NOT_CONFIGURED`,
`UNSUPPORTED_REQUEST`, `DATABASE_UNAVAILABLE`, `NOT_FOUND`, 401/404 owner isolation, and the
secret/path leak check — all in `backend/tests/test_phase23_ingestion.py`.

## 10.8 Residual risks (not fixed, documented)

1. **Prototype auth**: with no `API_KEY` configured the data-intelligence endpoints are open on the
   local host. Production refuses to start without a key (Phase 17 guard), so this is a development
   posture, not a deployment one.
2. **Synchronous import**: a maximal 2000-row file occupies a worker thread for the duration; the
   request is bounded but not queued.
3. **No antivirus scanning**: a well-formed `.xlsx` that is malicious at a higher layer (e.g. a
   formula bomb) is only bounded by size/row limits; `data_only=True` avoids evaluating formulas.
4. **PostgreSQL row-level behaviour unverified** (no server) — the ownership filter is in SQL, but the
   database-side enforcement was not exercised.
