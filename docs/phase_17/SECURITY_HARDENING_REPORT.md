# Phase 17 — API Security Hardening Report

## Scope

CORS, API-key auth, request-size limits, input validation, SQL injection, XSS, SSRF, path traversal,
file handling, error leakage, traceback exposure, sensitive logging, rate limiting, dependency
vulnerabilities, OpenAPI exposure, HTTP security headers, environment secrets and unsafe defaults —
each with the evidence actually produced on this machine.

## Baseline

API on `127.0.0.1:8011` (development, no `API_KEY` in the local `.env`), isolated probes on 8012 (auth)
and 8013 (rate limit), scanners installed in a throwaway venv
(`artifacts/phase_17/venv_audit`, project environment untouched).

## Findings and actions

### 1. OpenAPI / Swagger exposure — **fixed**

Before, `create_app` hardcoded `docs_url="/docs"`, `redoc_url="/redoc"`, `openapi_url="/openapi.json"`.
A production deployment would publish the complete route and schema inventory.

```python
# backend/app/core/config.py
expose_api_docs: bool | None = None        # None → decide from ENVIRONMENT

@property
def docs_enabled(self) -> bool:
    if self.expose_api_docs is not None:
        return self.expose_api_docs
    return not self.is_production
```

```python
# backend/app/main.py
docs_url="/docs" if docs_enabled else None
redoc_url="/redoc" if docs_enabled else None
openapi_url="/openapi.json" if docs_enabled else None
```

Development keeps Swagger (the local workflow depends on it). Production serves it only with
`EXPOSE_API_DOCS=true`. Tested by `backend/tests/test_phase17_hardening.py` (4 tests):
dev 200/200/200, production 404/404/404, production opt-in 200, production-without-key still raises.

### 2. Bandit `B324` high — **fixed**

`hashlib.sha1(...)` in `alert_service._dedup_key` → `usedforsecurity=False`. Digest unchanged; the value
was never a security control. See `BACKEND_ENGINEERING_REPORT.md`.

### 3. Bandit `B101` low — **fixed**

`assert best is not None` → explicit `RuntimeError` guard (asserts vanish under `-O`).

After the fixes the backend was re-scanned:

```text
bandit -r backend/app  →  total issues: 0   (was: 1 high (B324) + 1 low (B101))
```

*(Re-scan command and output: `artifacts/phase_17/logs/bandit_backend_after.txt`.)*

### 4. CORS — verified, correct

- `allow_credentials=False` (a wildcard-compatible, non-credentialed API; correct for key-based auth).
- Origins come from `CORS_ORIGINS`; defaults are loopback only.
- Live probe: request with `Origin: https://evil.example` → **no** `Access-Control-Allow-Origin`
  header; request with the configured origin → header present. Evidence: `smoke_phase17.txt`.
- `expose_headers=["X-Request-ID"]`, `max_age=600`, methods limited to GET/POST/PATCH/DELETE/OPTIONS.

### 5. Request-size limit — verified

`BodySizeLimitMiddleware` rejects declared bodies above `MAX_REQUEST_BYTES` (32,768) with **413** before
parsing. Live probe: a 40,158-byte body → 413 with `{limit_bytes, received_bytes}`. Evidence:
`artifacts/phase_17/oversized_response.json`.

Known gap (documented, not changed): the check uses the declared `Content-Length`. A chunked request
without that header is not pre-empted; Starlette still buffers it, but there is no hard cap. Fixing it
requires streaming inspection, which changes body handling for every route — out of scope here.

### 6. Input validation — verified

Every request schema uses `extra="forbid"`, bounded strings (`max_length`), enums for cabins/stops, and
`Field(ge=…, le=…)` on numerics. Live probe: missing `airline` → **422** in the standard envelope.

### 7. SQL injection — not present

All queries go through SQLAlchemy `select()`/ORM expressions with bound parameters; no f-string SQL and
no `text()` with interpolated user input (grep over `backend/app`). Pagination `limit`/`offset` are
typed integers with bounds.

### 8. XSS — low exposure

The API returns JSON only (`application/json`); no HTML is rendered server-side. The SPA renders values
through React, which escapes by default; no `dangerouslySetInnerHTML` in `frontend/src`. Residual risk
is a malicious string in a stored alert name being rendered — React escapes it.

### 9. SSRF — not applicable / absent

No endpoint accepts a URL. The only outbound network path is the notification dispatcher, and the email
provider is **disabled** (`ALERT_EMAIL_ENABLED=false`, no SMTP host configured). No fare provider is
connected. Nothing to harden until an outbound integration exists — at which point an allowlist is
mandatory.

### 10. Path traversal / unsafe file handling — not applicable

No upload endpoint and no user-supplied path. `MODEL_DIR`, `REPORTS_DIR` and `REFERENCE_DATASET_PATH`
are operator settings resolved against the repo root; they are not request-controlled.

### 11. Error leakage and tracebacks — verified

`register_exception_handlers` maps validation, HTTP, model-unavailable and unexpected errors onto
`{error:{code,message,details}}`; unexpected errors return a generic message with the request id.
Middleware answers its own 500 with the same envelope. Probe: unknown route → 404 JSON envelope, never
an HTML traceback. Production does not run with `--reload`; `db_echo` is false.

### 12. Security-sensitive logging — verified

Access log line: `method`, `path`, `status`, `duration_ms`, `client` — no headers, no bodies, no keys.
`X-API-Key` is never logged. `Settings` uses `hide_input_in_errors=True` so a bad `DATABASE_URL` cannot
leak its password into a startup traceback. The ownership scope is stored as a SHA-256, never the key.

### 13. Rate limiting — verified, in-process only

429 + `Retry-After`; see `RATE_LIMITING_ENGINEERING.md`. Distributed behaviour is **not** verified.

### 14. Dependency vulnerabilities — partially verifiable

| Scan | Result |
|---|---|
| `npm audit` (frontend, all deps) | `{"info":0,"low":0,"moderate":0,"high":0,"critical":0,"total":0}` |
| `npm audit` (qa) | 0 / 0 / 0 / 0 / 0 |
| `pip-audit --path .venv/Lib/site-packages` | **No known vulnerabilities found** (exit 0) |
| `pip-audit -r backend/requirements.txt` | **Could not run** — TLS interception on this host (`SSLCertVerificationError: self-signed certificate in certificate chain`) while resolving from PyPI. Not a code finding; recorded as a blocked scan. |

Details: `DEPENDENCY_AUDIT_REPORT.md`.

### 15. HTTP security headers — strategy documented, not applied

The API returns JSON and is consumed by a browser SPA, so the meaningful headers belong on the **frontend
origin** (Caddy / nginx), not on the API:

```text
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'; connect-src 'self' <api-origin>; img-src 'self' data:;
                         style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: geolocation=(), microphone=(), camera=()
```

Not added to the API itself: HSTS on a loopback HTTP dev server is meaningless and nginx/Caddy cannot be
validated here (both absent). Recorded in `FUTURE_DEPLOYMENT_READINESS.md` as a deploy-time requirement.

### 16. Environment secrets — verified

No secret in the repo: `.env` is local and untracked; examples contain placeholders only. The frontend
build reads only `VITE_API_BASE_URL` (public by design). No `VITE_*` secret, no key in `frontend/src`.

### 17. Unsafe defaults — reviewed

| Default | Assessment |
|---|---|
| `DATABASE_URL` points at local PostgreSQL | safe placeholder, overridden locally by `.env` |
| `API_KEY=None` | open in development **by design**; production refuses to boot without it |
| `ENVIRONMENT=development` | safest for a forgotten variable; production must be explicit |
| `CORS_ORIGINS` loopback-only | safe |
| `RATE_LIMIT_PER_MINUTE=120` | conservative |
| `ALERT_EMAIL_ENABLED=false` | no accidental outbound mail |
| `EXPOSE_API_DOCS=None` → hidden in production | new, fail-safe |

## Changes made

| File | Change |
|---|---|
| `backend/app/core/config.py` | `expose_api_docs`, `docs_enabled` |
| `backend/app/main.py` | documentation URLs gated |
| `backend/app/services/alert_service.py` | SHA-1 `usedforsecurity=False`; assert → guard |
| `backend/tests/test_phase17_hardening.py` | new tests |
| `backend/.env.example`, `deploy/.env.production.example`, `deploy/scripts/preflight_production_env.py` | document/accept `EXPOSE_API_DOCS` |

No security control was weakened. No header, limit or validation was removed.

## Tests executed

| Command | Result |
|---|---|
| `bandit -r backend/app` (before) | 1 high (B324), 1 low (B101) |
| `bandit -r backend/app` (after) | 0 |
| `pip-audit --path .venv/Lib/site-packages` | no known vulnerabilities |
| `npm audit` (frontend, qa) | 0 vulnerabilities |
| Live smoke: 30 routes, 413, 422, CORS, request-id | all as expected (`smoke_phase17.txt`) |
| Auth probe: no key / wrong / correct | 401 / 401 / 200 |
| Rate-limit probe: limit 3 | 200,200,200,429 |
| Full suite | 248 passed, 10 skipped, 1 failed (accepted), exit 1 |

## Limitations

- No DAST scanner (ZAP/Burp) was run; there is no authenticated multi-user surface to scan.
- No HTTPS/TLS review: no certificate, no proxy to inspect.
- `pip-audit` against `requirements.txt` was blocked by the host's TLS interception; only the installed
  environment was audited.
- Security headers are a deployment-time task that could not be verified here.
- Chunked bodies above `MAX_REQUEST_BYTES` are not pre-empted.

## Remaining work

Apply the header set at the proxy, rate-limit per key as well as per IP, and re-run `pip-audit` from a
network without TLS interception.
