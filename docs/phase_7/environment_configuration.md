# Phase 7 — Environment & Secrets Configuration

All names below are the **actual** names read by the implementation
(`backend/app/core/config.py`, `frontend/src/lib/api/client.ts`, `backend/docker-compose.yml`).

## 1. Backend variables

| Variable | Default in code | Production guidance | Secret? |
|---|---|---|---|
| `ENVIRONMENT` | `development` | `production` | no |
| `LOG_LEVEL` | `INFO` | `INFO` (allowlist: DEBUG/INFO/WARNING/ERROR/CRITICAL) | no |
| `LOG_JSON` | `false` | `true` on any hosted runtime | no |
| `APP_VERSION` | `1.0.0` | release tag | no |
| `MODEL_DIR` | `models/phase3` | absolute path inside the image (`/app/models/phase3`) | no |
| `REPORTS_DIR` | `reports/phase3` | may be omitted in production | no |
| `EXPECTED_MODEL_VERSION` | `phase3-v1.0.0` | **pin per environment**; startup fails readiness on mismatch | no |
| `EXPLANATION_CACHE_SIZE` | `256` | 128–512 per worker | no |
| `DATABASE_URL` | `postgresql+psycopg2://airfare:airfare@localhost:5432/airfare` | managed Postgres URL with TLS (`?sslmode=require`) | **yes** |
| `PERSISTENCE_ENABLED` | `true` | `true`; `false` only for stateless demos | no |
| `DB_ECHO` | `false` | `false` (never log SQL in production) | no |
| `DB_CONNECT_TIMEOUT` | `5` | 5–10 | no |
| `CORS_ORIGINS` | localhost origins | comma-separated exact origins, e.g. `https://app.example.com` | no |
| `API_KEY` | unset | 32+ random chars from the secret store (enables history auth) | **yes** |
| `RATE_LIMIT_PER_MINUTE` | `120` | 60–300; remember it is per worker | no |
| `MAX_REQUEST_BYTES` | `32768` | 32768 (the real payload is < 1 KB) | no |
| `POSTGRES_USER/PASSWORD/DB/PORT`, `API_PORT` | compose-only | used to compose `DATABASE_URL` inside Compose | **password yes** |

## 2. Frontend variables

| Variable | Build/runtime | Notes |
|---|---|---|
| `VITE_API_BASE_URL` | **build time** (baked into the bundle) | empty = same-origin (recommended); absolute URL for split origins |
| `VITE_API_PROXY_TARGET` | dev/preview only | where `/api`, `/health`, `/ready`, `/openapi.json` are proxied |
| `__VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS` | dev/preview only | comma-separated tunnel/preview hostnames |

> Anything prefixed `VITE_` is **public**. Never put a key, token or database URL in a `VITE_` variable.

## 3. Files and what must never be committed

| File | Purpose | Git state |
|---|---|---|
| `backend/.env.example` | documented placeholders (checked) | committed |
| `.env.example` (root) | pipeline paths/vars for Phases 2–3 | committed |
| `frontend/.env.example` | `VITE_API_BASE_URL` documentation | committed |
| `backend/.env`, `.env`, `frontend/.env`, `*.pem`, `*.key` | real secrets | **ignored, never committed** |

Verified: `git ls-files | grep -E '(^|/)\.env$|\.pem$|\.key$'` → none; secret grep across the tracked
tree → 0 findings.

## 4. Staging checklist

- [ ] `ENVIRONMENT=production`, `LOG_JSON=true`, `LOG_LEVEL=INFO`
- [ ] `DATABASE_URL` points at the staging Postgres, least-privilege role, `sslmode=require` if remote
- [ ] `alembic upgrade head` executed and `prediction_history` asserted
- [ ] `API_KEY` set (random, ≥32 chars) and stored in the platform secret manager
- [ ] `CORS_ORIGINS` = the staging frontend origin **only**
- [ ] `DATABASE_URL`, `API_KEY` injected from secrets, never in the build log
- [ ] `/ready` returns 200 from outside the host

## 5. Production checklist

- [ ] Everything in the staging list, plus:
- [ ] Managed Postgres with automated backups + PITR (see `backup_recovery_plan.md`)
- [ ] 2+ workers on ≥2 vCPU (model costs ~350 MiB RSS **per worker**)
- [ ] Edge TLS + HSTS + CSP + `X-Content-Type-Options` + `Referrer-Policy`
- [ ] External rate limiting (Redis/edge) before running more than one worker/replica
- [ ] `EXPECTED_MODEL_VERSION` pinned to the released artefact
- [ ] Uptime + error-rate + latency alerts wired to a real destination
- [ ] Rollback: previous image digest retained and a tested `alembic downgrade` path

## 6. Rotation

| Secret | Rotation | Impact |
|---|---|---|
| `API_KEY` | every 90 days or on team change | clients holding the old key get 401 on history; predictions unaffected |
| `DATABASE_URL` password | every 90 days or on incident | requires DB password change + app restart; no downtime with a rolling restart |
| Model artefact | on each release, with version bump | `EXPECTED_MODEL_VERSION` must change in the same release |

Rotation procedure: create the new value in the secret store → deploy a new revision that reads it →
verify `/ready` and one authenticated `/predictions` request → revoke the old value → confirm 401 with
the old key.

## 7. Secret-exposure response

1. **Revoke first** (platform secret store) — do not wait for cleanup.
2. Rotate the affected values (§6) and redeploy.
3. If the `API_KEY` leaked: history is readable by anyone with it until rotation; state this plainly to
   the team. No user identity is attached, so no per-user scoping exists today.
4. Audit: search logs for the leaked value (it should never appear — request logs contain method, path,
   status, duration, client IP and `request_id`, never headers or bodies), then search the repository
   history: `git log -S'<value>' --all`.
5. If it reached a public bundle, treat it as public permanently and rotate regardless of cleanup.
6. Record the incident, the timeline and the fix in the Phase 8 risk log.

## 8. Known configuration limitations

- No secret manager is provisioned in this environment; the staging script takes the API key from an
  environment variable with a **test-only default** and documents that.
- In-process rate limiting is not a distributed control.
- `API_KEY` protects history but does not identify users (single shared namespace).
