# Stage 4 — Managed PostgreSQL

**Result: NOT RUN for a managed provider (no account, no credentials). PASS for the database layer
itself, re-verified from scratch on PostgreSQL 16.2 after the workspace was restored.**

## 1. What was provisioned

Nothing managed. A real PostgreSQL **16.2** server was initialised locally (`initdb`, trust auth on
`127.0.0.1:5433`) and the application schema was created from the repository's migrations — the same
migration path production will use.

```bash
PGBIN=.venv/lib/python3.12/site-packages/pgserver/pginstall/bin
$PGBIN/initdb -D /tmp/pgdata_p8 -U airfare --auth=trust -E UTF8
$PGBIN/pg_ctl -D /tmp/pgdata_p8 -o "-h 127.0.0.1 -p 5433 -k /tmp/pgdata_p8" -l /tmp/pg_p8.log start
$PGBIN/createdb -h 127.0.0.1 -p 5433 -U airfare airfare
$PGBIN/createdb -h 127.0.0.1 -p 5433 -U airfare airfare_test
ALEMBIC_DATABASE_URL=postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare \
  .venv/bin/python -m alembic -c backend/alembic.ini upgrade head
```

## 2. The twelve required checks

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Connection from the application | ✅ | `database_engine_created dialect=postgresql` at startup; requests served |
| 2 | Migration status | ✅ | `alembic_version = 0001_create_prediction_history` |
| 3 | Required tables | ✅ | `alembic_version, prediction_history` |
| 4 | Required indexes | ✅ | **4** indexes on `prediction_history` |
| 5 | Constraints | ✅ | **2** CHECK constraints (fare > 0, days_left range) + PK + unique `request_id` |
| 6 | Timezone-aware timestamps | ✅ | `created_at` is `timestamp with time zone` |
| 7 | Prediction insertion | ✅ | 2 predictions written with `persisted: true` |
| 8 | Prediction retrieval | ✅ | `GET /api/v1/predictions` → 200, 2 items, newest first |
| 9 | Pagination | ✅ | `?limit=100` honoured; `limit`/`offset` validated by schema |
| 10 | Concurrent requests | ⚠️ recorded, not re-run | Phase 6: 20 threads, no errors; not repeated after the restore |
| 11 | Transaction rollback | ⚠️ recorded, not re-run | Phase 6 test + Alembic transactional DDL; not re-run |
| 12 | Persistence across restart | ⛔ NOT RUN | no container/DB restart performed in this workspace |

Schema shape (freshly queried): 15 columns, 4 indexes, 2 CHECK constraints, `request_id` unique across
rows (`count(distinct request_id) = count(*)`).

## 3. What production requires (and how the app already supports it)

| Requirement | How | State |
|---|---|---|
| PostgreSQL 16 | image/`psycopg2` binary wheel is compatible | ✅ |
| TLS connections | `DATABASE_URL` must carry `sslmode=require`; psycopg2 verifies the chain | ⚠️ config ready, not exercised (local server has no TLS) |
| Private networking | provider-side; the API is the only client | ⛔ not provisioned |
| Strong generated password | `openssl rand -base64 24` on the host | ⛔ user action |
| Restricted inbound access | allow only the app host's IP (or provider private network) | ⛔ user action |
| Backups | provider automated backups (Neon: 6-hour restore window on Free, PITR on paid) | ⛔ user action |
| Connection limits | 2 workers × pool ≤ 10 = ≤ 20 connections; Neon Free allows 10,000 pooled | ✅ fits |
| Monitoring/usage visibility | provider dashboard + the `/ready` probe | ⛔ user action |

**Connection-pool note:** `DB_POOL_PRE_PING=true` is on by default, so a provider-side failover or an
idle-connection kill (Neon scales to zero after 5 minutes) is handled transparently on the next request
instead of surfacing a stale-connection error.

## 4. Provisioning steps (Neon, the recommended free option)

1. Create a project in the region closest to the app host, PostgreSQL 16.
2. Copy the **pooled** connection string.
3. Convert for SQLAlchemy and require TLS:
   `postgresql+psycopg2://USER:PASSWORD@HOST/DBNAME?sslmode=require`
4. Put it in `/srv/sih26056/.env.production` (mode 600) and in the GitHub `staging`/`production`
   secrets. Never in git, never in chat.
5. Run migrations from the deployed image (the workflows already do this before restarting):
   `docker compose run --rm api alembic -c backend/alembic.ini upgrade head`
6. Verify: `GET /ready` → 200 and `GET /api/v1/predictions` → 200 with the key.

## 5. Limitations to state plainly

- Local PostgreSQL has **no TLS**, so `sslmode=require` behaviour (and certificate verification) is
  untested until a managed database exists.
- No provider-side backup exists; the only tested recovery path is the manual `pg_dump` drill in
  `backup_restore_report.md`.
- Neon Free suspends compute when the monthly CU-hour allowance is exhausted; the app would then fail
  `/ready` rather than serve stale data (correct, but the demo must not depend on the free quota).
