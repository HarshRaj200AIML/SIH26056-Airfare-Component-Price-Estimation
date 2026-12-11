# 02 — Migration Verification

## Scope

What can be stated about the Alembic migration chain (`0001` → `0002` → `0003_phase12_16_integration`)
after this phase: head, graph, upgrade execution on SQLite, offline PostgreSQL DDL, and the parts that
remain unexecuted.

## Baseline

- Head before this phase: `0003_phase12_16_integration`; no migration was added or edited in Phase 17,
  17.1 or 17.2.
- Phase 17.1 executed the chain on SQLite (fixtures + backup/restore drill) and audited the revisions
  in `docs/phase_17_1/05_DATABASE_MIGRATION_AUDIT.md`.

## Work performed

1. Re-read `alembic heads` (offline, no server required).
2. Confirmed the revision graph and file inventory (`0001`, `0002`, `0003`) are unchanged since Phase 17.
3. Re-executed the chain on SQLite as part of this phase's backend suite — every fixture and the
   Phase 17.1 drill call `alembic upgrade head` through the same `command.upgrade(cfg, "head")` path the
   container entrypoint uses.
4. Re-confirmed that the only PostgreSQL-flavoured artefact is the offline DDL from Phase 17 and that it
   is **not** execution evidence.

## Exact results

| Check | Command | Exit | Result |
|---|---|---|---|
| Head | `python -m alembic -c backend/alembic.ini heads` | 0 | `0003_phase12_16_integration (head)` |
| Chain on SQLite | `pytest backend/tests` (fixtures migrate per test) | 1 | 274 passed / 10 skipped / 1 accepted failure — all migration-driven fixtures succeeded |
| PostgreSQL upgrade to head | — | — | **Not executed** (no server) |
| PostgreSQL `alembic check` (drift) | — | — | **Not executed** |
| PostgreSQL downgrade/upgrade cycle | — | — | **Not executed** (destructive; disposable DB only) |
| Phase 17 offline DDL | read only | — | present, unchanged; rendering, not proof |

## Properties — verified vs unverified

| Property | SQLite | PostgreSQL |
|---|---|---|
| Linear single head, no branches | Verified | Verified from the same script files (dialect-independent) |
| `0003` additive only (no drop/rename/narrow) | Verified by reading | Verified by reading |
| Columns added with `NOT NULL` + `server_default` via `batch_alter_table(recreate="auto")` | Verified | **Unverified** (batch mode differs per dialect) |
| `timestamp with time zone` + `server_default=now()` | Approximated | **Unverified** |
| `NUMERIC(12,2)` precision preserved | Verified (`3390.58`, `1519.43`, `5261.73`) | **Unverified** |
| Check constraints enforced (`days_left >= 1`, `predicted_fare > 0`) | Verified | **Unverified** |
| Unique `request_id`, unique `dedup_key`, unique `notification_id` index | Verified | **Unverified** |
| FKs (`alert_id` CASCADE, `event_id` SET NULL) | Declared | **Unverified** (SQLite does not enforce FKs by default) |
| Advisory lock serialises concurrent migrations | Not applicable (single process) | **Unverified** |
| Transaction commit after migration (Phase 6 defect) | Verified | **Unverified** |

## Conclusion

The chain is structurally sound and executes cleanly on SQLite, and the head is unchanged. **No claim
is made that it executes correctly on PostgreSQL**, because that has never been run in this project's
history on this machine. No migration was created or modified in this phase, and none is needed on the
evidence available.

## Files modified

None.

## Evidence

- `artifacts/phase_17_2/logs/pytest_backend_full.txt`
- `artifacts/phase_17_1/logs/backup_restore_drill.txt` (Phase 17.1 SQLite chain execution, retained)
- `artifacts/phase_17/alembic_offline_postgresql.sql` (Phase 17, retained)
- `backend/alembic/versions/000{1,2,3}_*.py`, `backend/alembic/env.py` (unchanged)

## Limitations

- PostgreSQL DDL, constraint enforcement, `timestamptz`/`NUMERIC` semantics and advisory locking are
  unverified.
- Downgrade remains implemented but never executed; it is destructive and belongs on a disposable
  database only.

## Remaining work

On a disposable PostgreSQL 16: `upgrade head`, `alembic check`, then `downgrade 0002` + `upgrade head`;
record exit codes here and in `01_POSTGRESQL_TEST_RESULTS.md`.
