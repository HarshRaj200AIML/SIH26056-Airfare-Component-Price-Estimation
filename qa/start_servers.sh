#!/usr/bin/env bash
# Starts the five differently-configured API instances used by qa/api_contract.py.
# Usage: bash qa/start_servers.sh {start|stop}
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
PY="./.venv/bin/python"
PG_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare"
LOG_DIR="/tmp/phase6_logs"
PID_FILE="/tmp/phase6_pids"
mkdir -p "$LOG_DIR"

stop() {
  if [ -f "$PID_FILE" ]; then
    while read -r pid; do
      [ -n "$pid" ] && kill -KILL "$pid" 2>/dev/null || true
    done < "$PID_FILE"
    rm -f "$PID_FILE"
    echo "stopped phase6 API instances"
  else
    echo "no pid file"
  fi
}

start_one() {
  local port="$1"; shift
  local log="$LOG_DIR/api_$port.log"
  rm -f "$log"
  env "$@" DB_DISABLE_POOL=1 \
    nohup setsid "$PY" -m uvicorn backend.app.main:app --host 127.0.0.1 --port "$port" \
    > "$log" 2>&1 &
  echo "$!" >> "$PID_FILE"
}

wait_for() {
  local port="$1" name="$2"
  for _ in $(seq 1 60); do
    if curl -s -o /dev/null "http://127.0.0.1:$port/health" 2>/dev/null; then
      echo "  $name ($port) up"
      return 0
    fi
    sleep 0.5
  done
  echo "  $name ($port) FAILED to start; last log lines:" >&2
  tail -15 "$LOG_DIR/api_$port.log" >&2
  return 1
}

if [ "${1:-start}" = "stop" ]; then stop; exit 0; fi

stop >/dev/null 2>&1 || true
echo "migratingSQLite fixtures..."
rm -f /tmp/qa_rate.db /tmp/qa_auth.db
ALEMBIC_DATABASE_URL=sqlite:////tmp/qa_rate.db "$PY" -m alembic -c backend/alembic.ini upgrade head >/dev/null
ALEMBIC_DATABASE_URL=sqlite:////tmp/qa_auth.db "$PY" -m alembic -c backend/alembic.ini upgrade head >/dev/null

echo "starting instances..."
start_one 8010 DATABASE_URL="$PG_URL" PERSISTENCE_ENABLED=true RATE_LIMIT_PER_MINUTE=0 LOG_LEVEL=WARNING
start_one 8011 DATABASE_URL="sqlite:////tmp/qa_rate.db" RATE_LIMIT_PER_MINUTE=3 LOG_LEVEL=WARNING
start_one 8012 DATABASE_URL="sqlite:////tmp/qa_auth.db" API_KEY=phase6-test-key RATE_LIMIT_PER_MINUTE=0 LOG_LEVEL=WARNING
start_one 8013 DATABASE_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:59999/nope" DB_CONNECT_TIMEOUT=2 RATE_LIMIT_PER_MINUTE=0 LOG_LEVEL=WARNING
start_one 8014 MODEL_DIR=/nonexistent/models RATE_LIMIT_PER_MINUTE=0 LOG_LEVEL=WARNING

wait_for 8010 "main (PostgreSQL)"
wait_for 8011 "rate-limited"
wait_for 8012 "api-key"
wait_for 8013 "database down"
wait_for 8014 "model down"
echo "all instances up; logs in $LOG_DIR"
