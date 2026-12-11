# 02 — Architecture

## Layering

```
HTTP (FastAPI)                  backend/app/api/routes/data_intelligence.py
  ├─ auth / rate limit / body   existing middleware (unchanged)
  ↓
Schemas (Pydantic v2)           backend/app/schemas/data_intelligence.py
  ↓
Service (orchestration)         backend/app/services/ingestion_service.py
  ├─ providers                  services/ingestion/__init__.py   (adapters + registry)
  ├─ normalisation              services/ingestion/normalization.py
  └─ quality engine             services/ingestion/quality.py
  ↓
Repositories (SQLAlchemy)       backend/app/database/observation_repository.py
  ↓
Models / migration              app/database/models.py, alembic/versions/0004_phase23_*.py
```

The Phase 3 predictor is **not** in this path. The only model interaction is
`ModelService.catalog()` (airlines and cities) used to *warn* when an observation falls outside the
model's coverage; if the catalogue cannot be read, those checks are skipped and the response says
`catalogue_checks_available: false`.

## Data flow — one import

```
upload bytes
  → provider adapter            extension chosen by the caller, else from the filename;
                                content is verified (not the MIME type)
  → hardened parser             services/batch_parsing.parse_dataset (shared with Phase 18)
                                in-memory; UTF-8/UTF-16; .xlsx ZIP check; row/column/cell limits
  → column detection            documented alias table → canonical observation fields
                                missing required column ⇒ 422 SCHEMA_MISMATCH (whole file)
  → normalisation (per row)     typed values + conversion issues (never raises)
  → duplicate check             fingerprints already in the database (single query, chunked)
  → quality engine (batch)      per-row rejected / warning / accepted / duplicate,
                                with route+cabin grouping for the outlier rule
  → repository                  accepted + warning rows inserted with a savepoint per row;
                                job row and row-issue rows written in the same transaction
  → response                    counts, row-level findings, provenance, classification
```

A **preview** runs the identical pipeline and stops before the observation insert: it writes the job
(`status = preview`) and its findings, and returns `inserted_rows: 0`.

## Why the batch context is part of the engine

Two rules cannot be decided per row: duplicates (needs the other rows and the database) and outliers
(needs a distribution). The engine therefore assesses a batch and returns one result per row in file
order. With fewer than `INGESTION_OUTLIER_MIN_GROUP` (default 30) rows in a route+cabin group the
outlier rule is skipped — the system does not call something an outlier without evidence.

## Retry and failure model

- One import attempt = one database transaction (job + observations + issues).
- `INGESTION_MAX_ATTEMPTS` (default 3) total attempts, with a short linear backoff
  (`INGESTION_RETRY_BASE_DELAY_SECONDS`, default 0.05 s).
- The unique `dedup_fingerprint` makes a retry idempotent: rows already committed are counted as
  duplicates instead of being inserted twice.
- After the budget is exhausted the caller gets `503 DATABASE_UNAVAILABLE` and a best-effort
  `status = failed` job row records the attempt (`error_message` carries a reason code, never a
  driver message).

## Deliberate non-goals

- No queue, worker or scheduler: like Phase 18, an import is synchronous and bounded by
  `INGESTION_MAX_ROWS` / `INGESTION_MAX_UPLOAD_BYTES`.
- No automatic deletion or "cleaning" of observations. A flag is information, not a delete.
- No model feature changes: the observation table is not readable by the predictor, so no fabricated
  calendar or availability feature can leak into a prediction.
