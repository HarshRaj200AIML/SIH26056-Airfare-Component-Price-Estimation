#!/usr/bin/env sh
# Apply database migrations, then hand over to the CMD (usually uvicorn).
#
# Migrations are idempotent (`alembic upgrade head`) and serialised with a PostgreSQL advisory lock in
# alembic/env.py, so several replicas can start at once without racing.
set -eu

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "entrypoint: applying database migrations"
  alembic -c /app/backend/alembic.ini upgrade head
  echo "entrypoint: migrations up to date"
fi

exec "$@"
