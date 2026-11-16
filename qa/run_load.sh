#!/usr/bin/env bash
# Run the Phase 6 load scenarios against a warm backend on :8010 and keep every CSV as evidence.
# Usage: bash qa/run_load.sh [duration]   (default 30s per scenario)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
OUT="docs/phase_6/evidence/load"
DURATION="${1:-30s}"
HOST="http://127.0.0.1:8010"
mkdir -p "$OUT"

if ! curl -sf -o /dev/null "$HOST/health"; then
  echo "backend not answering on $HOST — start it with: bash qa/restart_api.sh pg" >&2
  exit 1
fi

# Warm-up: first prediction and first explanation build caches, so they are not counted as load.
curl -s -o /dev/null -X POST "$HOST/api/v1/predict" -H 'Content-Type: application/json' \
  -d '{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,"stops":"zero","days_left":15,"cabin":"Economy"}'
curl -s -o /dev/null -X POST "$HOST/api/v1/predict/explain" -H 'Content-Type: application/json' \
  -d '{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,"stops":"zero","days_left":15,"cabin":"Economy"}'

for USERS in 1 5 10 25 50; do
  echo "--- ${USERS} users, ${DURATION} ---"
  ./.venv/bin/locust -f qa/locustfile.py --headless \
    -u "$USERS" -r "$USERS" -t "$DURATION" --host "$HOST" \
    --csv "$OUT/u${USERS}" --only-summary --loglevel WARNING
done
echo "CSV files written to $OUT"
