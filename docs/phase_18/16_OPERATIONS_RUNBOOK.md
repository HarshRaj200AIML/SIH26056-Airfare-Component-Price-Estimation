# Operations runbook

## Start locally
```bash
export PYTHONPATH=. PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011
cd frontend && npm run dev -- --host 127.0.0.1 --port 5175
```
The Vite proxy forwards `/api` to `VITE_API_PROXY_TARGET` (default `http://127.0.0.1:8011`).
Batch calls use a 180 s client timeout; the server enforces its own processing cap.

## Settings
| Variable | Default | Meaning |
| --- | --- | --- |
| `BATCH_MAX_UPLOAD_BYTES` | 5,242,880 | File size cap (413 above it) |
| `BATCH_MAX_ROWS` | 500 | Data-row cap |
| `BATCH_MAX_COLUMNS` | 40 | Column cap |
| `BATCH_MAX_CELL_CHARS` | 512 | Per-cell character cap |
| `BATCH_PREVIEW_ROWS` | 10 | Rows returned in the preview |
| `BATCH_MAX_JOBS` | 10 | In-memory jobs; oldest evicted |
| `BATCH_RETENTION_MINUTES` | 30 | TTL of a job |
| `BATCH_MAX_PROCESSING_SECONDS` | 120 | Prediction wall-clock cap |
| `BATCH_MAX_ERRORS_RETURNED` | 200 | Issue rows returned by upload |

The upload body limit is `BATCH_MAX_UPLOAD_BYTES + 64 KiB` (multipart headroom); all other paths keep
`MAX_REQUEST_BYTES` (32 KiB).

## Health and troubleshooting
* `GET /health`, `GET /ready` — model availability.
* `503 MODEL_UNAVAILABLE` — model file missing; batch endpoints refuse to invent results.
* `413 PAYLOAD_TOO_LARGE` — file or declared body above the configured limit.
* `422 UNSUPPORTED_FILE_TYPE` — wrong extension; `.xls` must be saved as `.xlsx`.
* `422 NO_DATA_ROWS` / `MISSING_HEADERS` — file structure, not a model problem.
* `PROCESSING_TIME_LIMIT` in results — raise the cap or split the file; nothing is fabricated for
  those rows.
* Job forgotten after restart — expected (in-memory store); re-upload.

## Cleanup
Jobs expire automatically. `DELETE /api/v1/batch-predictions/{job_id}` removes one immediately. There
are no files to clean: uploads are never written to disk. Restarting the API clears all jobs.
