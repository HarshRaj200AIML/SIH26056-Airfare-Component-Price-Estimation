#!/usr/bin/env bash
# PostgreSQL 16 restore for the SIH26056 API.
#
# Authored in Phase 17, NEVER executed against a real PostgreSQL server (none is available in the
# development environment). Rehearse it on staging before relying on it.
#
#   RESTORE_DATABASE_URL='postgresql://airfare@db:5432/airfare_restore_check' \
#   bash deploy/scripts/pg-restore.sh /srv/sih26056/backups/sih26056-20261124T101500Z.dump
#
# Safety rules (deliberate, non-negotiable):
#   * Restores only into an EMPTY database. It never drops, truncates or overwrites anything, and it
#     refuses to run when the target already has tables in the public schema.
#   * Verifies the archive checksum when a .sha256 sidecar exists next to the dump.
#   * Uses --exit-on-error so a partially applied restore fails loudly instead of looking successful.
#   * Verifies the migration revision and the table count after the restore.
#   * Promotion to production (changing DATABASE_URL) is a separate, human step.
set -euo pipefail

DUMP="${1:-}"
[ -n "$DUMP" ] || { echo "usage: $0 <path/to/backup.dump>" >&2; exit 2; }
[ -f "$DUMP" ] || { echo "ERROR: $DUMP does not exist" >&2; exit 1; }
: "${RESTORE_DATABASE_URL:?set RESTORE_DATABASE_URL to the EMPTY target database}"

for bin in pg_restore psql sha256sum; do
  command -v "$bin" >/dev/null 2>&1 || {
    echo "ERROR: $bin not found (postgresql-client 16 required)." >&2
    exit 1
  }
done

if [ -f "$DUMP.sha256" ]; then
  echo "restore: verifying archive checksum"
  ( cd "$(dirname "$DUMP")" && sha256sum --check "$(basename "$DUMP").sha256" ) >/dev/null \
    || { echo "ERROR: checksum mismatch for $DUMP; refuse to restore." >&2; exit 1; }
else
  echo "restore: WARNING no .sha256 sidecar found; integrity cannot be verified before restore"
fi

pg_restore --list "$DUMP" >/dev/null || { echo "ERROR: unreadable archive" >&2; exit 1; }

existing="$(psql "$RESTORE_DATABASE_URL" -tAc \
  "select count(*) from information_schema.tables where table_schema = 'public'")"
if [ "${existing:-0}" != "0" ]; then
  echo "ERROR: target database is not empty (${existing} table(s) in public)." >&2
  echo "       Create a new database and restore there; this script never overwrites data." >&2
  exit 1
fi

echo "restore: loading $DUMP"
pg_restore --no-owner --no-privileges --exit-on-error \
  --dbname="$RESTORE_DATABASE_URL" "$DUMP"

echo "restore: verifying"
revision="$(psql "$RESTORE_DATABASE_URL" -tAc "select version_num from alembic_version" | tr -d '[:space:]')"
tables="$(psql "$RESTORE_DATABASE_URL" -tAc \
  "select count(*) from information_schema.tables where table_schema = 'public'")"
rows="$(psql "$RESTORE_DATABASE_URL" -tAc "select count(*) from prediction_history")"

echo "restore: alembic_version=$revision  tables=$tables  prediction_history_rows=$rows"
echo "restore: next steps"
echo "  1. compare $rows with the row count recorded at backup time"
echo "  2. run: alembic -c backend/alembic.ini upgrade head   (must report 'already up to date')"
echo "  3. start the API against this database and check GET /ready"
echo "  4. only then switch production DATABASE_URL over, and keep the previous database intact"
