# 07 — Database Design

## 7.1 Tables

Three new tables; nothing existing was altered, renamed, narrowed or dropped.

```
ingestion_jobs (1) ──< ingestion_row_issues      (FK job_id, ON DELETE CASCADE)
        │
        └── (soft reference) fare_observations.ingestion_job_id   (indexed, nullable)
```

`fare_observations.ingestion_job_id` is deliberately **not** a foreign key: observations are the
durable record and must survive a job-retention cleanup, while the issues are diagnostics of one
attempt. Keeping the reference soft preserves the provenance without creating a delete cascade that
could remove evidence.

## 7.2 Indexes

| Table | Index | Purpose |
|---|---|---|
| `fare_observations` | `observation_id` (unique) | public id lookup |
| | `(origin, destination)` | route search / fare history |
| | `airline` | filter |
| | `cabin_class` | filter |
| | `observation_timestamp_utc` | chronological history + window filters |
| | `source_provider` | provider status/quality aggregates |
| | `departure_datetime_utc` | future departure queries |
| | `ingestion_job_id` | "rows from this import" |
| | `created_at` | retention/ordering |
| | `dedup_fingerprint` (unique) | duplicate prevention at the storage layer |
| `ingestion_jobs` | `job_id` (unique), `owner_key`, `(owner_key, created_at)`, `created_at` | owner-scoped history |
| `ingestion_row_issues` | `(job_id, row_number)`, `created_at` | report pagination |

## 7.3 Constraints

- `observed_fare > 0`; `length(currency) = 3`; `data_quality_status IN ('accepted','warning')`.
- `stops IS NULL OR 0 ≤ stops ≤ 3`; `flight_duration_hours IS NULL OR > 0`.
- `ingestion_jobs.status IN ('preview','completed','completed_with_rejections','failed')`;
  `provider_kind IN ('file_upload','authorized_api')`; `attempt_count ≥ 0`.
- `ingestion_row_issues.severity IN ('rejected','warning')`; `row_number ≥ 1`.
- `UNIQUE(dedup_fingerprint)`, `UNIQUE(observation_id)`, `UNIQUE(job_id)`.

Constraints are declared inline in the model and repeated in the migration, because SQLite only
enforces checks at table creation and Alembic's autogenerate does not see them.

## 7.4 Migration

`backend/alembic/versions/0004_phase23_fare_observations.py`
(`down_revision = "0003_phase12_16_integration"`):

- `upgrade()` creates the three tables and every index above.
- `downgrade()` drops the indexes and tables in reverse dependency order (issues → jobs →
  observations) and leaves `prediction_history` and all Phase 9–16 tables intact.

Verified on real SQLite in `test_migration_upgrade_and_downgrade_round_trip`:
`upgrade head` → revision `0004_phase23_fare_observations`; `downgrade 0003_phase12_16_integration` →
the three tables disappear while `prediction_history` remains; `upgrade head` restores them.

The local development database (`artifacts/dev_ui.db`) was at `0003` and was upgraded to `0004`
additively to serve the running API. No data was rewritten.

## 7.5 Dialect coverage

| Aspect | SQLite (tested) | PostgreSQL (code path only) |
|---|---|---|
| DDL + downgrade | yes, in the suite | migration written dialect-neutrally; **not executed** (no server) |
| JSON column | TEXT-backed `JSON` | native `JSON` |
| Partial index | n/a | n/a |
| Unique constraint race | savepoint per row | savepoint per row |
| Advisory migration lock | skipped | `pg_advisory_lock(92026056)` from `alembic/env.py` |

Honest status: **PostgreSQL is NOT VERIFIED.** Four tests in
`backend/tests/test_phase23_postgres.py` cover the unique constraint, JSON provenance, job/issue rows
and the down/up migration round trip against a live server; they skip with an explicit reason when
`TEST_POSTGRES_URL` is unset, which is the case here.

## 7.6 Repository abstraction

`backend/app/database/observation_repository.py`:

- `IngestionRepository`: `create_job`, `save`, `get_job`, `list_jobs`, `add_issues`, `issues`,
  `issue_code_counts`.
- `ObservationRepository`: `existing_fingerprints` (chunked `IN` lookup), `insert_many` (savepoint per
  row, returns `(inserted, duplicates)`), `search` (filters + pagination + count), `fare_history`,
  `quality_summary`.

Only SQLAlchemy expressions are used — no string-built SQL — and every driver error is translated to
`DatabaseUnavailableError`, so no driver message reaches a client.
