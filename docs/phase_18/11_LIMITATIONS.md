# Limitations (read before judging the feature)

1. **Transient jobs.** Results are in-process memory only. A restart clears them; with several
   workers a job is visible only on the worker that received it. No database, no Alembic migration.
2. **No asynchronous queue.** Upload/validation happen in the request; prediction is one synchronous
   call bounded by `BATCH_MAX_PROCESSING_SECONDS`. There is no Celery/Redis and the UI does not
   pretend to stream progress.
3. **Single-tenant ownership.** `X-API-Key` scopes jobs via a hash. This is not a user-account
   system and has no per-user quotas beyond the global limits.
4. **In-process rate limiting.** The effective limit multiplies by the worker count, as documented
   for the rest of the API.
5. **Small files by design.** Defaults cap a file at 5 MB, 500 data rows and 40 columns. Larger data
   must be split. `.xls`, `.xlsm`, `.xlsb`, archives and executables are rejected.
6. **Model scope is unchanged.** Categories, numeric support and accuracy are exactly those of the
   Phase 3 model. An uploaded row outside the training support is rejected, not extrapolated.
7. **No calendar/date modelling.** `days_left` is a booking-window feature; the corpus has no
   departure date. Batch results cannot answer “what will the fare be on 12 December?”.
8. **Observed-fare evaluation is optional and post-hoc.** It compares predictions with a fare column
   after prediction; it is never a model input and the model is not retrained.
9. **Environment not exercised here:** PostgreSQL, Redis, Docker, Caddy/TLS, multiple workers. The E2E
   API used SQLite for the pre-existing history/alerts routes; the batch feature itself does not use
   the database.
10. **Known pre-existing test failure** remains visible and unedited:
    `backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets` fails because
    `reports/phase3/bias_by_cabin.csv` and `error_by_route.csv` are absent from this checkout.
11. **Deployment did not occur.** Nothing was published, no domain/TLS, no cloud service, no paid
    provider, no external AI call on uploaded data.
