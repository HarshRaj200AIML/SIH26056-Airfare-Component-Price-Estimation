# Security and multi-tenant readiness (Phase F)

Date: 2026-11-24. Verification was by **code inspection and live probing of the running service**
(`127.0.0.1:8011`), not by fuzzing or an external scanner. No penetration test was performed and none is
claimed.

## 1. Controls verified in code

| Control | Implementation | Verified |
| --- | --- | --- |
| API-key check on private endpoints | `require_api_key` dependency on `/predictions*`, `/alerts*`, `/notifications*`; `secrets.compare_digest` (constant time) | yes, `backend/app/core/middleware.py:136` |
| Fail-closed in production | `Settings` validator refuses to boot when `ENVIRONMENT=production` and `API_KEY` is blank, because the same key opens history | yes, `backend/app/core/config.py:105` |
| Request body limit | `BodySizeLimitMiddleware`, declared `Content-Length` > `MAX_REQUEST_BYTES` (32,768) → 413 before parsing | yes |
| Rate limiting | sliding 60 s window per client IP on predict / advice / fare-calendar / routes/optimize / anomalies/detect / eco estimate+compare; 429 + `Retry-After` | yes, in-process only (see §4) |
| CORS | explicit origin list from `CORS_ORIGINS`, `allow_credentials=False`, methods/headers allow-listed, `X-Request-ID` exposed | yes, `backend/app/main.py:217` |
| Error shape | typed `AppError` subclasses → `{status, code, message, details, request_id}`; unexpected exceptions → generic 500 body, traceback only in logs | yes |
| Secrets in artifacts | `model-info` never returns file paths or secret values; `.env` gitignored; owner scope is `sha256("alerts:"+key)[:64]`, never the key itself | yes, `alert_service.owner_key_for` |
| SQL injection | all queries through SQLAlchemy Core/ORM with bound parameters, no string-built SQL | yes (grep for `text(`/f-string SQL found none in services) |
| Log hygiene | structured logs carry request id, path, status, client; no body logging; `log_json` default off | yes |

Live probe results: unknown route → 404 JSON with `request_id`; malformed prediction payload → 422 with
field-level detail and no stack trace; `/api/v1/predictions` while `API_KEY` is empty in dev → 200 (open
by design, documented); oversized declared body → 413.

## 2. Findings

| # | Severity | Finding | Status |
| --- | --- | --- | --- |
| F1 | High (deployment) | Development configuration has **no API key**, so prediction history and alert management are open to any caller. Safe only on loopback. | Mitigated by the production boot guard; still requires the operator to set `API_KEY`. Documented. |
| F2 | Medium | **No user accounts / authentication.** A single shared key defines one "owner". Any key holder sees and can delete every alert under that key; history is global. This is single-tenant by construction, not multi-tenant. | Accepted limitation. Real tenant isolation needs an identity provider and per-row `user_id` — out of scope for a stabilization cycle. |
| F3 | Medium | **Rate limiting is in-process.** With N uvicorn workers the effective limit is N × 120/min; restart clears state; no cross-host coordination. Redis is not installed, so a shared store could not be verified. | Documented. `RateLimitMiddleware` docstring states the multiplicity. |
| F4 | Low | The app itself emits no `Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options` or CSP. The production edge config `deploy/Caddyfile` sets all of them plus a same-origin CSP, but **that path could not be executed here** (no Docker, no TLS, no host). | Documented; edge config exists but is unverified in this environment. |
| F5 | Low | `/docs`, `/redoc`, `/openapi.json` are public. They contain no secrets, but they do advertise the schema. | Acceptable for a demo; an operator may disable them. |
| F6 | Low | Request-size limit trusts the declared `Content-Length`; a chunked body without that header is not size-checked before parsing. | Documented; FastAPI still bounds practical payload size through pydantic validation. |
| F7 | Info | `psycopg2-binary` 2.9.13 and `pandas` 2.3.3 are pinned; no `pip-audit`/`bandit` available in this venv, so **no CVE scan was run this cycle**. Last recorded bandit evidence is `docs/phase_6/evidence/bandit.json` (0 high, 0 medium at that time). | Not re-verified — reported as a limitation. |

## 3. Multi-tenant statement (explicit)

This build is **not multi-tenant**. There is no login, no session, no per-user row ownership and no
authorization beyond "knows the shared API key". Consequently:

* Prediction history is one global list.
* Alerts and notifications are scoped to a hash of the presented API key, which behaves like a single
  workspace, not a user.
* Any future per-user feature requires an identity layer and ownership columns in every table; that is
  a product change, not a hardening patch.

## 4. What an operator must do before exposing this publicly

1. `ENVIRONMENT=production` (this alone refuses a blank key) **and** a long random `API_KEY`.
2. `CORS_ORIGINS` restricted to the real frontend origin.
3. TLS + security headers at the reverse proxy.
4. A shared rate-limit store (Redis) if more than one worker runs.
5. Send logs to an external sink; keep `LOG_JSON=true`.
6. Do not publish `/docs` if the schema should not be discoverable.

None of these can be verified in this environment: no PostgreSQL, no Redis, no proxy, no TLS, no
production host.

## 5. Not done, by design

No dependency upgrade, no authentication feature, no new middleware, no scanner install. The objective
was to verify and document the security posture without changing behaviour that the 244 backend tests
and 64 frontend tests already cover.
