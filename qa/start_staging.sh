#!/usr/bin/env bash
# Staging-equivalent deployment on this host: PostgreSQL + multi-worker uvicorn (production settings)
# + the built frontend served by `vite preview` with SPA fallback. No dev reload, no dev proxy.
#
#   bash qa/start_staging.sh start     # build frontend, start API :8100 and web :4173
#   bash qa/start_staging.sh stop
#   bash qa/start_staging.sh status
#
# Differences from a real staging deployment are documented in docs/phase_7/live_smoke_test_report.md
# (no public DNS, no TLS, single host).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
PY="./.venv/bin/python"
API_PORT="${API_PORT:-8100}"
WEB_PORT="${WEB_PORT:-4173}"
API_PID=/tmp/phase7_api.pid
WEB_PID=/tmp/phase7_web.pid
API_LOG=/tmp/phase7_api.log
WEB_LOG=/tmp/phase7_web.log
DATABASE_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare"
# The shared key is a test value for this host only; real deployments inject it from a secret store.
export STAGING_API_KEY="${STAGING_API_KEY:-phase7-staging-key}"

wait_for() {
  local url="$1" tries="${2:-90}"
  for _ in $(seq 1 "$tries"); do
    if curl -fsS -o /dev/null "$url" 2>/dev/null; then return 0; fi
    sleep 1
  done
  return 1
}

stop_pidfile() {
  local file="$1"
  [ -f "$file" ] || return 0
  local pid; pid="$(cat "$file")"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    pkill -P "$pid" 2>/dev/null || true
    sleep 1
    kill -KILL "$pid" 2>/dev/null || true
  fi
  rm -f "$file"
}

# The recorded PID can be a wrapper (setsid/npx), so also free the listening port by owner.
free_port() {
  local port="$1" pid
  # `|| true`: with `set -o pipefail` an empty port (the normal case on a fresh host) makes grep exit
  # 1, which used to abort the whole script before anything started.
  pid="$(ss -ltnp 2>/dev/null | grep ":${port} " | grep -oP 'pid=\K[0-9]+' | head -1 || true)"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    kill -KILL "$pid" 2>/dev/null || true
    sleep 1
  fi
}

start() {
  # 1. frontend production build. Empty VITE_API_BASE_URL = same-origin calls, which the preview
  #    server proxies to the API exactly as a reverse proxy would in staging/production.
  ( cd frontend \
      && VITE_API_BASE_URL= npm run build >/tmp/phase7_build.log 2>&1 ) \
    || { echo "frontend build failed; see /tmp/phase7_build.log" >&2; tail -20 /tmp/phase7_build.log >&2; exit 1; }

  # 2. API: production environment, two workers, no reload, JSON logs, restricted CORS
  stop_pidfile "$API_PID"
  free_port "$API_PORT"
  : > "$API_LOG"
  ENVIRONMENT=production LOG_LEVEL=INFO LOG_JSON=true \
  DATABASE_URL="$DATABASE_URL" PERSISTENCE_ENABLED=true \
  API_KEY="$STAGING_API_KEY" RATE_LIMIT_PER_MINUTE=120 MAX_REQUEST_BYTES=32768 \
  CORS_ORIGINS="http://127.0.0.1:${WEB_PORT},http://localhost:${WEB_PORT}" \
  nohup setsid "$PY" -m uvicorn backend.app.main:app \
      --host 127.0.0.1 --port "$API_PORT" --workers 2 --no-access-log \
      > "$API_LOG" 2>&1 &
  echo $! > "$API_PID"
  wait_for "http://127.0.0.1:${API_PORT}/health" || { echo "API failed to start" >&2; tail -20 "$API_LOG" >&2; exit 1; }

  # 3. static frontend with SPA fallback
  stop_pidfile "$WEB_PID"
  free_port "$WEB_PORT"
  : > "$WEB_LOG"
  ( cd frontend \
      && nohup setsid env VITE_API_PROXY_TARGET="http://127.0.0.1:${API_PORT}" \
           __VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS="${PREVIEW_ALLOWED_HOST:-}" \
           npx vite preview --host 0.0.0.0 --port "$WEB_PORT" --strictPort \
           > "$WEB_LOG" 2>&1 & echo $! > "$WEB_PID" )
  wait_for "http://127.0.0.1:${WEB_PORT}/" || { echo "web failed to start" >&2; tail -20 "$WEB_LOG" >&2; exit 1; }

  echo "staging up: api http://127.0.0.1:${API_PORT}  web http://127.0.0.1:${WEB_PORT}"
}

case "${1:-start}" in
  start) start ;;
  stop)
    stop_pidfile "$WEB_PID"; free_port "$WEB_PORT"
    stop_pidfile "$API_PID"; free_port "$API_PORT"
    echo "staging stopped"
    ;;
  status)
    curl -fsS -o /dev/null "http://127.0.0.1:${API_PORT}/health" && echo "api: up" || echo "api: down"
    curl -fsS -o /dev/null "http://127.0.0.1:${WEB_PORT}/" && echo "web: up" || echo "web: down"
    ;;
  *) echo "usage: $0 {start|stop|status}" >&2; exit 2 ;;
esac
