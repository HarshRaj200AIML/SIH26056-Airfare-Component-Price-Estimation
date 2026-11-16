# Phase 6 — PostgreSQL Verification

**Status: VERIFIED on a real PostgreSQL 16.2 server.** Not SQLite, not a mock.

- Server: PostgreSQL 16.2 (binaries from the `pgserver` wheel, no root required)
- Data dir: `/tmp/pgdata_phase6`, listening on `127.0.0.1:5433`
- Roles/DBs: `airfare` (CREATEDB) → `airfare`, `airfare_test`
- SQLAlchemy URL: `postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare`
- Suite: `backend/tests/test_postgres_integration.py` — **8 / 8 passed**
- Full backend suite with this database: **110 passed** (`docs/phase_6/evidence/junit_backend.xml`)

## 1. Critical defect found here (production-blocking) — FIXED

`alembic upgrade head` exited **0** and created **nothing** on PostgreSQL.

Cause: `env.py` acquired a migration lock with `SELECT pg_advisory_lock(...)`. Under SQLAlchemy 2.x
that statement begins an implicit transaction. Alembic's `context.begin_transaction()`/`COMMIT`
therefore never committed — PostgreSQL discarded the DDL at connection close. SQLite hid the bug
because its DDL is effectively auto-committed.

Fix (`backend/alembic/env.py`): explicit `connection.commit()` after acquiring the advisory lock and
after releasing it. Verification: fresh database → `upgrade head` → `prediction_history` exists,
`alembic_version = 0001_create_prediction_history`, and the rows survive a reconnect.

## 2. Verified checklist

| # | Requirement | Evidence |
|---|---|---|
| 1 | Connection from a real server | psycopg2 connect + `select version()` = PostgreSQL 16.2 |
| 2 | SQLAlchemy engine init | engine created with pool pre-ping, connections succeed |
| 3 | Connection pooling | 20-thread pool test: 20 sessions, no leaked/checked-out connections afterwards |
| 4 | Migration from empty DB | `alembic upgrade head` on an empty database creates the table (regression test asserts it *persists*) |
| 5 | Upgrade to latest | version row = `0001_create_prediction_history` |
| 6 | Downgrade → upgrade | `downgrade base` drops the table, `upgrade head` recreates it, no errors |
| 7 | Table creation | `prediction_history` with 15 columns |
| 8 | Indexes | 4 indexes: PK `id`, **unique** `request_id`, `airline`, `created_at` (read from `pg_indexes`) |
| 9 | Constraints | 2 CHECK constraints: `days_left >= 1`, `predicted_fare > 0` |
| 10 | Foreign keys | none by design (single table, no user table yet) — documented, not silently skipped |
| 11 | Unique constraint | duplicate `request_id` insert raises `IntegrityError` (enforced by `ix_prediction_history_request_id`, a unique index rather than a table constraint) |
| 12 | Timestamp / timezone | column is `timestamp with time zone`; stored value is tz-aware and equals `UTC` |
| 13 | JSON/JSONB | not used — the schema stores scalar columns only (checked in migration source + `information_schema`) |
| 14 | Persistence | prediction rows written through the API are readable back with identical values |
| 15 | Retrieval | `GET /api/v1/predictions/{id}` returns the stored row |
| 16 | Pagination | `limit`/`offset` slices correctly; `total` independent of the page |
| 17 | Transaction rollback | failed write rolls back and leaves **no** row |
| 18 | Concurrent access | 20 concurrent writes from a thread pool: all persisted, none lost |
| 19 | Migration concurrency | two concurrent `alembic upgrade` runs serialise on the advisory lock; one applies, the other no-ops |
| 20 | Connection recovery | API restarted with the DB URL pointing at a closed port → `/health` `degraded`, `/ready` 503, `/predict` still 200 with `persisted:false` (see `api_integration_report.md`) |

Column types as served: `id integer`, `duration_hours numeric(5,2)`, `stops smallint`,
`days_left smallint`, `predicted_fare/lower_bound/upper_bound numeric(12,2)`,
`latency_ms numeric(10,3)`, `created_at timestamp with time zone`. Numeric values round-trip exactly
(asserted with `Decimal`, e.g. `3390.58 → 3390.58`, `26.187 → 26.187`).

## 3. Behaviour when PostgreSQL is unavailable

Verified on a real instance (`qa/restart_api.sh nodb`): startup succeeds, `/health` reports
`degraded`/`database unavailable`, `/ready` returns 503 with the check detail, predictions keep
working, history returns 503 `DATABASE_UNAVAILABLE`, and the UI shows an explicit "history disabled"
message. No 500s, no stack traces.

## 4. Reproduce

```bash
# start the bundled server (no root)
PGBIN=./.venv/lib/python3.12/site-packages/pgserver/pginstall/bin
$PGBIN/pg_ctl -D /tmp/pgdata_phase6 -o "-h 127.0.0.1 -p 5433 -k /tmp/pgdata_phase6" -l /tmp/pg_phase6.log start

export TEST_POSTGRES_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare_test"
./.venv/bin/pytest backend/tests/test_postgres_integration.py -q

# migrations against the app database
export ALEMBIC_DATABASE_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare"
./.venv/bin/python -m alembic -c backend/alembic.ini upgrade head
$PGBIN/psql -h /tmp/pgdata_phase6 -p 5433 -U postgres -d airfare -c '\d prediction_history'
```

Without a server the suite **skips explicitly** (it never pretends to pass), so CI adds the
`postgres` service job in `.github/workflows/ci.yml` to run it for real.

## 5. Remaining PostgreSQL gaps

- No migration was exercised beyond `0001` (only one revision exists).
- Backup/restore, replication and failover are out of scope and untested.
- Connection pool sizing was exercised at 20 concurrent sessions only; 50-user load ran through the
  API and is reported in `performance_report.md`.
