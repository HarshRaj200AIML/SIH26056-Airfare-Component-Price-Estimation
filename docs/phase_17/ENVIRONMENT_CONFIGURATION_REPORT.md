# Phase 17 — Environment & Configuration Management

## Scope

Every environment variable the application actually reads, the `.env` files on disk, the templates, the
frontend's build-time variables, CORS/database/logging/API-key/notification/rate-limit configuration, and
the fail-safe behaviour when production settings are missing.

## Ground truth: variables the code reads

Taken from `backend/app/core/config.py` (`Settings`), which is the only configuration object:

| Variable | Default | Read by | Notes |
|---|---|---|---|
| `APP_NAME`, `APP_VERSION`, `API_V1_PREFIX` | set | app factory | changing the prefix moves every route |
| `ENVIRONMENT` | `development` | `is_production`, docs gate, API-key gate | `production`/`prod` are the strict values |
| `LOG_LEVEL` | `INFO` | logging | validated against DEBUG/INFO/WARNING/ERROR/CRITICAL |
| `LOG_JSON` | `false` | logging | one JSON object per line when true |
| `MODEL_DIR`, `REPORTS_DIR` | `models/phase3`, `reports/phase3` | ModelService | relative paths resolve against the repo root |
| `EXPECTED_MODEL_VERSION` | `phase3-v1.0.0` | ModelService | mismatch degrades `/health`/`/ready` |
| `EXPLANATION_CACHE_SIZE` | `256` | ExplanationService | LRU entries |
| `REFERENCE_DATASET_PATH` | unset | reference_data | absent is supported (features answer `insufficient_evidence`) |
| `DATABASE_URL` | local PostgreSQL URL | Database | SQLite for development |
| `PERSISTENCE_ENABLED` | `true` | Database, routes | false ⇒ history endpoints unavailable, `/ready` ignores DB |
| `DB_ECHO`, `DB_POOL_PRE_PING`, `DB_CONNECT_TIMEOUT` | `false`, `true`, `5` | Database | |
| `CORS_ORIGINS` | loopback list | CORSMiddleware | comma-separated **or** JSON list (NoDecode + validator) |
| `API_KEY` | unset | `require_api_key`, alert ownership | **required** in production |
| `RATE_LIMIT_PER_MINUTE` | `120` | RateLimitMiddleware | `0` disables |
| `MAX_REQUEST_BYTES` | `32768` | BodySizeLimitMiddleware | declared-body check |
| `EXPOSE_API_DOCS` | unset → hidden in production | app factory | **new in Phase 17** |
| `ALERTS_SCHEDULER_ENABLED` | `false` | lifespan poller | opt-in |
| `ALERTS_POLL_SECONDS`, `ALERTS_MAX_PER_CYCLE`, `ALERTS_MAX_FAILURES`, `ALERT_DEFAULT_COOLDOWN_MINUTES` | `900`, `50`, `5`, `360` | AlertService | bounded work per cycle |
| `ALERT_EMAIL_ENABLED`, `ALERT_EMAIL_FROM` | `false`, unset | NotificationDispatcher | no transport is invented; no SMTP host/user/password fields exist |

Frontend (build-time, public): `VITE_API_BASE_URL` only. No `VITE_*` secret exists.

Deployment-only names (not read by Python, but used by Compose): `APP_DOMAIN`, `API_IMAGE`,
`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT`, `API_PORT`.

## Files on disk

| File | State | Assessment |
|---|---|---|
| `.env` (repo root) | `ENVIRONMENT`, `DATABASE_URL` (SQLite dev), `PERSISTENCE_ENABLED` — 3 names, no secrets | correct for local |
| `backend/.env.example` | Phase 4 template, updated in Phase 17 with `EXPOSE_API_DOCS` | kept accurate |
| `deploy/.env.production.example` | production template, updated with `EXPOSE_API_DOCS=false` | kept accurate |
| `.env.example` (root) | **historical Phase 8 template** (AUTH_*, FARE_API_*, RATE_LIMIT_BACKEND, APP_ENV) | already carries a `[TEMPLATE]` banner saying several names no longer exist; left in place because it is prior-phase evidence and the rules forbid overwriting history |
| `backend/.env` | absent | not required locally |
| `.env.local.example` | local template referenced by the banner | unchanged |

### Finding: two settings sources overlap

`Settings.model_config.env_file = (".env", "backend/.env")`. Both are read, later wins. This is working
and is relied on by the deployment documentation; it is documented here rather than changed, because
merging the files would break existing local setups for no security gain.

### Finding: unknown names are silently ignored

`extra="ignore"` means a typo like `API_KEEY` does nothing. Mitigation: `preflight_production_env.py`
warns on any name that is not in the accepted set (27 settings + 2 Compose names, plus
`EXPOSE_API_DOCS` after this phase).

## Fail-safe behaviour

1. **Production without `API_KEY`** → `Settings` raises `ValueError` at startup with an actionable
   message; the container never serves open history. Test:
   `test_production_still_refuses_to_start_without_api_key`.
2. **Production docs** → hidden unless `EXPOSE_API_DOCS=true`. Tests:
   `test_production_hides_api_docs_by_default`, `test_production_can_opt_in_to_api_docs`.
3. **Bad `DATABASE_URL`** → the password never appears in the validation error
   (`hide_input_in_errors=True`).
4. **`CORS_ORIGINS` as a comma list** → accepted; the NoDecode annotation prevents a
   `SettingsError` at import time (a container crash-loop bug fixed in an earlier phase, preserved here).
5. **`REFERENCE_DATASET_PATH` missing** → supported state, not a crash.
6. **`ALERT_EMAIL_ENABLED=true` without a sender** → the dispatcher reports unconfigured and keeps alerts
   in-app; nothing is invented.

## Changes made

| File | Change |
|---|---|
| `backend/app/core/config.py` | `expose_api_docs` + `docs_enabled` |
| `backend/app/main.py` | docs URLs from `settings.docs_enabled` |
| `backend/.env.example` | documents `EXPOSE_API_DOCS` |
| `deploy/.env.production.example` | documents `EXPOSE_API_DOCS=false` |
| `deploy/scripts/preflight_production_env.py` | accepts `EXPOSE_API_DOCS` |

No variable was invented without a reader. No real credential appears in any template. No frontend secret
was introduced.

## Verification

```text
python deploy/scripts/preflight_production_env.py --env-file artifacts/phase_17/preflight_pass.env.txt
→ PASS ×11, 0 failure(s), 0 warning(s), exit 0

python deploy/scripts/preflight_production_env.py --env-file artifacts/phase_17/preflight_fail.env.txt
→ 8 FAIL + 3 WARN, exit 1
```

The failing fixture exercises: missing `API_KEY`, weak key, `ENVIRONMENT` not production, non-PostgreSQL
DSN, wildcard CORS, persistence off, absurd rate limit, oversized body limit, unknown names.

## Secret rotation procedure

1. `API_KEY`: generate with `openssl rand -hex 32`; replace the environment value; restart the API; old
   keys stop working immediately. **Alert ownership is derived from the key hash**, so alerts created
   under the old key become invisible to the new owner scope — re-own them (export/recreate) or accept the
   loss. This is the documented cost of key-as-identity.
2. `DATABASE_URL` password: rotate in PostgreSQL, update the variable, restart, confirm `/ready` 200.
3. Never rotate by editing a template; templates hold placeholders only.

## Limitations

- Nothing was configured against a real production host: there is no deployed environment, no secret
  store integration, and no verification that the platform injects these names.
- The root `.env.example` still lists obsolete names (banner explains this).
- No automated drift check between templates and `Settings` exists; the preflight script is the closest
  guard and must be run manually.

## Remaining work

Replace the root Phase 8 template with a pointer-only file in a future phase that is allowed to rewrite
prior-phase artifacts, and wire the preflight script into the CI job.
