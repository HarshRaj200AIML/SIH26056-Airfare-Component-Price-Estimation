# Stage 5 — Production Secrets & Configuration

**Result: PASS for the configuration contract and failure behaviour; BLOCKED for "configure GitHub
Secrets", because this workspace has no authenticated GitHub session (`gh auth status` → not logged
in) and no repository secrets store to write to.**

## 1. Real variable names (read from the implementation, not invented)

Source of truth: `backend/app/core/config.py` (`Settings`, `env_file=(".env", "backend/.env")`,
`case_sensitive=False`), `backend/docker-compose.yml`, `deploy/.env.production.example`.

| Variable | Required? | Used by | Notes |
|---|---|---|---|
| `ENVIRONMENT` | recommended | `Settings.environment`, `is_production` | `production`/`prod` enables the new API-key guard and JSON logs |
| `API_KEY` | **required in production** (new) | `require_api_key` on `/api/v1/predictions` | startup aborts if empty in production |
| `DATABASE_URL` | yes in deployment | SQLAlchemy engine | SQLAlchemy form, e.g. `postgresql+psycopg2://…?sslmode=require` |
| `CORS_ORIGINS` | yes for direct-API clients | CORS middleware | comma list or JSON list; same-origin proxying means the browser needs none |
| `PERSISTENCE_ENABLED` | no (`true`) | history writes | |
| `RATE_LIMIT_PER_MINUTE` | no (`120`) | in-process limiter | per worker |
| `MAX_REQUEST_BYTES` | no (`32768`) | body-size middleware | |
| `LOG_LEVEL`, `LOG_JSON` | no | logging | JSON logs carry `request_id` |
| `EXPECTED_MODEL_VERSION` | no (`phase3-v1.0.0`) | startup version check | |
| `DB_POOL_PRE_PING`, `DB_CONNECT_TIMEOUT` | no | engine options | pre-ping survives DB restarts |

Not used by the backend and therefore **not** requested: `APP_ENV`, `APP_BASE_URL`,
`AUTH_ISSUER`/`AUTH_AUDIENCE`/`AUTH_JWKS_URL` (the OIDC contract in `.env.example` is aspirational;
history uses the shared `X-API-Key`), `VITE_API_BASE_URL` (deliberately empty in the production image
so requests stay same-origin), `FARE_API_*` (no live fare integration exists).

GitHub-side names required by the existing workflows:

| Name | Kind | Workflow | Purpose |
|---|---|---|---|
| `STAGING_HOST` | secret | `deploy-staging.yml` | hostname/IP of the staging server |
| `STAGING_USER` | secret | `deploy-staging.yml` | deploy user |
| `STAGING_SSH_KEY` | secret | `deploy-staging.yml` | private key, written to `~/.ssh/id_ed25519` at run time |
| `STAGING_URL` | **variable** | `deploy-staging.yml` smoke step | public base URL |
| `PRODUCTION_HOST`, `PRODUCTION_USER`, `PRODUCTION_SSH_KEY` | secrets | `deploy-production.yml` | same for production |
| `PRODUCTION_URL` | **variable** | `deploy-production.yml` | public base URL for the post-deploy smoke suite |
| `GITHUB_TOKEN` | automatic | both | push to GHCR |

Separate staging and production values are already enforced by the workflows (different secrets, and
`environment: staging` / `environment: production` gates).

## 2. Defect found and fixed: production started with no API key

Probe before the fix — production mode, `API_KEY` unset:

```
ENVIRONMENT=production API_KEY="" python -c "…TestClient(app).get('/api/v1/predictions')…"
→ history without key in production: 200
```

`require_api_key` intentionally opens access when no key is configured (fine for a local demo), and
`backend/docker-compose.yml` defaults `API_KEY: ${API_KEY:-}`. A deployment that forgot the secret
would therefore have **published every stored prediction** instead of failing. Both compose files made
this the default path, so it is a genuine deployment defect, not a theoretical one.

Fix (`backend/app/core/config.py`): a `model_validator(mode="after")` rejects empty/blank `API_KEY`
when `is_production`. After the fix:

```
ENVIRONMENT=production API_KEY="" python -c "import backend.app.main"
→ Value error, API_KEY is required when ENVIRONMENT=production: without it the prediction history
  endpoints are publicly readable. Set API_KEY to a long random value (e.g. `openssl rand -hex 32`)
  in the deployment environment.
```

Development is unaffected (`ENVIRONMENT=development`, no key → still starts), which keeps every local
workflow and test working.

## 3. Second defect: startup errors leaked the database password

Pydantic echoes the invalid input in `ValidationError`, and that input is the settings dict, which
contains `DATABASE_URL`. Startup tracebacks go straight to the platform log stream. Verified with a
sentinel password before the fix:

```
DATABASE_URL=postgresql+psycopg2://airfare:SUPERSECRETPW@… → traceback contained SUPERSECRETPW
```

Fix: `hide_input_in_errors=True` on `SettingsConfigDict`. After the fix the traceback contains
`[type=value_error]` only; a `grep -c SUPERSECRETPW` over the output returns **0**.

## 4. Fail-fast behaviour (verified)

| Situation | Behaviour | Verdict |
|---|---|---|
| Production, `API_KEY` missing | startup aborts, actionable message, no secret echoed | ✅ |
| Production, `API_KEY="   "` | startup aborts (blank treated as missing) | ✅ |
| Development, no `API_KEY` | starts; history open (documented prototype mode) | ✅ |
| `CORS_ORIGINS` as comma list / JSON list / empty | parsed correctly (Phase 7 fix, 4 tests) | ✅ |
| Compose without `POSTGRES_PASSWORD` | `required variable … is missing a value` | ✅ |
| Compose without `API_IMAGE` / `APP_DOMAIN` | `required variable … is missing a value: …` | ✅ |
| `.env.production` missing | compose `env_file … not found` (fails closed) | ✅ |

## 5. Storage and hygiene rules now enforced

- `.gitignore` gained `.env.production`, `.env.staging`, `deploy/.env.production`,
  `deploy/.env.staging`; verified with `git check-ignore -v deploy/.env.production`.
- `.dockerignore` keeps `.env`, `backend/.env`, `docs`, `reports`, `.git`, `.venv` out of build contexts.
- No secret is written into any workflow file; keys are materialised only inside the runner's
  `~/.ssh` at run time from GitHub Secrets.
- The frontend bundle is built with `VITE_API_BASE_URL=""`, so no API host or key can be baked into
  client code.
- This workspace holds a **test-only** key (`phase7-staging-key`) used by `qa/start_staging.sh` for
  the local runtime; it is not a production credential and is documented as such in the script.

## 6. What the user must do

1. Create the repository and push the branch (no credentials for that exist here).
2. Settings → Secrets and variables → Actions: add the six secrets and two variables above.
3. Create environments `staging` and `production`; require reviewers on `production`.
4. Generate the API key on the host with `openssl rand -hex 32` — do not send it through chat; write it
   to `/srv/sih26056/.env.production` (mode 600) or a GitHub secret.

Status legend for this stage: configuration contract **PASS**, secret *provisioning* **BLOCKED**
(no account access).
