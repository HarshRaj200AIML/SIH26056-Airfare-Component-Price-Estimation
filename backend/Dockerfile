# Build context is the REPOSITORY ROOT so the image can include src/ and models/.
#   docker build -f backend/Dockerfile -t airfare-api .
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app \
    APP_ENV=production

WORKDIR /app

# Toolchain for psycopg2 wheels is not needed (binary wheel), only curl for health checks.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Application code and the trained Phase 3 artefacts (read-only at runtime).
COPY src /app/src
COPY config /app/config
COPY models /app/models
COPY backend /app/backend
# Ship only the aggregate Phase 26 JSON evidence, never its experimental model artifacts.
COPY .github/fixtures/phase26/ /app/artifacts/phase_26/

# Run as a non-root user; the model directory stays read-only for the process.
RUN useradd --create-home --uid 10001 airfare \
    && chown -R airfare:airfare /app
USER airfare

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/ready || exit 1

ENTRYPOINT ["/app/backend/docker-entrypoint.sh"]
# --no-proxy-headers: the application resolves the client address itself
# (backend/app/core/client_ip.py) against TRUSTED_PROXY_IPS. Uvicorn's own proxy handling
# defaults to trusting 127.0.0.1 only, so behind the web/edge containers it would either
# ignore the real chain (one shared rate-limit bucket) or, widened to '*', trust a
# client-supplied header. One owner for that decision, and it is testable in-process.
CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-proxy-headers"]
