# Environment and deployment audit (Phase H)

Date: 2026-11-24. Everything below was read from the workspace or probed on the running machine; nothing
was deployed and no host was touched.

## 1. Verified configuration contract

`backend/app/core/config.py` (`Settings`, pydantic-settings) reads `.env` then `backend/.env`, is
case-insensitive, **ignores unknown keys**, and resolves relative paths against the repo root. Fields
that exist today (and therefore can be configured):

| Group | Variables |
| --- | --- |
| App | `APP_NAME`, `APP_VERSION`, `API_V1_PREFIX`, `ENVIRONMENT`, `LOG_LEVEL`, `LOG_JSON` |
| Model | `MODEL_DIR`, `REPORTS_DIR`, `EXPECTED_MODEL_VERSION`, `EXPLANATION_CACHE_SIZE`, `REFERENCE_DATASET_PATH` |
| Database | `DATABASE_URL`, `PERSISTENCE_ENABLED`, `DB_ECHO`, `DB_POOL_PRE_PING`, `DB_CONNECT_TIMEOUT` |
| Security | `CORS_ORIGINS` (comma list or JSON), `API_KEY`, `RATE_LIMIT_PER_MINUTE`, `MAX_REQUEST_BYTES` |
| Alerts | `ALERTS_SCHEDULER_ENABLED`, `ALERTS_POLL_SECONDS`, `ALERTS_MAX_PER_CYCLE`, `ALERTS_MAX_FAILURES`, `ALERT_DEFAULT_COOLDOWN_MINUTES`, `ALERT_EMAIL_ENABLED`, `ALERT_EMAIL_FROM` |

Production guard verified in code: `ENVIRONMENT=production` with a blank `API_KEY` raises at startup, so
a host cannot come up with a public prediction history.

## 2. Divergence found, and the fix applied

`.env.example` (Phase 8) still advertises `AUTH_*`, `FARE_API_*`, `RATE_LIMIT_BACKEND`,
`RATE_LIMIT_PER_IP_PER_MINUTE`, `APP_ENV`, `APP_BASE_URL`, `DB_POOL_SIZE`… none of which exist on
`Settings`; because unknown keys are ignored, copying it silently produces an unconfigured service (no
error, just defaults). `deploy/.env.production.example` **is** current (it lists `API_IMAGE`, `API_KEY`,
`APP_DOMAIN`, `CORS_ORIGINS`, `DATABASE_URL`, `DB_CONNECT_TIMEOUT`, `DB_POOL_PRE_PING`,
`EXPECTED_MODEL_VERSION`, `LOG_JSON`, `LOG_LEVEL`, `MAX_REQUEST_BYTES`, `RATE_LIMIT_PER_MINUTE`).

Changes made (both additive, backed up where required):

1. **New** `.env.local.example` — the current local contract, SQLite default, loopback CORS, no secrets,
   explicit warning that unknown keys are ignored.
2. `.env.example` — **six comment lines added at the top only**, marking it historical and pointing to
   the two current templates. Original content byte-identical otherwise
   (`diff` shows exactly the added lines; backup at
   `artifacts/backups/2026-11-24-final-stabilization/.env.example`, SHA-256
   `dad83d0b9662e550d232964788dc0c924a2706c11d468dde62be88ae968b25a7`).

`deploy/.env.production.example` was **not** modified.

## 3. Local runtime actually in use

| Item | Value |
| --- | --- |
| Python | 3.14.7 from `./.venv` (`pydantic 2.14.3` + vendored `pydantic_core 2.50.4`; must not be upgraded) |
| Node / npm | v26.13.1 / 11.20.0 |
| Backend entry | `uvicorn backend.app.main:app --host 127.0.0.1 --port 8011` (PID 11928 during the run) |
| DB | SQLite `artifacts/dev_ui.db`, Alembic head `0003_phase12_16_integration` |
| Frontend | `npm run dev -- --host 0.0.0.0 --port 5175` (PID 12916), proxy for `/api`, `/health`, `/ready`, `/openapi.json` |
| Health | `/health` 200, `uptime_seconds: 28475`, model ready (load 1.453 s, `version_match: true`), DB `sqlite` latency 0.61 ms |
| Ready | `/ready` 200, `ready: true`, model + db checks pass |

Requirements: `requirements.txt` (37 lines, direct deps) + `requirements.lock.txt` (56 lines, pinned
transitive set). No dependency was installed, upgraded or removed in this cycle except the QA-only
Playwright packages (see `E2E_TEST_REPORT.md`).

## 4. Production path present in the repo (not executed)

| Artefact | Purpose | Status here |
| --- | --- | --- |
| `backend/Dockerfile`, `backend/docker-compose.yml` | local stack: `db` (postgres:16-alpine) + `api`, migrations on start | **not run** — no Docker |
| `deploy/docker-compose.prod.yml` | single-host prod: `api` image + `web` (nginx SPA build) + `edge` (Caddy TLS), healthchecks, JSON log rotation (20 MB × 5) | **not run** |
| `deploy/Caddyfile` | automatic TLS, HSTS, `X-Content-Type-Options`, `X-Frame-Options: DENY`, Referrer-Policy, Permissions-Policy, same-origin CSP, `/api` proxy | **not run** |
| `deploy/bootstrap-host.sh` | host bootstrap | **not run** |
| `frontend/Dockerfile`, `frontend/nginx.conf` | SPA build served with SPA fallback and `/api` proxy | **not run** |
| `deploy/.env.production.example` | prod variable contract (module names verified against `Settings`) | read only |

Nothing was deployed, published, or opened to the internet. There is no cloud host, no TLS certificate
and no DNS record in this environment, so a live deployment cannot be claimed.

## 5. Build and preview commands (verified)

```bash
# backend
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011
# frontend
cd frontend && npm install && npm run dev -- --host 0.0.0.0 --port 5175
cd frontend && npm run typecheck && npm run test:run && npm run build   # verified this cycle
cd qa && npx playwright test                                            # verified this cycle
```

## 6. Gaps / risks

| # | Gap | Impact | Mitigation |
| --- | --- | --- | --- |
| E1 | PostgreSQL never exercised (no server, no Docker, no installable binaries) | 10 tests skip; SQLite-only evidence | Documented; migrations are dialect-neutral; run `pytest` against a real PG before release |
| E2 | Redis absent, rate limit in-process | limit multiplies per worker | Documented in `SECURITY_READINESS_REPORT.md` |
| E3 | No production container build was executed | Dockerfiles/Caddyfile are unverified | Build once on a Docker host and run the smoke checks |
| E4 | No TLS/host/DNS | HTTPS, HSTS, CSP behaviour unproven | Verify after first real deployment |
| E5 | Installed venv diverges from `requirements.lock.txt` (local pydantic_core copy) | reproducibility risk | Recreate the venv from the lockfile on Linux for release |
| E6 | `qa/axe-scan.mjs` referenced by `qa/package.json` does not exist | `npm run axe` fails; no automated a11y compare | Documented; unit + E2E role checks used instead |
| E7 | `.env` holds no `API_KEY` | open history/alerts on loopback | Fail-closed guard in production; set a key before exposing |

## 7. Backup and restore

Backups from earlier passes remain untouched (`artifacts/backups/2026-11-24/`,
`artifacts/backups/2026-11-24-option-d/`). This cycle added
`artifacts/backups/2026-11-24-final-stabilization/.env.example` before editing that file. To restore:
copy the file back over `.env.example` (no other pre-existing file was modified).
