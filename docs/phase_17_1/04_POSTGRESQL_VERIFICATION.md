# 04 — PostgreSQL Verification

## Scope

Whether PostgreSQL 16 behaviour could be executed and verified in this phase: migrations against a
real server, constraints, indexes, numeric precision, timestamps, transactions, repository
behaviour, connection failures, rollback, idempotency, backup/restore, downgrade, final revision.

## Baseline

Phase 17 left 10 PostgreSQL integration tests skipped (`TEST_POSTGRES_URL is not set`) and produced
only two PostgreSQL evidences: an offline DDL script (`artifacts/phase_17/alembic_offline_postgresql.sql`)
and the fact that SQLite executes the same migration.

## Work performed

Re-probed availability rather than assuming it:

| Probe | Result |
|---|---|
| `command -v psql` | MISSING |
| `command -v pg_ctl` / `postgres` / `initdb` | MISSING |
| `Get-Service -Name '*postgres*'` | no service registered |
| `netstat` on 5432 / 5433 | nothing listening |
| `docker`, `docker-compose` | MISSING (no container runtime to host `postgres:16-alpine`) |
| `choco`, `scoop` | MISSING |
| `winget` | present, but an install would download externally, install system-wide and require administrator rights |

Installing PostgreSQL was therefore not permitted: the phase authorises "existing permitted local
tooling without external services, paid resources or **changes outside the workspace**". A
system-wide server install fails that test, and no existing local server exists.

`pip-audit`/`bandit` were available from the Phase 17 throwaway venv, but there is no equivalent for
a database server: `psycopg2-binary` is a client only.

## Exact results

Nothing PostgreSQL-specific was executed. Precisely:

| Item | Status |
|---|---|
| `alembic upgrade head` against PostgreSQL | **Not tested** (no server) |
| 10 tests in `backend/tests/test_postgres_integration.py` | **Skipped** — 10 skipped in the full run |
| Constraints (`ck_prediction_history_days_left`, `ck_prediction_history_fare_positive`, unique `request_id`) | **Not tested on PostgreSQL**; enforced and exercised on SQLite by the same DDL |
| `timestamptz` round-trip + `now()` server default | **Not tested on PostgreSQL** |
| `NUMERIC` precision round-trip (`3390.58`, `1519.43`, `5261.73`, `30.708`) | **Not tested on PostgreSQL**; verified in the SQLite restore drill (`13`) |
| Transaction rollback leaves no partial row | **Not tested on PostgreSQL**; SQLite rollback exercised by the suite |
| 20 concurrent pooled writes, no leaked connections | **Not tested on PostgreSQL** |
| Two concurrent `alembic upgrade head` serialised by the advisory lock | **Not tested on PostgreSQL** |
| Repository/persistence behaviour through the app | Exercised on SQLite only |
| Connection-failure behaviour | Verified on SQLite/refused-port path (`no_db_client` fixture) — **not** a PostgreSQL failure |
| Downgrade | Not attempted anywhere (destructive against a real database); see `05` |
| Backup/restore on PostgreSQL | **Not tested**; `pg-*.sh` syntax-checked only (`13`) |
| Final revision | `0003_phase12_16_integration` (from `alembic heads`, offline) |

The full suite statement is therefore: **274 passed, 10 skipped, 1 failed**, and the 10 skips are
exactly the PostgreSQL tests. This document must be read as *unverified infrastructure*, not as a
pass.

## Evidence

- `artifacts/phase_17_1/logs/infra_availability.txt` — probes.
- `artifacts/phase_17_1/logs/pytest_backend.txt` — the 10 skips with their reason string.
- `artifacts/phase_17/alembic_offline_postgresql.sql` — Phase 17 offline DDL (unchanged, still the
  only PostgreSQL-flavoured artefact).
- `backend/tests/test_postgres_integration.py` — the tests that must be run.

## How to close this gap (exact steps, not executed here)

```bash
# 1. Disposable cluster — never the application database, never a shared server
docker run --rm -d --name pg17_1 \
  -e POSTGRES_PASSWORD=disposable_only \
  -e POSTGRES_USER=airfare -e POSTGRES_DB=airfare_test \
  -p 127.0.0.1:55432:5432 postgres:16-alpine
docker exec pg17_1 psql -U airfare -d airfare_test -c "SELECT version();"

# 2. Migrations + the 10 skipped tests
TEST_POSTGRES_URL=postgresql+psycopg2://airfare:disposable_only@127.0.0.1:55432/airfare_test \
  PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests/test_postgres_integration.py -v

# 3. Backup/restore drill on disposable data (scripts already exist)
DATABASE_URL=postgresql://airfare:disposable_only@127.0.0.1:55432/airfare_test \
  bash deploy/scripts/pg-backup.sh
```

`test_postgres_integration.py` drops and recreates `public` in its own test database, so it must only
ever point at a disposable instance.

## Limitations

- No PostgreSQL evidence was produced in this phase; the Phase 17 offline DDL remains the only
  PostgreSQL-specific artefact.
- SQLite is **not** treated as equivalent: it does not exercise `timestamptz`, `NUMERIC` scale
  enforcement, advisory locks, or real concurrent DDL.
- The 10 tests must stay visibly classified as skipped/unverified until a real server is used.

## Remaining work

Execute the three steps above on a machine with a container runtime or a local PostgreSQL 16, record
exit codes, then remove `skipped` from the handover summary for those items.
