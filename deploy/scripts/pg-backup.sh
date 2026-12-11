#!/usr/bin/env bash
# PostgreSQL 16 logical backup for the SIH26056 API.
#
# This script was authored in Phase 17 but has NEVER been executed against a real PostgreSQL
# server, because no PostgreSQL server exists in the development environment. Treat it as a
# reviewed procedure to run on staging first, not as already-verified automation.
#
#   DATABASE_URL='postgresql://airfare@db:5432/airfare' \
#   BACKUP_DIR=/srv/sih26056/backups \
#   bash deploy/scripts/pg-backup.sh
#
# Design rules:
#   * Custom format (-Fc): compressed, supports selective restore and parallel restore.
#   * The dump is verified with `pg_restore --list` and a SHA-256 sidecar file is written, so a
#     truncated backup is detected at backup time rather than during a recovery.
#   * Files are created with 0600 permissions (umask 077): they contain every stored row.
#   * Retention never removes a file unless APPLY_RETENTION=1 is set explicitly, and it only ever
#     considers files this script itself produced (prefix + .dump suffix). Historical backups that
#     a human placed in BACKUP_DIR are never touched.
#   * No credential is printed: the URL is passed to pg_dump through the environment, never echoed.
set -euo pipefail

: "${DATABASE_URL:?set DATABASE_URL to the PostgreSQL connection string (never commit it)}"
BACKUP_DIR="${BACKUP_DIR:-/srv/sih26056/backups}"
PREFIX="${BACKUP_PREFIX:-sih26056}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
APPLY_RETENTION="${APPLY_RETENTION:-0}"

for bin in pg_dump pg_restore sha256sum; do
  command -v "$bin" >/dev/null 2>&1 || {
    echo "ERROR: $bin not found. Run this on the database host/container with postgresql-client 16." >&2
    exit 1
  }
done

umask 077
mkdir -p "$BACKUP_DIR"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
out="$BACKUP_DIR/${PREFIX}-${stamp}.dump"

echo "backup: dumping to $out"
# --no-owner/--no-privileges keeps the dump restorable into a database whose role names differ.
pg_dump --format=custom --no-owner --no-privileges --file="$out" "$DATABASE_URL"

# Integrity: pg_restore parses the archive's table of contents. A failed dump fails here.
if ! pg_restore --list "$out" >/dev/null 2>&1; then
  echo "ERROR: the archive at $out is not readable; do not rely on it." >&2
  exit 1
fi

sha256sum "$out" > "$out.sha256"
bytes="$(wc -c < "$out" | tr -d ' ')"
echo "backup: ok  file=$out  bytes=$bytes"
echo "backup: checksum written to $out.sha256"

# ---------------------------------------------------------------------------- retention
if [ "$APPLY_RETENTION" = "1" ]; then
  echo "retention: removing ${PREFIX}-*.dump older than ${RETENTION_DAYS} days"
  find "$BACKUP_DIR" -maxdepth 1 -type f -name "${PREFIX}-*.dump" \
    -mtime +"$RETENTION_DAYS" -print -delete
else
  stale="$(find "$BACKUP_DIR" -maxdepth 1 -type f -name "${PREFIX}-*.dump" \
    -mtime +"$RETENTION_DAYS" | wc -l | tr -d ' ')"
  echo "retention: ${stale} file(s) older than ${RETENTION_DAYS} days kept (APPLY_RETENTION is not 1)"
fi

echo "backup: copy $out off this host (object storage) and store the .sha256 next to it."
