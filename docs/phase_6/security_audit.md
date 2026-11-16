# Phase 6 — Security Audit

Date: 2026-11-15. Scope: the API, the frontend, and the repository/infrastructure as they exist in
this tree. Static analysis and configuration review were executed here; no destructive testing was
performed against any external system.

Tool evidence: `docs/phase_6/evidence/{ruff.txt,bandit.txt,bandit.json,pip_audit.txt,pip_audit.json,npm_audit.txt,npm_audit.json,secret_scan.txt,docker.txt}`.

## 1. Summary

| Tool | Scope | Result |
|---|---|---|
| ruff | `backend/`, `qa/` | **clean** (2 findings fixed during Phase 6) |
| bandit | `backend/` (tests excluded) | **34 files, 0 issues** |
| pip-audit | `requirements.txt` | 3 packages / 8 advisories — **1 runtime, 2 dev-only** (see F1–F3) |
| npm audit | `frontend/` | **0 vulnerabilities** |
| secret grep | repo (excluding `node_modules`, docs) | **0 findings** |
| tracked `.env` files | git index | **none**; `.env.example` contains placeholders only |
| container user | `backend/Dockerfile` | `USER airfare` (uid 10001), non-root ✅ |

## 2. Findings

### F1 — `pyarrow` 21.0.0 use-after-free (PYSEC-2026-113) — **MEDIUM**

- **Description:** Apache Arrow C++ before 23.0.1 has a use-after-free vulnerability.
- **Evidence:** `pip-audit -r requirements.txt`; `requirements.txt` pins `pyarrow>=15,<22`.
- **Impact:** Phase 2 data pipeline only. **The API never imports pyarrow** (`rg pyarrow backend/` →
  no match), so the served application is not exposed. The risk is to offline/batch data processing
  on untrusted Parquet input.
- **Reproduction:** `./.venv/bin/pip-audit -r requirements.txt`
- **Remediation:** raise the pin to `pyarrow>=23.0.1,<24` in a dedicated dependency PR and re-run the
  Phase 2 gates (pandas/parquet compatibility must be re-verified; this is a major version jump).
- **Status:** **Accepted for staging, must be fixed before production.** Not upgraded here because
  the brief forbids blind dependency upgrades and the advisory does not affect the running service.

### F2 — `pytest` 8.4.2 `/tmp` directory advisory (PYSEC-2026-1845) — **LOW**

- Dev/test only, never installed in the API image (`backend/requirements.txt` is the image's list).
- **Remediation:** move to pytest 9 when the Phase 2/3 suite is validated against it.
- **Status:** Accepted (test tooling, not deployed).

### F3 — `black` advisories (PYSEC-2026-2120/2121, CVE-2026-114134) — **LOW / INFORMATIONAL**

- Formatter only; affects a local cache path and a bundled GitHub Action, neither used by the
  deployed service. **Remediation:** bump black when convenient. **Status:** Accepted.

### F4 — Shared API key, no user identity — **HIGH (by design limitation)**

- **Description:** `/api/v1/predictions` is protected by a single shared `API_KEY` (optional). Any
  holder sees every prediction ever stored; there is no per-user ownership or authorization boundary.
- **Evidence:** `backend/app/core/config.py` (`api_key`), `dependencies` on the history router;
  verified behaviour on :8012 (401 without key, 200 with it).
- **Impact:** history data leakage between users of a multi-tenant deployment.
- **Reproduction:** start with `API_KEY=k`, then `curl -H 'X-API-Key: k' /api/v1/predictions`.
- **Remediation:** add authentication (OIDC/session), scope rows by `user_id`, enforce ownership on
  `GET /predictions/{id}`, and keep the shared key only for machine clients.
- **Status:** **Open, documented in the UI** ("Single-tenant prototype" alert on the history page).

### F5 — In-process rate limiting — **MEDIUM**

- **Description:** `RATE_LIMIT_PER_MINUTE` uses an in-memory counter per worker process.
- **Evidence:** verified 429 + `Retry-After` on :8011; resets on restart; multiplies with workers.
- **Impact:** a determined client can exceed the intended budget across restarts/workers; no global
  fairness.
- **Remediation:** Redis (or gateway) token bucket before any multi-worker deployment.
- **Status:** Accepted for single-instance staging; documented in `known_limitations.md`.

### F6 — Error envelope could disclose internal detail if unhandled — **LOW (mitigated)**

- All 41 contract checks confirm no stack traces, SQL, file paths or DSNs in responses, including
  database-down and model-down modes. Unhandled-exception handler returns a generic 500 with a
  request id. **Status:** verified, no action.

### F7 — Frontend stores the API key in `localStorage` — **LOW (accepted)**

- **Description:** the shared key lives in `localStorage.sih26056.apiKey`.
- **Impact:** readable by any script on the origin (XSS would exfiltrate it). No server-side cookies
  or tokens are used, so there is no session-fixation surface.
- **Mitigations present:** the app renders no user-supplied HTML (`dangerouslySetInnerHTML` absent),
  React escapes all values, CSP is not configured (see F8).
- **Status:** Accepted for a shared prototype key; revisit with real per-user auth (httpOnly cookies).

### F8 — No Content-Security-Policy / security headers at the app layer — **MEDIUM**

- **Description:** FastAPI sets CORS but no CSP, `X-Content-Type-Options`, `Referrer-Policy` or HSTS.
- **Impact:** defence-in-depth gap; HSTS is meaningless without TLS termination (not yet deployed).
- **Remediation:** set headers at the reverse proxy (nginx/Cloudflare) or add a middleware; add CSP
  once the font/image origins are fixed.
- **Status:** Open — recommended for Phase 7 alongside TLS.

### F9 — Model artifacts are trusted inputs — **INFORMATIONAL**

- joblib loading executes pickle bytecode; artifacts are loaded from a local read-only directory and
  pinned by `EXPECTED_MODEL_VERSION`, but there is no signature verification. Supply-chain risk if
  artifacts are ever fetched from a remote store.

### F10 — `POSTGRES_PASSWORD` required, no default — **POSITIVE**

- `docker-compose.yml` uses `${POSTGRES_PASSWORD:?…}`; `docker compose config` fails when it is
  unset. No credential is committed anywhere.

## 3. Verified controls

| Control | Result |
|---|---|
| Request size limit | body above `MAX_REQUEST_BYTES` → **413**, no partial write |
| Input validation | 18 negative cases rejected with structured errors (see `api_integration_report.md`) |
| SQL injection | all queries go through SQLAlchemy Core/ORM with bound parameters; no string-built SQL found by review; hostile strings in city/airline fields are rejected by the allowlist before touching the DB |
| CORS | allowlist only; foreign origin gets no ACAO header |
| API key comparison | constant-time comparison used; key never logged (log review of startup + request lines) |
| Error disclosure | no stack traces/DSNs in any response, including degraded modes |
| Frontend XSS | no `dangerouslySetInnerHTML`, no `eval`, no `innerHTML` writes; all API strings rendered as text |
| Secrets | no secret in source, no `.env` tracked, `.gitignore` covers `.env*`, `*.db` |
| Debug mode | none; `LOG_LEVEL` validated against an allowlist, `ENVIRONMENT` defaults to production in the image |
| Container | non-root user 10001, model dir read-only at runtime, no secrets baked into layers |

## 4. Prioritised conclusion

- **CRITICAL:** none open (the Alembic commit bug found in this phase was not a security issue but had
  the same "silently broken in production" character; it is fixed).
- **HIGH:** F4 (shared-history authorization) — must be closed before production.
- **MEDIUM:** F1 (pyarrow, non-runtime), F5 (rate limiter), F8 (security headers).
- **LOW:** F2, F3, F7, F9.

No finding was resolved by weakening a control; the two code fixes made in this phase (error-shape
normalisation, runtime response guards) removed crash surfaces rather than hiding them.
