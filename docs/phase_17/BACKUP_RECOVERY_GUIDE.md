# Phase 17 — Backup, Restore & Recovery Guide

## Scope

SQLite development backup, PostgreSQL backup/restore, Alembic migration recovery, model artefact
integrity, configuration recovery, file backups, disaster recovery and retention.

**Nothing in this guide was run against a live database.** No PostgreSQL server and no container runtime
exist here, so the PostgreSQL procedures are documented, not tested. The one procedure that was executed
(SQLite copy + integrity check) is reported as executed.

## What exists on this machine

| Asset | Path | Size | Backed up in Phase 17? |
|---|---|---|---|
| Development SQLite DB | `artifacts/dev_ui.db` | 282,624 B | **No** — not modified, so no backup required; a recovery copy is still recommended |
| Model artefact | `models/phase3/best_model.joblib` | 8,153,468 B | No — verified unchanged by SHA-256 |
| Supporting model files | `models/phase3/{conformal.json,feature_schema.json,model_metadata.json,model_metrics.json}` | 1–7 kB | No |
| Modified source files | 3 backend files, 3 config/template files | — | **Yes** — `artifacts/phase_17/backups/*.20261126_122352.bak` |
| Previous backups | `artifacts/backups/` | — | Preserved untouched |

## 1. SQLite development backup (executed pattern)

```bash
# consistent copy: xcopy/cp is safe while the app is idle; no write lock is held by a stopped app
cp artifacts/dev_ui.db "artifacts/backups/dev_ui.db.$(date +%Y%m%d_%H%M%S).bak"
./.venv/Scripts/python.exe - <<'PY'
import sqlite3, sys
con = sqlite3.connect("artifacts/backups/dev_ui.db.<stamp>.bak")
print(con.execute("PRAGMA integrity_check").fetchone()[0])
print(con.execute("select count(*) from prediction_history").fetchone()[0])
PY
```

`PRAGMA integrity_check` returning `ok` and a row count equal to the source is the acceptance test. Do
this **before** any migration or schema work, never after.

## 2. PostgreSQL backup (documented — not executed)

Implemented in `deploy/scripts/pg-backup.sh` (created in Phase 17, `bash -n` clean, **never run** against
a server because none exists):

```bash
#!/usr/bin/env bash
# custom-format dump, integrity-listed, checksummed, mode 600
pg_dump --format=custom --no-owner --no-privileges \
        --file "$OUT/airfare_$(date +%Y%m%d_%H%M%S).dump" "$DATABASE_URL"
pg_restore --list "$DUMP" > /dev/null        # proves the archive is readable
sha256sum "$DUMP" > "$DUMP.sha256"
```

Properties: `umask 077` (the dump contains prediction history), no password on the command line (uses
`PGPASSWORD`/`.pgpass`), retention deletion only when `APPLY_RETENTION=1` is explicitly set.

## 3. PostgreSQL restore (documented — not executed)

`deploy/scripts/pg-restore.sh` refuses to run against a non-empty target, verifies the sidecar checksum
before touching the database, restores with `--exit-on-error --no-owner --no-privileges`, then asserts:

```text
select version_num from alembic_version;         -- must equal the expected head
select count(*) from prediction_history;         -- compared with the source count
```

It **never** drops or truncates an existing database. Restoring into a populated database is refused by
design; the operator must choose a new database name.

## 4. Alembic migration recovery

| Situation | Action |
|---|---|
| Migration fails halfway (PostgreSQL DDL is transactional) | `alembic downgrade <previous>` after confirming the transaction rolled back; restore from dump if it did not |
| `alembic_version` out of sync with the schema | restore the dump, then `alembic stamp <head>` **only** after comparing `\d+` output with the offline DDL in `artifacts/phase_17/alembic_offline_postgresql.sql` |
| Downgrade needed | `alembic downgrade -1` — never executed in this project; verify on a disposable database first |
| Lost migration file | do not hand-edit the DB; restore the dump and restore the file from version control |

Rule: the dump is the recovery artefact, `alembic_version` is metadata. Never "fix" a version table by
guessing.

## 5. Model artefact integrity

```bash
sha256sum models/phase3/best_model.joblib
# da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4
```

- Checked at the start and end of Phase 17: **identical**.
- `/ready` reports `version: phase3-v1.0.0` and `version_match: true`, so a mismatched artefact surfaces
  as a degraded service rather than silently wrong prices.
- Recovery: model artefacts are reproducible only if the Phase 3 training inputs exist. **The original
  CSV artifacts are missing in this workspace**, so the artefact must be treated as unrecoverable-by-
  retraining and backed up as a binary. Copy `models/phase3/` as a unit (model + conformal + schema +
  metrics) — a model without `conformal.json` cannot produce intervals.

## 6. Configuration recovery

- Templates (`backend/.env.example`, `deploy/.env.production.example`) define the contract; the real
  `.env` is local and untracked.
- After losing `.env`: re-create from the template, then run
  `python deploy/scripts/preflight_production_env.py --env-file <file>`; exit 0 is the acceptance test.
- `API_KEY` cannot be recovered — it is a secret. Rotate it and re-own alerts (see
  `ENVIRONMENT_CONFIGURATION_REPORT.md`).

## 7. Disaster-recovery runbook (order matters)

1. Stop the API (containers or process) so nothing writes.
2. Verify the artefact hash and the dump checksum **before** restoring anything.
3. Provision an empty database; restore the newest dump; verify `alembic_version` and row counts.
4. Deploy the matching application version; start; confirm `/health` 200, `/ready` 200 with
   `version_match: true`.
5. Run one prediction and compare it with a known historical record — a changed fare for identical inputs
   means the wrong model artefact was restored.
6. Only then re-enable traffic.

Targets (documented, not measured): RPO = last successful dump (≤ 24 h with a daily job), RTO ≤ 1 h for
this single-service footprint.

## 8. Retention

| Artefact | Suggested retention | Phase 17 action |
|---|---|---|
| PostgreSQL dumps | 7 daily + 4 weekly | none executed |
| SQLite dev copies | last 5 | existing copies in `artifacts/backups/` preserved |
| Source backups made in this phase | keep | kept under `artifacts/phase_17/backups/` |
| Logs | 30 days | none rotated |

Deletion is opt-in (`APPLY_RETENTION=1`) so an accidental run cannot destroy the newest backup.

## What was actually executed in Phase 17

| Action | Result |
|---|---|
| Backup of every file modified this phase | 6 files → `artifacts/phase_17/backups/` |
| `bash -n` syntax check of `pg-backup.sh`, `pg-restore.sh` | both clean |
| Preflight script against pass/fail fixtures | exit 0 / exit 1 as designed |
| Model SHA-256 before/after | identical |
| SQLite backup + restore drill | **not run** — the dev DB was not touched, and copying it is not a restore test |

## Limitations

- PostgreSQL backup and restore are **unexecuted**; there is no server, so correctness of the scripts is
  syntactic and by inspection only.
- No off-site copy, no encryption at rest, no automated schedule, no monitored failure alarm.
- The model artefact is not reproducible from this workspace (missing Phase 3 CSVs), so it must be
  treated as a precious binary.

## Remaining work

Run both scripts against a disposable PostgreSQL 16 cluster, then schedule the dump, add encryption and an
off-site target, and automate the checksum verification.
