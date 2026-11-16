# Phase 6 — Docker & Container Verification

**Status: configuration VERIFIED · image build and runtime BLOCKED (no Docker permissions in this
environment).**

Raw evidence: `docs/phase_6/evidence/docker.txt`.

## 1. What exists in the repository

| Artifact | Path | State |
|---|---|---|
| Backend image | `backend/Dockerfile` | present, reviewed below |
| Orchestration | `backend/docker-compose.yml` (API + PostgreSQL, named volume, healthchecks) | present |
| Build context exclusions | `.dockerignore` | present |
| Frontend image | — | **missing** (frontend is served by Vite locally; no nginx/static image exists) |
| Root compose file | — | **missing** (compose lives under `backend/`) |

## 2. `docker compose config` — PASS

```
docker compose config          → error: required variable POSTGRES_PASSWORD is missing a value
POSTGRES_PASSWORD=… docker compose config → exit 0, fully interpolated model
```

The first result is **correct behaviour**: the compose file uses
`POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}` so no password is ever
baked in. With a value supplied, Compose renders:

- `db`: `postgres:16-alpine`, `pg_isready` healthcheck (10 s interval, 5 retries, 10 s start period),
  named volume `pgdata:/var/lib/postgresql/data`, port `${POSTGRES_PORT:-5432}`.
- `api`: built from `backend/Dockerfile` with context `..`; `depends_on: db: condition:
  service_healthy`; env injected from the environment (`DATABASE_URL` composed from the same vars,
  `CORS_ORIGINS`, `API_KEY`, `RATE_LIMIT_PER_MINUTE`, `MAX_REQUEST_BYTES`,
  `EXPECTED_MODEL_VERSION`); healthcheck `curl -fsS /ready` (30 s, start period 25 s).
- Both services share the default bridge network; only `api:8000` and `db:5432` are published.

## 3. Dockerfile review (static)

| Requirement | Finding |
|---|---|
| Base image | `python:3.12-slim`, pinned by minor |
| Dependencies | `pip install --no-cache-dir -r backend/requirements.txt` with `PIP_NO_CACHE_DIR=1` |
| Non-root | `useradd --uid 10001 airfare` + `USER airfare` ✅ |
| Health check | `HEALTHCHECK … curl -fsS http://127.0.0.1:8000/ready` ✅ (matches the API's real readiness contract) |
| Entrypoint | `/app/backend/docker-entrypoint.sh` (waits for the DB, runs migrations) |
| Model artifacts | copied read-only into the image; the process never writes to `/app/models` |
| Secrets | none in the image; all secrets arrive as environment variables |
| Image size | **not measured** (build blocked); expect ≈ 1.2–1.6 GB because of scikit-learn, SHAP, XGBoost/LightGBM/CatBoost wheels |

## 4. Build / run — BLOCKED

```
$ docker compose build           # (POSTGRES_PASSWORD supplied)
permission denied while trying to connect to the Docker daemon socket at
unix:///var/run/docker.sock: Head "http://%2Fvar%2Frun%2Fdocker.sock/_ping":
dial unix /var/run/docker.sock: connect: permission denied

$ docker build -f Dockerfile -t sih26056-backend:phase6-check ..
ERROR: permission denied while trying to connect to the Docker daemon socket …

$ docker ps
permission denied while trying to connect to the Docker API at unix:///var/run/docker.sock

$ sudo -n true
sudo: The "no new privileges" flag is set, which prevents sudo from running as root.
```

Environment facts: `uid=76412635(fb48c703b46fb31f49f94f0502)`, socket `srw-rw---- root:docker`,
`NoNewPrivs: 1`. The Docker **client** is installed (29.1.3, Compose 2.40.3); the daemon is reachable
only by root/`docker` group, and this sandbox forbids privilege escalation.

**Therefore no image was built and no container was run.** Service startup, dependency ordering,
persistent volume behaviour, restart policy, container logs, graceful shutdown and image size are
**UNVERIFIED** and are not claimed.

## 5. Reproduce on a Docker-enabled machine

```bash
git clone <repo> && cd <repo>
cp backend/.env.example backend/.env          # set POSTGRES_PASSWORD (and API_KEY if desired)

docker compose -f backend/docker-compose.yml config          # syntax + interpolation
docker compose -f backend/docker-compose.yml build           # build API image
docker compose -f backend/docker-compose.yml up -d           # db healthy → api starts
docker compose -f backend/docker-compose.yml ps              # both healthy
docker compose -f backend/docker-compose.yml logs -f api     # startup logs
curl -fsS http://127.0.0.1:8000/ready                        # readiness from the container

# persistence across restart
curl -s -X POST http://127.0.0.1:8000/api/v1/predict -H 'Content-Type: application/json' \
  -d '{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,"stops":"zero","days_left":15,"cabin":"Economy"}'
docker compose -f backend/docker-compose.yml restart api
curl -s 'http://127.0.0.1:8000/api/v1/predictions?limit=1'    # row must still exist

# graceful shutdown
docker compose -f backend/docker-compose.yml down            # keep the volume
```

Verification checklist to run there (all currently **UNVERIFIED**):
functional API inside the container · DB healthcheck gating · volume survives `down`/`up` ·
`restart: unless-stopped` behaviour · `docker stats` CPU/memory · non-root confirmed with
`docker run --rm --entrypoint id <image> -un` · image size with `docker images`.

## 6. Gaps to close before production

1. Add `frontend/Dockerfile` (nginx serving `dist/` + `/api` proxy) or deploy `dist/` to a static host.
2. Move/duplicate the compose file to the repository root so `docker compose up` works without `-f`.
3. Add a `docker` job to CI that actually builds both images (the workflow already contains the
   backend build + non-root assertion; it cannot run here, but it will on GitHub-hosted runners).
