# Phase 7 — Database Backup & Recovery

**Restore was tested for real** on 2026-11-16 against the staging PostgreSQL 16.2 instance. No
destructive test was run against any production data (none exists).

## 1. Test executed (and its result)

```bash
BEFORE = select count(*) from prediction_history;             -- 5
pg_dump -Fc airfare > /tmp/phase7_backup/airfare_<ts>.dump    -- 5.8 KB, 0.05 s
createdb airfare_restore && pg_restore -d airfare_restore <dump>
AFTER  = select count(*) from prediction_history;             -- 5
       select version_num from alembic_version;               -- 0001_create_prediction_history
dropdb airfare_restore                                        -- scratch removed
```

| Check | Result |
|---|---|
| Logical backup created | ✅ custom format (`-Fc`), 5.8 KB for 5 rows |
| Backup time | ✅ 0.05 s (a few thousand rows is milliseconds) |
| Restore into a **separate** database | ✅ `pg_restore` clean, no errors |
| Row count preserved | ✅ 5 → 5 |
| Schema + Alembic version preserved | ✅ `prediction_history` + `alembic_version` |
| Production data touched | ❌ never — a scratch database was used and dropped |
| Point-in-time recovery | ❌ not tested (needs WAL archiving, not configured) |

## 2. Recommended strategy per environment

| Environment | Strategy |
|---|---|
| **Local/dev** | none needed (regenerable; SQLite or a scratch PG cluster) |
| **Staging** | `pg_dump -Fc` daily, 7-day retention, stored encrypted outside the host |
| **Production** | managed Postgres with **automated daily snapshots + PITR** (7–30 days). If no managed backup exists, run the cron below and copy backups off-host (object storage with SSE + versioning) |

### Manual backup cron (when the provider has no backups)

```bash
#!/usr/bin/env bash
set -euo pipefail
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
pg_dump "$DATABASE_URL" -Fc -f "/var/backups/airfare/${STAMP}.dump"
# encrypt before leaving the host (key held in the secret manager, never on disk)
gpg --batch --yes --encrypt --recipient backup@sih26056 /var/backups/airfare/${STAMP}.dump
aws s3 cp /var/backups/airfare/${STAMP}.dump.gpg s3://sih26056-backups/postgres/${STAMP}.dump.gpg \
  --sse AES256
find /var/backups/airfare -name '*.dump*' -mtime +7 -delete       # 7-day local retention
```

Restore drill (run monthly, always into a scratch database):

```bash
createdb airfare_restore
pg_restore -d airfare_restore --clean --if-exists backup.dump
psql -d airfare_restore -c 'select count(*), max(created_at) from prediction_history;'
psql -d airfare_restore -c 'select version_num from alembic_version;'   # must match the deployed app
dropdb airfare_restore
```

## 3. Objectives

| Item | Target | Basis |
|---|---|---|
| **RPO** (max data loss) | ≤ 24 h with daily snapshots; ≤ 5 min with PITR | every prediction is an audit row; losing a day of history is acceptable for this prototype, losing less is better |
| **RTO** (time to restore) | ≤ 30 min | restore is a single `pg_restore`; measured dump/restore is sub-second at current size, so RTO is dominated by provisioning the database and DNS, not by data volume |
| Retention | 7 days staging, 30 days production | matches provider defaults and the demo needs |
| Encryption | at rest (provider) + backups encrypted with GPG before upload | no plaintext DB dump leaves the host |
| Integrity | monthly restore drill + row-count/checksum comparison | a backup that has never been restored is a guess |

## 4. What is *not* covered by a database backup

| Data | Where it lives | Recovery |
|---|---|---|
| Model artefact (`best_model.joblib` + JSON metadata) | image/release artefact, not in git | re-provision from the artefact store; version pinned by `EXPECTED_MODEL_VERSION` |
| Raw corpus and Phase 2 feature table | `data/` (git-ignored), regenerable from the CC0 source | re-run `src.run_pipeline` (documented hashes) |
| Secrets (`API_KEY`, DB password) | platform secret store | rotate, do not "restore" |
| Frontend bundle | CI artefact / CDN | rebuild from the release tag |

A backup of the database alone is **not** a full system backup; the release tag plus the artefact store
is what makes the system reproducible.

## 5. Risks

1. If the deployment uses an ephemeral free-tier database, snapshots may not exist — the manual cron
   becomes mandatory, and the plan says so.
2. `prediction_history` has no retention policy today; growth is linear with traffic. At the observed
   ~2,100 rows/minute under load, a busy demo could add tens of thousands of rows. Add a retention job
   (e.g. delete rows older than 180 days) before a long-running production deployment.
3. Restore replaces the database wholesale; there is no per-row undo. Application-level soft deletes are
   a Phase 8 concern.
