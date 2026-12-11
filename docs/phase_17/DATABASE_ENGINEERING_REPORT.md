# Phase 17 — Database Engineering & PostgreSQL Compatibility Report

## Scope

SQLAlchemy models, Alembic migrations 0001→0003, foreign keys, indexes, unique constraints,
nullability, timestamp/timezone handling, JSON serialisation, transaction boundaries, connection
lifecycle, query efficiency, migration reversibility — and what can honestly be said about
PostgreSQL 16 on this machine.

## Baseline

| Item | Value |
|---|---|
| Development database | SQLite `artifacts/dev_ui.db` (282,624 bytes) |
| Alembic head | `0003_phase12_16_integration` |
| Revisions | `0001_create_prediction_history`, `0002_create_intelligence_tables`, `0003_phase12_16_integration` |
| Driver present | `psycopg2` 2.9.13 (client library only) |
| Server present | **No** — `psql`, `postgres`, `pg_ctl` all missing; port 5432 free |

## What was verified, and how

### 1. PostgreSQL availability probe

```text
$ command -v psql postgres pg_ctl          → none found
$ netstat -ano | grep :5432                → no listener
```

No PostgreSQL 16 server exists in this environment, no container runtime exists either
(`docker`, `docker compose` missing), so **no disposable database could be created**. The
PostgreSQL integration tests therefore remain skipped, and this report does not claim they passed.

### 2. Offline PostgreSQL dialect verification (real DDL, no server)

Alembic was asked to render the migration chain against a PostgreSQL URL in offline (`--sql`) mode.
This executes the real migration scripts and the real dialect compiler; it produces the exact DDL a
server would receive, without a server.

```bash
DATABASE_URL="postgresql+psycopg2://airfare:airfare@localhost:5432/airfare" \
  ./.venv/Scripts/python.exe -m alembic upgrade head --sql \
  > artifacts/phase_17/alembic_offline_postgresql.sql   # exit 0
```

Result: `artifacts/phase_17/alembic_offline_postgresql.sql`, 331 lines, all three revisions.

Dialect features observed in the generated DDL:

| Feature | Seen | Note |
|---|---|---|
| `SERIAL` primary keys | yes | integer surrogate keys, server-side sequence |
| `VARCHAR(n)` | yes | all string columns bounded — no unbounded `TEXT` on user data |
| `NUMERIC(precision, scale)` | yes | fares and thresholds; no float money columns |
| `SMALLINT` | yes | `stops`, small enum-like counters |
| `TIMESTAMP WITH TIME ZONE` | yes | all `created_at`/`updated_at` columns are timezone-aware |
| `CHECK` constraints | yes | alert lifecycle / threshold sanity |
| Unique indexes | yes | `request_id` on prediction history; natural keys on intelligence tables |
| Plain indexes | yes | `created_at` (history pagination / cursor) |
| `JSON`/`JSONB` columns | **none** | no dialect-specific JSON storage to diverge between SQLite and PostgreSQL |

This is the strongest statement available without a server: *the migration chain renders valid
PostgreSQL DDL for all three revisions*. It is **not** a statement that the database was created,
upgraded, downgraded or queried.

### 3. Model and migration consistency (SQLite, executed for real)

`backend/tests/conftest.py` runs `alembic upgrade head` against a throwaway SQLite file for every test
session, then the ORM writes and reads through that schema. So the ORM and the migration chain are
proven consistent on SQLite, not just claimed.

### 4. Reversibility

Every revision in the chain has a `downgrade()`. Reversibility was **not executed** (there is no
server to run it against and the rule "never touch an existing database" rules out the dev file), so
it is marked unverified. The future procedure is in `BACKUP_RECOVERY_GUIDE.md` and
`FUTURE_DEPLOYMENT_READINESS.md`.

### 5. Connection lifecycle and pooling

| Setting | Value | Assessment |
|---|---|---|
| `pool_size` / `max_overflow` | 5 + 5 | reasonable for one API worker; documented for tuning |
| `pool_pre_ping` | true | survives a database restart without handing out dead connections |
| `pool_recycle` | 1800 s | under a typical managed-PostgreSQL idle cutoff |
| `db_connect_timeout` | 5 s | readiness fails fast instead of hanging a request |
| `db_echo` | false | no SQL in production logs |

### 6. Query efficiency review

- History pagination is a bounded `LIMIT/OFFSET` ordered by `created_at` with an index on that column;
  `/predictions?limit=5` measured at 3–7 ms locally.
- Alert evaluation loads due rows with a bounded cap (`alerts_max_per_cycle`, hard ceiling 200) instead
  of a full table scan.
- No N+1 pattern found: each list endpoint issues one query and maps rows in Python.
- The route optimizer issues 54 **model** calls but only a constant number of queries — the cost is
  inference, not SQL (see `MODEL_SERVING_PERFORMANCE.md`).

### 7. Timezone handling

All timestamps are `TIMESTAMP WITH TIME ZONE` in PostgreSQL and are written from
`datetime.now(timezone.utc)`. SQLite stores them as text and returns them with the offset intact;
the API serialises RFC 3339 (`...Z`). This was not changed, because a naive → aware conversion would
rewrite existing rows.

## PostgreSQL verification steps for a future environment (not executed here)

```bash
# 1. disposable cluster — never an existing database
initdb -D /tmp/pg17data && pg_ctl -D /tmp/pg17data -o "-p 55432" start
createdb -p 55432 phase17_check

# 2. migrations forward
cd backend
DATABASE_URL="postgresql+psycopg2://$USER@localhost:55432/phase17_check" \
  ../.venv/Scripts/python.exe -m alembic upgrade head

# 3. integration tests (10 currently skipped)
cd ..
TEST_POSTGRES_URL="postgresql+psycopg2://$USER@localhost:55432/phase17_check" \
  PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests/test_postgres_integration.py backend/tests/test_phase9_schema.py -q -rs

# 4. reversibility, on the disposable database only
cd backend
DATABASE_URL="...": ../.venv/Scripts/python.exe -m alembic downgrade base
DATABASE_URL="...": ../.venv/Scripts/python.exe -m alembic upgrade head

# 5. teardown — only the cluster created in step 1
pg_ctl -D /tmp/pg17data stop && rm -rf /tmp/pg17data
```

Expected pass criteria: `10 passed` with `TEST_POSTGRES_URL` set; `alembic downgrade base` then
`upgrade head` exit 0; `psql -c "\d+ prediction_history"` shows the same constraints as the offline DDL.

## Tests executed

| Suite | Command | Result |
|---|---|---|
| Full backend | `pytest backend/tests -q -rs` | 248 passed, 10 skipped, 1 failed (exit 1) |
| PostgreSQL integration | `backend/tests/test_postgres_integration.py` | 8 **skipped** — `TEST_POSTGRES_URL is not set` |
| Phase 9 schema | `backend/tests/test_phase9_schema.py` | 2 **skipped** — same reason |
| Offline PostgreSQL DDL | `alembic upgrade head --sql` | exit 0, 331 lines |

Total PostgreSQL-covered tests: **0 passed, 10 skipped.**

## Limitations

- No PostgreSQL server: no create, no upgrade, no downgrade, no concurrent-access test, no foreign-key
  violation test on PostgreSQL.
- `alembic downgrade` was not executed anywhere.
- SQLite remains the only database in which persistence is proven.

## Remaining work

Run the ten skipped tests against a disposable PostgreSQL 16 cluster in a phase that has one, and
record the downgrade/upgrade pair. Until then the deployment documentation must keep saying
"PostgreSQL-compatible by construction, unverified in practice".
