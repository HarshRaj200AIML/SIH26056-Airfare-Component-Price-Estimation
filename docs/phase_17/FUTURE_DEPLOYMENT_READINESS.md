# Phase 17 — Future Deployment Readiness (documentation only, nothing deployed)

## Scope

Static review of `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`,
`deploy/docker-compose.prod.yml`, `deploy/Caddyfile`, `deploy/bootstrap-host.sh`,
`.github/workflows/*` and the deployment templates — plus the requirements a future deployment must meet.

**Nothing was built, started, published or registered.** Docker, Compose, Caddy, a domain and a
certificate are all absent from this machine, and Phase 17 does not authorise deploying.

## Current deployment assets

| Asset | Result of static review |
|---|---|
| `backend/Dockerfile` | multi-stage; `python:3.12-slim`; runs as **non-root uid 10001**; installs `backend/requirements.txt` (ranges); exposes 8000 |
| `frontend/Dockerfile` | build stage `node:22-alpine` → runtime `nginx:1.27-alpine`; **no `USER` directive, so nginx master runs as root** |
| `frontend/nginx.conf` | proxies `/api/` to `http://api:8000`; SPA fallback; `client_max_body_size 64k`; `proxy_read_timeout 30s` |
| `deploy/docker-compose.prod.yml` | services `api`, `web`, `edge`; **no `db` service** (PostgreSQL is expected to be external); no Redis |
| `deploy/Caddyfile` | reverse proxy for the app domain, `encode`, `header` block; automatic TLS is Caddy's default |
| `deploy/bootstrap-host.sh` | pinned Docker packages, host hardening steps |
| `.github/workflows/ci.yml` | backend + frontend + E2E job definitions |
| `.github/workflows/deploy-staging.yml` / `deploy-production.yml` | build/push and rollout steps |

## Findings from the static review (blocking one or more of them before any real deployment)

| # | Sev | Finding | Required action |
|---|---|---|---|
| 1 | **H** | `deploy-production.yml` runs `docker compose exec db …` but the production Compose file defines **no `db` service** | Fix the workflow or add the documented external database step; today the production job would fail at that step |
| 2 | **H** | uvicorn's `--forwarded-allow-ips` defaults to `127.0.0.1`, so behind the `web`/`edge` proxies every request appears to come from the proxy: the per-IP rate limiter becomes **one shared bucket** | Set `--proxy-headers --forwarded-allow-ips=<proxy subnet>` in the API command, and confirm with a two-client test that limits are per client |
| 3 | **M** | `frontend` image runs nginx as root (no `USER`) | Use `nginxinc/nginx-unprivileged` or drop privileges; then re-test the SPA fallback and port |
| 4 | **M** | Base images are tag-pinned, not digest-pinned | Pin digests, add a base-image refresh job |
| 5 | **M** | Image installs range-pinned `backend/requirements.txt`, not `requirements.lock.txt` | Choose a reproducibility strategy (lock or constraints file) and test it with a rebuilt image |
| 6 | **M** | No PostgreSQL in Compose and no migration step in the rollout | Decide external managed PostgreSQL vs a `db` service; add `alembic upgrade head` as a pre-start job |
| 7 | **M** | No Redis; rate limiting stays per process | See `RATE_LIMITING_ENGINEERING.md`; single-worker deployment is the honest current limit |
| 8 | **L** | nginx `client_max_body_size 64k` vs API `MAX_REQUEST_BYTES` 32768 | Intentional layering; document that the API limit is the binding one |
| 9 | **L** | Caddy TLS/domain is unverified (no Caddy binary, no domain) | Run `caddy validate --config deploy/Caddyfile` and a certificate staging test in the deployment phase |

## Requirements for a future deployment

### PostgreSQL

- Version 16, managed or self-hosted, **not** in the API container.
- `DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/db` with `sslmode=require`.
- Run `alembic upgrade head` from `backend/` **before** the new API starts (`0003_phase12_16_integration`).
- Pool settings are already conservative (5 + 5, pre-ping, recycle 1800 s); raise `pool_size` only with a
  measured connection count.
- Backups per `BACKUP_RECOVERY_GUIDE.md`; the ten skipped tests must be run against a disposable instance
  first.

### Redis (only when shared rate limiting is implemented)

- Private network, no published port, `requirepass`, `protected-mode yes`, maxmemory policy `noeviction`
  for counters.
- Application must start without it (`REDIS_URL` unset → in-process limiter).
- Fail-open with a warning, per the documented contract.

### Docker runtime

- Docker Engine 27+ with Compose v2; packages pinned in `bootstrap-host.sh`.
- Non-root for both images; read-only root filesystem where possible; `no-new-privileges`.
- Health checks wired to `/ready` (API) and `/` (web); `restart: unless-stopped`.
- One uvicorn worker until concurrency is measured; the model load alone takes ~15 s, so a startup probe
  must allow ≥ 30 s.

### Caddy / TLS / domain

- DNS A/AAAA for the app domain before the first start (Caddy issues certificates on demand).
- `caddy validate --config deploy/Caddyfile` before rollout.
- HSTS, CSP, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` at the proxy (the exact
  header set is in `SECURITY_HARDENING_REPORT.md`).
- API docs stay hidden in production unless `EXPOSE_API_DOCS=true` is a deliberate decision.

### Secrets

- `API_KEY` (32+ random bytes, `openssl rand -hex 32`) is mandatory — the app refuses to boot without it.
- `POSTGRES_PASSWORD`, `DATABASE_URL` and any future SMTP credentials live in the host's secret store or
  a root-owned `deploy/.env.production` with mode 600. Never in the image, never in the repo.
- Validate every rollout with `python deploy/scripts/preflight_production_env.py --env-file …` (exit 0).

### Monitoring

- Scrape `/ready` and `/health`; alert on `ready != 200` for 2 minutes.
- Ship logs to a collector with `LOG_JSON=true`; alert on `alert_poller_cycle_failed` and
  `rate_limited` spikes.
- No `/metrics` endpoint exists yet (documented gap).

### Scaling

- Vertical first: one worker, one model in memory (~8 MB artifact, but the loaded forest plus pandas/SHAP
  is far larger; not measured in Phase 17).
- Horizontal requires the Redis limiter and a shared database — otherwise limits multiply and history is
  still global.
- The route optimizer is CPU-bound at ~1.9 s per request; it needs its own worker pool or batching before
  it can serve real traffic.

### Authentication

- The shared API key is a deployment-wide password. A public user-facing deployment needs the identity
  design in `AUTH_SECURITY_ENGINEERING.md`; do not expose `/predictions` to untrusted users with one key.

### Rollback

1. Keep the previous image tag; `docker compose up -d` with the previous tag is the rollback.
2. Migrations are forward-only in practice — the downgrade path is unverified, so a schema-breaking
   release needs a tested downgrade or a restore from the pre-release dump.
3. Rollback criteria: `/ready` non-200 for 5 minutes, error rate > 5 %, or p95 latency above the measured
   baseline (40 ms predict, 1.9 s optimizer on this machine).

## Verification performed in Phase 17

| Check | Result |
|---|---|
| Static read of every deployment asset | done (findings above) |
| `bash -n deploy/scripts/{pg-backup,pg-restore}.sh` | clean |
| `preflight_production_env.py` on pass/fail fixtures | exit 0 / exit 1 |
| Production docs gate (`ENVIRONMENT=production`) | tested: `/docs` 404 by default |
| Production boot without `API_KEY` | fails fast, tested |
| `docker build`, `docker compose config`, `caddy validate`, TLS handshake | **not run — tools absent** |

## Limitations

- Every "would work" statement above is static reasoning. No image was built, no Compose file was parsed by
  Compose itself, no Caddy config was validated, no certificate was issued.
- The production workflow has at least one step (finding 1) that would fail as written.

## Remaining work

Fix findings 1–6 in the deployment assets, then run the deployment phase on a host with Docker +
PostgreSQL + a domain, in staging first, verifying `/ready`, TLS, headers, two-client rate limits and a
backup/restore drill before any production cut-over.
