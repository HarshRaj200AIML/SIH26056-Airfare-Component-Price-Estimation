# Phase 4 — Database Schema

**Target engine:** PostgreSQL 16 · **Driver:** `psycopg2` · **ORM:** SQLAlchemy 2.1.8 · **Migrations:**
Alembic 1.20.1

**Verification status in this environment:** no PostgreSQL server is installed, so the PostgreSQL path
was **not executed** here. The migration, ORM models and repository were executed for real against
SQLite (see §7). The schema is dialect-neutral by design; the residual PostgreSQL-specific behaviour is
listed in §8.

---

## 1. Table `prediction_history`

One row per served prediction. No personal data: only the model inputs and outputs.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | `INTEGER` (identity) | no | autoincrement | surrogate key, API address |
| `request_id` | `VARCHAR(36)` | no | — | correlation id, **unique**, from `X-Request-ID` |
| `airline` | `VARCHAR(64)` | no | — | indexed |
| `source_city` | `VARCHAR(64)` | no | — | |
| `destination_city` | `VARCHAR(64)` | no | — | |
| `duration_hours` | `NUMERIC(5,2)` | no | — | hours, 2 dp |
| `stops` | `SMALLINT` | no | — | 0 / 1 / 2 (ordinal used by the model) |
| `days_left` | `SMALLINT` | no | — | 1–49 in-realm; CHECK ≥ 1 |
| `cabin` | `VARCHAR(16)` | no | — | `Economy` / `Business` |
| `predicted_fare` | `NUMERIC(12,2)` | no | — | INR, CHECK > 0 |
| `lower_bound` | `NUMERIC(12,2)` | yes | — | conformal lower bound |
| `upper_bound` | `NUMERIC(12,2)` | yes | — | conformal upper bound |
| `model_version` | `VARCHAR(32)` | no | — | e.g. `phase3-v1.0.0` |
| `latency_ms` | `NUMERIC(10,3)` | yes | — | model call time, ms |
| `created_at` | `TIMESTAMPTZ` | no | `now()` | indexed, set by the app in UTC |

### Keys and indexes

| Name | Type | Columns |
|---|---|---|
| `pk_prediction_history` | primary key | `id` |
| `ix_prediction_history_request_id` | unique index | `request_id` |
| `ix_prediction_history_airline` | index | `airline` |
| `ix_prediction_history_created_at` | index | `created_at` |

### Constraints

* `ck_prediction_history_days_left`: `days_left >= 1`
* `ck_prediction_history_fare_positive`: `predicted_fare > 0`

Both are declared **inline** in `create_table`. Reason: Alembic's `op.create_check_constraint` fails on
SQLite (it needs batch mode), and inline checks work on both engines — this was a real failure during
Phase 4, recorded in `TESTING_REPORT.md`.

### Equivalent DDL (PostgreSQL)

```sql
CREATE TABLE prediction_history (
    id               SERIAL PRIMARY KEY,
    request_id       VARCHAR(36) NOT NULL,
    airline          VARCHAR(64) NOT NULL,
    source_city      VARCHAR(64) NOT NULL,
    destination_city VARCHAR(64) NOT NULL,
    duration_hours   NUMERIC(5,2) NOT NULL,
    stops            SMALLINT NOT NULL,
    days_left        SMALLINT NOT NULL,
    cabin            VARCHAR(16) NOT NULL,
    predicted_fare   NUMERIC(12,2) NOT NULL,
    lower_bound      NUMERIC(12,2),
    upper_bound      NUMERIC(12,2),
    model_version    VARCHAR(32) NOT NULL,
    latency_ms       NUMERIC(10,3),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_prediction_history_days_left CHECK (days_left >= 1),
    CONSTRAINT ck_prediction_history_fare_positive CHECK (predicted_fare > 0)
);
CREATE UNIQUE INDEX ix_prediction_history_request_id ON prediction_history (request_id);
CREATE INDEX ix_prediction_history_airline ON prediction_history (airline);
CREATE INDEX ix_prediction_history_created_at ON prediction_history (created_at);
```

## 2. Migration

`backend/alembic/versions/0001_create_prediction_history.py`
`revision = 0001_create_prediction_history`, `down_revision = None`.

```bash
# apply (also run automatically by the container entrypoint)
DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/airfare \
  ./.venv/bin/python -m alembic -c backend/alembic.ini upgrade head

# inspect / roll back
./.venv/bin/python -m alembic -c backend/alembic.ini current
./.venv/bin/python -m alembic -c backend/alembic.ini downgrade base
```

URL resolution order in `alembic/env.py`: `ALEMBIC_DATABASE_URL` → `sqlalchemy.url` (programmatic) →
application `Settings` (`DATABASE_URL`). No credentials live in `alembic.ini`.

Concurrent deploys: `env.py` takes a PostgreSQL advisory lock (`pg_advisory_lock(92026056)`) around the
migration so replicas starting together cannot race.

## 3. Access rules

| Operation | Endpoint | Rule |
|---|---|---|
| INSERT | `POST /api/v1/predict` | server-side only, after a successful prediction |
| SELECT list | `GET /api/v1/predictions` | `X-API-Key` when `API_KEY` is configured; open otherwise (prototype) |
| SELECT one | `GET /api/v1/predictions/{id}` | same |

There is **no** per-user ownership: there are no accounts in Phase 4. The documented mitigation is the
shared key plus network-level restriction. Phase 5 introduces users, and then every query must filter by
`user_id`; the schema would gain a nullable `user_id` column and a composite index.

## 4. Write path

```
PredictionService._persist()
  → Database.session()             # context manager: commit on success, rollback on error, always close
    → PredictionRepository.create()
      → SQLAlchemy INSERT (parameterised)
```

* Decimals are quantised to 2 dp before insertion (`NUMERIC` round-trip safety).
* `created_at` is set by the application in UTC (not left to the DB clock), so SQLite and PostgreSQL
  agree during tests.
* A database failure raises `DatabaseUnavailableError`, which `PredictionService` catches: the response
  is still 200 with `persisted=false` and a `PERSISTENCE_UNAVAILABLE` warning.

## 5. Read path

`PredictionRepository.list(limit, offset)` issues exactly two parameterised statements:

```sql
SELECT count(*) FROM prediction_history;
SELECT * FROM prediction_history
 ORDER BY created_at DESC, id DESC
 LIMIT :limit OFFSET :offset;
```

`limit` is bounded 1–200 and `offset ≥ 0` at the API layer, so a caller cannot request an unbounded scan.
Ordering is `(created_at DESC, id DESC)` to keep pagination stable when several rows share a timestamp.

## 6. Retention and privacy

* No PII: an airline, two cities, a duration, a stop count, a booking window, a cabin and a price. No
  names, emails, IP addresses, tokens or free text.
* Client IPs appear only in access logs, never in the table.
* Retention is unmanaged in Phase 4 (a prototype keeps everything). Before production, add a retention
  policy (e.g. 90 days) and a scheduled delete — noted as a Phase 5 task.
* `request_id` is unique so a retried request cannot silently double-write.

## 7. What was actually executed here

| Check | Result |
|---|---|
| `alembic upgrade head` against SQLite | **executed** — `Running upgrade -> 0001_create_prediction_history` |
| Table + columns present | **verified** via `sqlalchemy.inspect` in `test_migration_created_the_table` |
| `alembic_version` row | **verified** equals `0001_create_prediction_history` |
| Insert via `POST /predict` | **executed** — `persisted: true`, row readable via `GET /predictions` |
| CHECK constraints enforced | verified indirectly (migration creates them); SQLite supports inline checks |
| Pagination ordering and offsets | **verified** over multiple rows |
| Unreachable database behaviour | **verified** (503 on history, 200 on predict, `/ready` 503) |

## 8. PostgreSQL-specific behaviour NOT verified here

1. **Server connection, pooling and `pool_pre_ping`** against a real PostgreSQL 16 instance.
2. **`TIMESTAMPTZ` round-trip** (SQLite stores naive timestamps) — a real PostgreSQL returns tz-aware
   datetimes; the response model accepts both, but this was not observed.
3. **Advisory-lock serialisation** of concurrent migrations.
4. **`NUMERIC` precision** under concurrent writes (SQLite is loosely typed).
5. **Connection exhaustion / failover** behaviour under load.

These are deployment-time verifications for `DEPLOYMENT_GUIDE.md` §7. They are stated as gaps rather
than assumed to work.
