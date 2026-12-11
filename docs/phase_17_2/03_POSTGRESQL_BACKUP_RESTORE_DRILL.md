# 03 — PostgreSQL Backup and Restore Drill

## Scope

Whether `deploy/scripts/pg-backup.sh` and `deploy/scripts/pg-restore.sh` could be executed against
disposable PostgreSQL data in this phase, and what is actually proven about backup and recovery.

## Result up front

**The PostgreSQL drill was NOT executed.** There is no PostgreSQL server, no `pg_dump`/`pg_restore`
client and no container runtime in this environment, and this phase forbids installing or launching
external infrastructure without authorisation. No claim of a successful PostgreSQL recovery is made.

## Baseline

Phase 17.1 status (`docs/phase_17_1/13_BACKUP_AND_RECOVERY_REPORT.md`):

- `pg-backup.sh` / `pg-restore.sh`: `bash -n` only.
- SQLite backup/restore: **executed and passed** on disposable data (overwrite refused, `integrity_check`
  `ok`, 3 rows restored, revision and `NUMERIC` precision intact).

## Work performed

1. Re-probed tooling (see `artifacts/phase_17_2/logs/postgres_availability.txt`): `psql`, `pg_dump`,
   `pg_restore`, `pg_isready`, `pg_ctl`, `initdb`, `postgres`, `docker` — all MISSING; no service; no
   listening port; `pgserver`/`testing.postgresql` absent.
2. Re-read both scripts to confirm what they claim, so the gap is stated precisely rather than vaguely.
3. Executed the only safe substitute available: the Phase 17.1 SQLite drill was already run and its
   evidence retained; it is **not** a PostgreSQL drill and is not presented as one.

## Exact results

| Check | Status | Evidence |
|---|---|---|
| `pg-backup.sh` syntax | exit 0 (`bash -n`) | Phase 17.1, re-confirmed by inspection |
| `pg-restore.sh` syntax | exit 0 (`bash -n`) | same |
| Dump created, non-empty | **Not tested** | — |
| Dump integrity (`pg_restore --list`, checksum) | **Not tested** | — |
| Restore into a separate disposable database | **Not tested** | — |
| Restored schema matches (`alembic_version` = head) | **Not tested** | — |
| Restored data matches (row counts, `NUMERIC` values) | **Not tested** | — |
| Overwrite protection (never clobber an existing dump) | **Not tested for PostgreSQL**; verified for SQLite in the Phase 17.1 drill | `artifacts/phase_17_1/logs/backup_restore_drill.txt` |
| Restore refuses the application database | **Not tested** | — |

### Why the scripts cannot simply be "mostly trusted"

The scripts interpolate `DATABASE_URL`/`PG*` variables, choose names and permissions, and call
`pg_dump --format=custom`. Whether the connection string form is accepted, whether the restore target
guard behaves as intended, and whether the dump is complete all require execution. Shell syntax
proves none of it.

## Required commands (ready, not run)

```bash
# Disposable source and target databases, local only
docker run --rm -d --name pg17_2 -e POSTGRES_PASSWORD=disposable_only \
  -e POSTGRES_USER=airfare -e POSTGRES_DB=airfare_test \
  -p 127.0.0.1:55432:5432 postgres:16-alpine
docker exec pg17_2 psql -U airfare -d airfare_test -c "SELECT version();"

# Seed minimal disposable data, then drill
DATABASE_URL=postgresql://airfare:disposable_only@127.0.0.1:55432/airfare_test \
  bash deploy/scripts/pg-backup.sh            # record output path + sha256
sha256sum <dump>                               # checksum
docker exec pg17_2 createdb -U airfare airfare_restore
DATABASE_URL=postgresql://airfare:disposable_only@127.0.0.1:55432/airfare_restore \
  bash deploy/scripts/pg-restore.sh <dump>     # separate database, never the source
docker exec pg17_2 psql -U airfare -d airfare_restore -c "\dt"          # schema
docker exec pg17_2 psql -U airfare -d airfare_restore \
  -c "SELECT version_num FROM alembic_version;"                          # head
# Re-run pg-backup.sh with the same output name → must refuse to overwrite
```

## Files modified

None. No script was edited, and no backup file was created or overwritten.

## Evidence

- `artifacts/phase_17_2/logs/postgres_availability.txt`
- `artifacts/phase_17_1/logs/backup_restore_drill.txt` (SQLite drill — the only executed drill)
- `docs/phase_17_1/13_BACKUP_AND_RECOVERY_REPORT.md`

## Limitations

- No PostgreSQL backup, checksum, restore, overwrite-protection or target-guard evidence exists.
- The Phase 17.1 fix to the production workflow's pre-deploy backup step (dump via the api container
  with `postgres:16-alpine`) is likewise unexecuted.
- No retention enforcement, off-host copy, encryption or RPO/RTO measurement exists for either engine.

## Remaining work

Run the sequence above; retain the version string, dump path, checksum, restore output and exit codes in
`artifacts/phase_17_2/logs/`, then update this report. Until then this remains **not verified**.
