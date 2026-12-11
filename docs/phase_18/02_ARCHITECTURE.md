# Architecture

```
Browser
  │  multipart upload (.csv/.xlsx)
  ▼
POST /api/v1/batch-predictions/upload
  │  BodySizeLimitMiddleware (path-specific limit)
  │  RateLimitMiddleware (batch prefix)
  │  require_api_key → owner_key_for(api_key)
  ▼
BatchPredictionService.upload
  ├── parse_dataset(bytes)             batch_parsing.py
  ├── detect_mapping(headers)          batch_columns.py
  ├── validate_dataset(...)            batch_validation.py → FarePredictor.validate_payload
  └── BatchJobStore.create(BatchJob)   batch_store.py (memory, TTL, cap)
  ▼
UploadResponse (preview, mapping, summary, capped issue rows)

POST /{job_id}/predict
  └── for each stored row: predictor.predict(payload)
      ├── invalid rows skipped, kept with reasons
      ├── wall-clock cap → PROCESSING_TIME_LIMIT for the remainder
      └── optional actual-fare evaluation (never a model input)
  ▼
GET /{job_id}/results   search + allowlisted sort + pagination + stats/histogram
GET /{job_id}/download/{csv|xlsx|errors}
```

## Why there is no worker
The model predicts one row at a time in about 40 ms here. A 500-row file completes in roughly 20 s,
inside the configured 120 s ceiling. A queue would add infrastructure (Redis/Celery), a second
failure surface and a fake “progress” state without improving correctness. Work is offloaded from the
event loop with `run_in_threadpool`, so a prediction does not block other requests in the process.

## State
`BatchJob` holds headers, raw rows, mapping report, validation rows and (after prediction) result
rows. It is keyed by `uuid4().hex`, scoped to an owner hash, expires after
`BATCH_RETENTION_MINUTES`, and the oldest job is evicted at `BATCH_MAX_JOBS`. Nothing is written to
the database or the filesystem.

## Consequence (documented, not hidden)
A restart clears every job. With multiple workers a job is only visible on the worker that received
the upload. The API returns `retention_note` on upload and the UI repeats it.
