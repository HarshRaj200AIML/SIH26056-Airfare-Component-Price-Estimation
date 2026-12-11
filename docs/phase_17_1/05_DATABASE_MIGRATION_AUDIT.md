# 05 — Database Migration Audit

## Scope

Full review of the Alembic history (`0001`, `0002`, `0003_phase12_16_integration`), the Alembic
environment, and the ORM metadata the migrations must match: revision chain, index definitions,
unique constraints, foreign keys, nullability, numeric precision, timestamp types, server defaults,
SQLite/PostgreSQL portability, idempotency assumptions, transaction behaviour, downgrade support.

## Baseline

- Head: `0003_phase12_16_integration`, chain `0001 → 0002 → 0003` with no branches
  (`down_revision` values match the preceding revision ids).
- `backend/alembic/env.py` uses `Base.metadata` as target metadata, resolves the URL from
  `ALEMBIC_DATABASE_URL` → programmatic `sqlalchemy.url` → `Settings.database_url`, and takes a
  PostgreSQL advisory lock (`pg_advisory_lock(92026056)`) around the migration, committing the lock
  statement so Alembic owns the transaction boundary (the Phase 6 defect where DDL was silently
  rolled back).
- `0003` is additive: new nullable/defaulted columns on `fare_alerts`, a new
  `fare_alert_notifications` table, and indexes. No drop, rename or narrowing of existing data.

## Work performed

1. Read all three revisions, `env.py`, `models.py` and the PostgreSQL integration tests.
2. Checked the revision graph and head (`alembic heads`).
3. Executed the full chain for real on SQLite (the same `command.upgrade(cfg, "head")` code path used
   by deployment) inside both the test fixtures and the backup/restore drill.
4. Reviewed portability: `op.batch_alter_table(..., recreate="auto")` is used for adding columns with
   `NOT NULL` + `server_default`, which SQLite requires and PostgreSQL handles as a normal
   `ALTER TABLE`.
5. Verified that the SQLite database produced by the chain contains `alembic_version =
   0003_phase12_16_integration` and the expected tables after a restore.
6. Re-ran the offline PostgreSQL DDL generation check inherited from Phase 17 (no server needed) and
   confirmed the revision reached is still head.

## Findings

| Check | Result |
|---|---|
| Revision chain linear, single head | Verified |
| Head unchanged by this phase | Verified (`0003_phase12_16_integration`) |
| Additive-only `0003` | Verified by reading upgrade/downgrade |
| `created_at` uses `DateTime(timezone=True)` + `server_default=now()` | Verified in models and migration |
| `predicted_fare` / `lower_bound` / `upper_bound` are `Numeric(12, 2)` | Verified (precision preserved in the SQLite restore drill) |
| `stops`, `days_left` are `SmallInteger` with check constraints on `prediction_history` | Verified in `0001`/models; PostgreSQL enforcement **not tested** |
| Notification FKs (`alert_id` → `fare_alerts.alert_id` CASCADE, `event_id` → `fare_alert_events.id` SET NULL) | Verified by reading; **not tested on PostgreSQL** |
| `dedup_key` unique constraint + unique index on `notification_id` | Verified by reading; **not tested on PostgreSQL** |
| Idempotency | `alembic upgrade head` is idempotent by revision pointer; concurrent runs are serialised by the advisory lock **on PostgreSQL only** (untested). SQLite runs are single-process in tests. |
| Transaction behaviour | SQLite chain commits; PostgreSQL commit/lock interaction is the subject of `test_migration_persists_on_postgresql`, still skipped |
| Downgrade | Implemented for all three revisions but **never executed** — a downgrade drops the notifications table and alert columns, destroying data, so it is not run here |
| ORM/migration drift | Not compared with `alembic check` against PostgreSQL; SQLite tests build from the migration, so drift would surface as a failing test (none observed) |

No genuine migration defect was found. **No migration was added, edited or re-ordered**, because
requirement is to avoid unnecessary migrations and never to rewrite history to hide an issue.

## Files modified

None.

## Tests executed

| Command | Exit | Result |
|---|---|---|
| `./.venv/Scripts/python.exe -m alembic -c backend/alembic.ini heads` | 0 | `0003_phase12_16_integration (head)` |
| `pytest backend/tests` (includes migration execution per fixture) | 1 | 274 passed, 10 skipped, 1 accepted failure |
| `python artifacts/phase_17_1/backup_restore_drill.py` | 0 | chain applied 0001→0002→0003 on a fresh SQLite file; `alembic_version` verified after restore |

## Exact results

The drill log shows the three revisions applying in order and the restored database reporting
`alembic_version = 0003_phase12_16_integration` with three rows and intact `Numeric(12,2)` values
(`3390.58`, `1519.43`, `5261.73`).

## Evidence

- `artifacts/phase_17_1/logs/backup_restore_drill.txt`
- `artifacts/phase_17_1/logs/pytest_backend.txt`
- `artifacts/phase_17/alembic_offline_postgresql.sql` (Phase 17, unchanged)
- `backend/alembic/versions/000{1,2,3}_*.py`, `backend/alembic/env.py`

## Limitations

- PostgreSQL DDL execution, constraint enforcement, FK behaviour, `timestamptz`/`NUMERIC` semantics
  and the advisory lock remain unverified (see `04`).
- Downgrade is implemented but unexecuted; the documented position is that it is destructive and must
  only be run on a disposable database.
- There is no automated drift check (`alembic check`) in the suite.

## Remaining work

On a disposable PostgreSQL 16: run `upgrade head`, `alembic check`, `downgrade 0002` then
`upgrade head`, and the 10 integration tests; record the results here.
