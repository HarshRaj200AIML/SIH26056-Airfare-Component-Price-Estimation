# Phase 4 — Security Report

**Scope:** the Phase 4 FastAPI backend. Threat model is a **public-but-single-tenant prototype**: one
organisation, no user accounts, no payments, no stored personal data.

Honest summary: the transport-level and injection controls are implemented and tested. Authentication
and authorisation are **not** implemented (documented limitation, not an oversight) and several
production hardening steps remain before this is internet-facing.

---

## 1. Implemented controls

| Control | Implementation | Verified by |
|---|---|---|
| Input validation | Pydantic v2 models with `extra="forbid"`, bounded strings/numbers, cross-field rules; model-level support ranges enforced by `FarePredictor` | 35 validation tests |
| SQL injection | SQLAlchemy ORM only, parameterised statements; no f-strings, no `text()` with interpolation | `test_sql_injection_attempt_is_a_validation_error` (payload `IndiGo'; DROP TABLE …` → 422, table intact) |
| Secrets handling | Environment variables / `.env` only; `.env.example` contains placeholders; no credentials in `Dockerfile`, `docker-compose.yml`, `alembic.ini` or code | `docker compose config` has no literal credentials; repo scan below |
| CORS | Explicit origin allowlist from `CORS_ORIGINS`, methods `GET/POST/OPTIONS`, headers `Content-Type/X-API-Key/X-Request-ID`, `allow_credentials=False` | `test_cors_allows_configured_origin`, `test_cors_rejects_unknown_origin` |
| Request size limit | `BodySizeLimitMiddleware`, 32 KiB default, 413 before parsing | `test_oversized_body_is_rejected` |
| Rate limiting | Sliding window per client IP on `/api/v1/predict*`, 120/min default, 429 + `Retry-After` | `test_rate_limit_returns_429`, plus an **accidental live proof**: a 200-request benchmark was throttled by the running server |
| API key on history | `X-API-Key` compared against `API_KEY` when set; 401 otherwise | `test_api_key_is_enforced_when_configured`, `test_api_key_never_echoed_in_errors` |
| Error hygiene | One error envelope; generic 500 body; tracebacks only in server logs | `test_500_errors_do_not_leak_tracebacks`, `test_validation_errors_do_not_leak_internals` |
| Path/secret leakage | `/model-info` excludes filesystem paths and DSNs | `test_model_info_has_no_paths_or_secrets` |
| Container hardening | Non-root user (uid 10001), read-only model artefacts, no build toolchain, healthcheck | `Dockerfile` (image not built here — see §6) |
| Logging hygiene | Request id + method/path/status/duration/client only; no bodies at INFO, no headers, no keys | `backend/app/core/logging.py`, `middleware.py` |
| Dependency pinning | `requirements.lock.txt` (56 pins) + `backend/requirements.txt` with ranges | verified against the venv |
| Static analysis | ruff (E,F,I,UP,B,RUF) and black clean over `backend/` | `ruff check backend` → *All checks passed*; `black --check backend` → *43 files unchanged* |

### Secret scan

`grep -RInE "(password|secret|api[_-]?key)\s*=\s*['\"][^'\"]+" backend/` returns only:
`.env.example` placeholders (`CHANGE_ME`), the `api_key` field definition on `Settings`, and test
fixtures using obviously fake values (`test-key-value`, `super-secret-key`). No real credential exists in
the repository.

## 2. Authentication and authorisation — current state

| Aspect | Status |
|---|---|
| Public endpoints (`/`, `/health`, `/ready`, `/predict`, `/explain`, catalogs, `/model-info`) | **Unauthenticated by design.** They expose no private data and must be cheap to call. |
| History endpoints | Optional shared key (`API_KEY`). If unset, access is open — appropriate only behind a trusted network. |
| User accounts / per-user ownership | **Not implemented.** Every caller shares one namespace. |
| Row-level access control | **Not implemented** — no `user_id` column exists. |
| Least privilege for the DB user | Documented in `DEPLOYMENT_GUIDE.md` (dedicated role with only `SELECT/INSERT` on `prediction_history`) — not provisioned here. |

**Why this is acceptable for Phase 4 and not for Phase 5:** the endpoint set serves a public model, and
the only private data is a coarse prediction log. The moment real users exist, history must be scoped by
`user.sub` (or equivalent) in every query, and prediction writes must record the owner. That work is
listed as a Phase 5 blocker, not a nice-to-have.

## 3. Threat table

| Threat | Impact | Current mitigation | Residual risk |
|---|---|---|---|
| Crafted inputs / injection | High | Strict schemas, ORM parameterisation, model-level allowlists | Low |
| Scraping / enumeration of the API | Medium | Rate limit 120/min per IP; bounded payloads | Medium — per-process counter, no shared store, no CAPTCHA |
| Historical data exposure | Medium | Optional shared key; no PII stored | **Medium–High** if `API_KEY` is left empty |
| DoS via large/expensive bodies | Medium | 32 KiB body cap; `/explain` cached | Low–Medium — `/explain` cold is ~275 ms, ~5× costlier than predict |
| Model extraction | Low–Medium | Rate limit only | Medium (inherent to any public prediction API) |
| Secret leakage via logs/errors | High | No bodies/secrets logged; generic 500s | Low |
| Container escape / privilege | High | Non-root user, slim base image | Low (image unverified here) |
| Dependency compromise | Medium | Pinned lockfile, narrow ranges | Medium (no CVE scanning configured) |
| TLS interception | High | **None at the app layer** | High unless terminated by a proxy |

## 4. Rate limiting — the honest caveat

The limiter is an in-process sliding window keyed by client IP. Consequences:

* with **N uvicorn workers** the effective limit is N × `RATE_LIMIT_PER_MINUTE`;
* behind a proxy/load balancer every request may share the proxy's IP unless `X-Forwarded-For` is
  trusted — and this implementation deliberately does **not** trust that header (spoofable);
* state resets on restart.

A shared store (Redis) or an ingress-level limiter is required for multi-instance deployment.

## 5. Production hardening checklist (not yet done)

1. TLS termination and HSTS at a reverse proxy (nginx/Caddy/ALB).
2. `API_KEY` set, ideally replaced by per-client keys or OIDC for real users.
3. Restrict `/docs` and `/redoc` (or the whole API) to an internal network in production.
4. Add `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy` and a CSP at the proxy.
5. Move rate-limit state to a shared store; trust `X-Forwarded-For` only from known proxies.
6. Dependency CVE scanning (pip-audit) in CI.
7. Database role with `SELECT/INSERT` only; no DDL rights for the runtime user.
8. Retention policy and a scheduled purge for `prediction_history`.
9. Structured audit of rejected inputs by error code (already logged) wired to alerting.

## 6. What could not be verified in this environment

* **Container build/run** — no Docker daemon. The Dockerfile and compose file were validated
  syntactically (`docker compose config` parsed 73 lines) but never built or started. Non-root execution,
  healthcheck behaviour and read-only artefacts inside the image are therefore **untested**.
* **PostgreSQL access control** — no server available.
* **TLS / proxy configuration** — out of scope for the app layer.
* **Load behaviour under attack** — only normal-load benchmarks were run (see `PHASE4_FINAL_REPORT.md`).

## 7. Reporting

Security issues in this prototype should be raised as repository issues. No secret should ever be pasted
into a ticket, chat or commit; rotate anything that leaks and treat it as compromised.
