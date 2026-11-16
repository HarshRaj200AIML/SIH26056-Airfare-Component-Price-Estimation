# Stage 11 — Backup and Restore

**Result: PASS for the restore drill (executed on a scratch database). BLOCKED for managed/provider
backups — no provider exists, so no schedule is live.**

## 1. Drill executed (2026-11-16)

```bash
PGBIN=.venv/lib/python3.12/site-packages/pgserver/pginstall/bin
$PGBIN/pg_dump -h 127.0.0.1 -p 5433 -U airfare -Fc airfare -f /tmp/p8_prod.dump     # custom format
$PGBIN/createdb  -h 127.0.0.1 -p 5433 -U airfare p8_restore_drill                   # NEVER production
$PGBIN/pg_restore -h 127.0.0.1 -p 5433 -U airfare -d p8_restore_drill /tmp/p8_prod.dump
# compare, then
$PGBIN/dropdb -h 127.0.0.1 -p 5433 -U airfare p8_restore_drill
```

| Check | Source | Restored | Verdict |
|---|---|---|---|
| Dump size | — | **5,771 bytes** (custom format, compressed) | ✅ |
| Rows in `prediction_history` | 2 | 2 | ✅ identical |
| `alembic_version` | `0001_create_prediction_history` | `0001_create_prediction_history` | ✅ identical |
| Tables present | `alembic_version, prediction_history` | same | ✅ |
| Indexes / constraints | 4 / 2 CHECK | same (restored with the table) | ✅ |
| Retrieval after restore | — | rows readable via SQL | ✅ |
| Cleanup | — | scratch database dropped | ✅ |

The restore was performed on a **separate database**; production data was never overwritten or dropped.

## 2. RPO / RTO

| Objective | Target | Basis |
|---|---|---|
| **RPO** (max data loss) | ≤ 24 h with the cron below; ≤ 5 min with a managed provider's PITR | one nightly dump vs provider continuous archiving |
| **RTO** (time to restore) | ≈ 15 min for this dataset (seconds of SQL, minutes of container/host work) | measured dump/restore wall time < 10 s locally; host rebuild dominates |
| Retention | 7 daily + 4 weekly | disk cost is trivial (5.8 KB per dump today) |
| Encryption | at rest by the storage provider; dumps contain fare history only (no personal data) | |

## 3. What must be installed on the real host

```bash
# /srv/sih26056/backup.sh — nightly, 02:30 UTC
#!/usr/bin/env bash
set -euo pipefail
cd /srv/sih26056
set -a; . ./.env.production; set +a
ts=$(date -u +%Y%m%dT%H%M%SZ)
docker compose -f deploy/docker-compose.prod.yml run --rm -T \
  -e PGPASSWORD="$(python3 -c "import os,urllib.parse as u;print(u.urlparse(os.environ['DATABASE_URL']).password or '')")" \
  api pg_dump --format=custom --no-owner --dbname "$DATABASE_URL" > "backups/airfare-$ts.dump"
find backups -name 'airfare-*.dump' -mtime +7 -delete
```

```
# crontab -e  (root, on the host)
30 2 * * * /srv/sih26056/backup.sh >> /var/log/sih26056-backup.log 2>&1
```

Then verify weekly, non-destructively:

```bash
pg_restore --list backups/airfare-<ts>.dump | head            # dump is readable
createdb scratch_verify && pg_restore -d scratch_verify backups/airfare-<ts>.dump
psql -d scratch_verify -c 'select count(*) from prediction_history'
dropdb scratch_verify
```

## 4. Managed-provider option

Neon Free keeps a **6-hour** restore window (1 GB of change history) with instant branching; paid plans
add point-in-time recovery. If production uses Neon, the cron above is a second line of defence rather
than the primary one. Provider backup configuration is **not done** — it requires the account.

## 5. Known gap that no backup closes

A restore reverses *data*, not *schema*. Migrations are forward-only: rolling the application back
after a migration requires restoring the pre-deploy dump (destructive, needs sign-off). The production
workflow takes that dump immediately before migrating, which is why the dump step is not optional.
