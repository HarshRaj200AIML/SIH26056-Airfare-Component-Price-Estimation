# Phase 7 — Docker Runtime Verification

**Status: BLOCKED for build/run · configuration verified · a real container was never started.**

The Phase 6 blocker persists in this environment and is re-verified here rather than assumed.

## 1. Exact blocker (evidence `evidence/docker.txt`, reproduced 2026-11-16)

```
$ docker --version && docker compose version
Docker version 29.1.3, build 29.1.3-0ubuntu3~24.04.2
Docker Compose version 2.40.3+ds1-0ubuntu1~24.04.1

$ docker info | grep -iE "server:|permission"
Server:
permission denied while trying to connect to the docker API at unix:///var/run/docker.sock

$ docker compose build
permission denied while trying to connect to the Docker daemon socket at unix:///var/run/docker.sock:
Head "http://%2Fvar%2Frun%2Fdocker.sock/_ping": dial unix /var/run/docker.sock: connect: permission denied

$ ls -l /var/run/docker.sock
srw-rw---- 1 root docker 0 Nov  8 23:23 /var/run/docker.sock

$ id
uid=76412635(fb48c703b46fb31f49f94f0502) gid=1001(freebuff)

$ grep NoNewPrivs /proc/self/status
NoNewPrivs:	1

$ sudo -n true
sudo: The "no new privileges" flag is set, which prevents sudo from running as root.

$ command -v podman nerdctl rootlesskit
(no alternative container runtime installed)
```

Client present, daemon unreachable, no group membership, privilege escalation disabled by the kernel,
no rootless alternative. **Therefore `docker compose build`, `up -d`, `ps`, `logs` and `down` were never
executed and no container behaviour is claimed.**

## 2. What was verified instead (configuration, not runtime)

| Check | Result |
|---|---|
| `docker compose config` with `POSTGRES_PASSWORD` set | ✅ valid, fully interpolated (API + PostgreSQL, healthchecks, volume) |
| `docker compose config` **without** the password | ✅ fails fast: `required variable POSTGRES_PASSWORD is missing a value` — no default credential |
| Backend Dockerfile syntax and content | ✅ non-root `USER airfare` (uid 10001), `HEALTHCHECK … /ready`, entrypoint waits for DB and runs migrations, model copied read-only |
| `.dockerignore` | ✅ excludes `.venv`, `node_modules`, `data/`, `docs/`, caches |
| **Startup crash found by imitating the container env** | ❌→✅ see below |

### 2.1 Defect found and fixed by reading the compose environment

`backend/docker-compose.yml` passes `CORS_ORIGINS: http://localhost:3000` (comma-separated). Under
`pydantic-settings` 2.16.3, a `list[str]` field is JSON-decoded **before** validators run, so importing
the app raised:

```
pydantic_settings.exceptions.SettingsError: error parsing value for field "cors_origins"
```

The container would have crash-looped at boot. This was invisible in Phase 6 because the daemon was
unavailable; it was caught in Phase 7 by launching the API with the exact compose environment.

Fix: `cors_origins: Annotated[list[str], NoDecode]` plus JSON-aware splitting in the validator.
Regression coverage: `backend/tests/test_config_env.py` (comma form, JSON form, empty form, production
flags) — backend suite now **114 passed**.

## 3. Reproduction on a Docker-enabled machine

```bash
cp backend/.env.example backend/.env       # set POSTGRES_PASSWORD (>=16 chars), optionally API_KEY
docker compose -f backend/docker-compose.yml config
docker compose -f backend/docker-compose.yml build
docker compose -f backend/docker-compose.yml up -d
docker compose -f backend/docker-compose.yml ps           # db healthy before api starts
docker compose -f backend/docker-compose.yml logs -f api

# smoke inside the stack
curl -fsS http://127.0.0.1:8000/health
curl -fsS -X POST http://127.0.0.1:8000/api/v1/predict -H 'Content-Type: application/json' \
  -d '{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,"stops":"zero","days_left":15,"cabin":"Economy"}'

# persistence across restart (the test Phase 6 could not run)
docker compose -f backend/docker-compose.yml restart api
curl -s 'http://127.0.0.1:8000/api/v1/predictions?limit=1'
docker compose -f backend/docker-compose.yml restart db
curl -s 'http://127.0.0.1:8000/api/v1/predictions?limit=1'   # row must survive
docker compose -f backend/docker-compose.yml down            # volume retained
```

Checks to record there (currently UNVERIFIED): internal DNS `api→db`, healthcheck ordering,
`pgdata` volume survival across `down/up`, graceful shutdown (SIGTERM drains uvicorn), non-root
(`docker run --rm --entrypoint id <image> -un`), image size, and startup logs showing
`startup_complete model_status=ready`.

## 4. What the equivalent verified runtime covers today

Because containers are unavailable, the deployment was instead exercised as a **production-mode
process deployment** on this host (see `live_smoke_test_report.md`): PostgreSQL 16.2 + uvicorn
`--workers 2` with production settings + the built frontend served with SPA fallback and a reverse-proxy
equivalent. That verifies the application, configuration parsing, CORS, auth, migrations and smoke
behaviour — it does **not** verify image builds, container networking, volume persistence or orchestration.

## 5. Gaps to close

1. Build and run the stack on a Docker-enabled host and record the checklist in §3.
2. Add `frontend/Dockerfile` (nginx + `/api` proxy) — still missing.
3. Move/duplicate the compose file to the repository root for `docker compose up` without `-f`.
4. Add the model artifact to the build context path documented in `environment_configuration.md`
   (the image cannot serve without `models/phase3/best_model.joblib`).
