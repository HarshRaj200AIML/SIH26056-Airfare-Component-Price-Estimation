# 13 — Backup and Recovery Report

## Scope

`deploy/scripts/pg-backup.sh`, `deploy/scripts/pg-restore.sh`, the SQLite development backup path, the
pre-deploy backup step in the production workflow, naming, permissions, retention and restore safety.

## Baseline

- Phase 17 added `pg-backup.sh` / `pg-restore.sh` but could only `bash -n` them: no `psql`/`pg_dump`,
  no PostgreSQL server, no container runtime.
- The SQLite development database was never backed up in a drill; Phase 17 explicitly recorded
  "SQLite backup + restore drill: **not run**".
- The production workflow's pre-deploy backup referenced a `db` Compose service that does not exist
  (Finding A).

## Work performed

1. Re-checked tooling: `psql`, `pg_ctl`, `initdb`, `docker` all MISSING.
2. `bash -n` on both PostgreSQL scripts (syntax only — unchanged behaviour).
3. Fixed the workflow backup step so it can actually run against the external database
   (`02_CRITICAL_FINDINGS_REMEDIATION.md`): container lookup by Compose labels, `DATABASE_URL` read
   from the running api container, SQLAlchemy driver suffix converted for libpq, dump written with
   `postgres:16-alpine`, job fails on an empty dump, first deployment skips explicitly.
4. Wrote and executed `artifacts/phase_17_1/backup_restore_drill.py`: a real SQLite backup/restore
   drill on **disposable** data inside `artifacts/phase_17_1/disposable/`, never the application
   database.

## Exact results — SQLite drill (executed)

```
alembic: 0001 -> 0002 -> 0003 applied to a fresh drill_source.db
backup ok            : drill_backup.20261126T091355Z.db.bak (204800 bytes)
                       sha256=d3aab8459a29494b7acbb9075fa38d1fdb46f37bf9065e64f32840ec378affc3
overwrite refused    : refusing to overwrite existing backup: .../drill_backup.20261126T091355Z.db.bak
simulated loss       : prediction_history dropped from the source database
restore ok           : 3 rows, alembic=0003_phase12_16_integration, numeric precision preserved
drill result: PASS      (exit 0)
```

What the drill proves:

| Property | Result |
|---|---|
| Backup is taken through the SQLite online backup API (consistent, not a file copy under a live writer) | Verified |
| Backup file is non-empty and opens | Verified |
| `PRAGMA integrity_check` on source and backup | `ok`, `ok` |
| Row count preserved (3) | Verified |
| An existing backup is **never** overwritten | Verified (script raises) |
| Restore into a new file, not over the source | Verified (`drill_restored.db`) |
| Schema revision preserved after restore | `0003_phase12_16_integration` |
| `NUMERIC(12,2)` values intact (`3390.58`, `1519.43`, `5261.73`) | Verified |
| Source really lost the table (so the restore is not a no-op) | Verified |

## Exact results — PostgreSQL (not executed)

| Item | Status |
|---|---|
| `pg-backup.sh` syntax | `bash -n` exit 0 |
| `pg-restore.sh` syntax | `bash -n` exit 0 |
| Actual `pg_dump` / `pg_restore` run | **Not tested** — no `pg_dump`, no server |
| Restore into a disposable cluster | **Not tested** |
| Checksum verification of a dump | **Not tested** (the scripts' own behaviour is unverified end to end) |
| Permissions / retention exercised | **Not tested** (see below for what the scripts specify) |

The scripts specify: timestamped dump names (never overwriting), `umask`-restricted output,
`pg_dump --format=custom`, and a restore that refuses to run against the application database without
an explicit confirmation flag. Those are code-level claims, not verified behaviour. This is recorded as
**not a successful recovery drill** for PostgreSQL.

## What the scripts and documentation say (reviewed, not executed)

- Naming: `pre-deploy-<UTC timestamp>.dump` for workflow backups; timestamped names in the scripts.
- Retention: documented in `docs/phase_17/BACKUP_RECOVERY_GUIDE.md` (last 5 SQLite copies; PostgreSQL
  dumps retained by the operator), not enforced by code.
- Safety: the drill and the workflow both refuse to write over an existing file; the restore script
  requires an explicit target.
- Consistency: PostgreSQL backups use the custom format (transactionally consistent snapshot).

## Files modified

- `.github/workflows/deploy-production.yml` — backup step rewritten (see `02`).

## Tests executed

| Command | Exit | Result |
|---|---|---|
| `python artifacts/phase_17_1/backup_restore_drill.py` | 0 | PASS (log above) |
| `bash -n deploy/scripts/pg-backup.sh` | 0 | syntax clean |
| `bash -n deploy/scripts/pg-restore.sh` | 0 | syntax clean |
| `pytest backend/tests` | 1 | 274 passed / 10 skipped / 1 accepted failure |

## Evidence

- `artifacts/phase_17_1/logs/backup_restore_drill.txt`
- `artifacts/phase_17_1/disposable/drill_backup.20261126T091355Z.db.bak` (retained)
- `artifacts/phase_17_1/disposable/drill_restored.db`
- `artifacts/phase_17_1/backup_restore_drill.py`
- `artifacts/phase_17_1/backups/` (source-file backups for this phase)

## Limitations

- **No PostgreSQL recovery drill.** The only PostgreSQL evidence remains static (syntax + workflow
  review). Do not read this report as proof that `pg-backup.sh`/`pg-restore.sh` work.
- The application SQLite database (`artifacts/dev_ui.db`) was deliberately **not** touched; the drill
  used disposable copies.
- No encryption at rest, no off-host copy, no retention enforcement and no restore-time RPO/RTO
  measurement.
- The workflow backup-to-backup path is untested (no host).

## Remaining work

Run both scripts against a disposable PostgreSQL 16, verify dump checksum and a restore into a second
database, then delete the disposable cluster; add retention pruning and an off-host copy step.
