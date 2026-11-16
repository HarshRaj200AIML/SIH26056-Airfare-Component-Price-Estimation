#!/usr/bin/env bash
# Restart the E2E backend on :8010 in a specific state, so failure journeys test the real service.
#   bash qa/restart_api.sh pg        PostgreSQL, healthy (default)
#   bash qa/restart_api.sh nodb      PostgreSQL URL pointing at a closed port
#   bash qa/restart_api.sh emptydb   freshly migrated SQLite with no rows
#   bash qa/restart_api.sh down      stop the instance entirely
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
PY="./.venv/bin/python"
PIDFILE="/tmp/phase6_api8010.pid"
LOG="/tmp/phase6_logs/api_8010.log"
mkdir -p /tmp/phase6_logs

stop() {
  if [ -f "$PIDFILE" ]; then
    while read -r pid; do
      [ -n "$pid" ] && kill -KILL "$pid" 2>/dev/null || true
    done < "$PIDFILE"
    rm -f "$PIDFILE"
  fi
  # the uvicorn child may outlive the setsid wrapper
  for _ in 1 2 3; do
    pid=$(ss -ltnp 2>/dev/null | grep ':8010' | grep -oP 'pid=\K[0-9]+' | head -1 || true)
    [ -z "$pid" ] && break
    kill -KILL "$pid" 2>/dev/null || true
    sleep 0.5
  done
}

start_with() {
  local db_url="$1"
  stop
  rm -f "$LOG"
  DATABASE_URL="$db_url" PERSISTENCE_ENABLED=true RATE_LIMIT_PER_MINUTE=0 LOG_LEVEL=WARNING \
    nohup setsid "$PY" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8010 \
    > "$LOG" 2>&1 &
  echo "$!" > "$PIDFILE"
  for _ in $(seq 1 60); do
    if curl -s -o /dev/null "http://127.0.0.1:8010/health" 2>/dev/null; then
      echo "8010 started ($2)"
      return 0
    fi
    sleep 0.5
  done
  echo "8010 failed to start; log:" >&2
  tail -20 "$LOG" >&2
  exit 1
}

case "${1:-pg}" in
  pg)
    start_with "postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare" "PostgreSQL healthy"
    ;;
  nodb)
    start_with "postgresql+psycopg2://airfare:airfare@127.0.0.1:59999/nope" "database unreachable"
    ;;
  emptydb)
    stop
    rm -f /tmp/phase6_empty.db
    ALEMBIC_DATABASE_URL=sqlite:////tmp/phase6_empty.db "$PY" -m alembic -c backend/alembic.ini upgrade head >/dev/null
    start_with "sqlite:////tmp/phase6_empty.db" "empty SQLite history"
    ;;
  down)
    stop
    echo "8010 stopped"
    ;;
  *)
    echo "unknown mode: $1" >&2
    exit 2
    ;;
esac
