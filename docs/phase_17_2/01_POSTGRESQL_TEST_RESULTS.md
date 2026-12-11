# 01 — PostgreSQL Test Results

## Scope

Whether the 10 PostgreSQL-specific tests could be executed against a real PostgreSQL 16 in this
environment, and if not, exactly what blocks them.

## Baseline (from Phase 17.1, re-read not assumed)

- `docs/phase_17_1/04_POSTGRESQL_VERIFICATION.md` recorded: no `psql`/`pg_ctl`/`initdb`, no service,
  nothing on 5432/5433, no container runtime; 10 tests skipped; SQLite is not equivalent; the only
  PostgreSQL artefact is the Phase 17 offline DDL.
- `docs/phase_17_1/13_BACKUP_AND_RECOVERY_REPORT.md` recorded: `pg-backup.sh`/`pg-restore.sh`
  syntax-checked only; the SQLite drill passed.
- `docs/phase_17_1/15_COMPLETE_REGRESSION_MATRIX.md` recorded 274 passed / 10 skipped / 1 failed.
- `docs/phase_17_1/17_FINAL_HANDOVER.md` recommended this exact step as the next action.

## Work performed — availability re-check

Executed fresh in this phase (`artifacts/phase_17_2/logs/postgres_availability.txt`):

```
docker           MISSING      psql        MISSING      pg_dump     MISSING
docker-compose   MISSING      pg_ctl      MISSING      pg_restore  MISSING
postgres         MISSING      initdb      MISSING      pg_isready  MISSING
C:/Program Files/PostgreSQL: does not exist
Windows service matching postgres|pgsql: none
ports 5432/5433/55432: none listening
python: pgserver absent, testing.postgresql absent, psycopg2 present (client only)
```

So there is no server to connect to, no client tooling to drive one, and no container runtime to host
one. Installing PostgreSQL would mean downloading from the internet and installing system-wide (admin
rights, changes outside the workspace) — explicitly excluded by this phase's instruction not to install
or launch external infrastructure without authorisation.

## Exact results

```
./.venv/Scripts/python.exe -m pytest backend/tests/test_postgres_integration.py -q -rs
→ 8 skipped, 2 warnings in 0.06 s, exit 0
   SKIPPED ...:208: TEST_POSTGRES_URL is not set (no PostgreSQL server available)
   SKIPPED ...:231: TEST_POSTGRES_URL is not set (no PostgreSQL server available)
   SKIPPED ...:265: TEST_POSTGRES_URL is not set (no PostgreSQL server available)
   (+5 more, same reason)

./.venv/Scripts/python.exe -m pytest backend/tests -q
→ 1 failed, 274 passed, 10 skipped in 125.70 s, exit 1
```

The 10 skips decompose exactly:

- **8** in `backend/tests/test_postgres_integration.py` (migration persistence, schema types and
  constraints, unique/check constraints, timestamptz autoset, NUMERIC round-trip, rollback leaves no
  partial row, 20 concurrent pooled writes, concurrent migrations serialised by the advisory lock).
- **2** in `backend/tests/test_phase9_schema.py` (lines 297 and 360 — the PostgreSQL-only schema
  assertions).

Every one is marked **unverified**, not passed. No PostgreSQL test result exists for this project.

## What each skipped test would prove (still unproven)

| Test | Property |
|---|---|
| `test_migration_persists_on_postgresql` | Alembic commits on PostgreSQL (the Phase 6 rollback defect stays fixed) |
| `test_schema_types_and_constraints` | `timestamptz`, `NUMERIC`, `smallint`, named checks and indexes exist on PostgreSQL |
| `test_unique_request_id_and_check_constraints` | unique `request_id`, `days_left >= 1`, `predicted_fare > 0` enforced by the server |
| `test_timestamp_is_timezone_aware_and_autoset` | server-side `now()`, tz-aware in and out |
| `test_numeric_roundtrip_preserves_two_decimals` | `3390.58` / `1519.43` / `5261.73` / `30.708` exact |
| `test_rollback_leaves_no_partial_row` | transactional rollback |
| `test_concurrent_writes_over_pool` | 20 concurrent inserts, no leaked pooled connections |
| `test_concurrent_migrations_are_serialised_by_advisory_lock` | `pg_advisory_lock(92026056)` serialises DDL |
| `test_phase9_schema.py:297`, `:360` | PostgreSQL schema/DDL parity |

## Ready-to-run commands (not executed)

```bash
# Disposable instance only — never the application database
docker run --rm -d --name pg17_2 \
  -e POSTGRES_PASSWORD=disposable_only \
  -e POSTGRES_USER=airfare -e POSTGRES_DB=airfare_test \
  -p 127.0.0.1:55432:5432 postgres:16-alpine
docker exec pg17_2 psql -U airfare -d airfare_test -c "SELECT version();"

TEST_POSTGRES_URL=postgresql+psycopg2://airfare:disposable_only@127.0.0.1:55432/airfare_test \
  PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests/test_postgres_integration.py \
  backend/tests/test_phase9_schema.py -v
```

`test_postgres_integration.py` drops and recreates `public` in its own database, so pointing it at
anything other than a disposable instance is unsafe.

## Files modified

None. No test, migration or source file was changed.

## Evidence

- `artifacts/phase_17_2/logs/postgres_availability.txt`
- `artifacts/phase_17_2/logs/pytest_postgres.txt` (8 skipped, `-rs` reasons)
- `artifacts/phase_17_2/logs/pytest_phase9_skips.txt` (the other 2 skips)
- `artifacts/phase_17_2/logs/pytest_backend_full.txt`

## Limitations

- No PostgreSQL result of any kind was produced; this document must not be read as a PostgreSQL pass.
- SQLite execution (which does pass) does not exercise `timestamptz`, `NUMERIC` scale enforcement,
  advisory locks or concurrent DDL.
- The offline DDL from Phase 17 is a rendering, not execution.

## Remaining work

Execute the commands above under authorisation; paste the `SELECT version();` output, the pytest
summary and the exit code into this report, then remove the "unverified" classification.
