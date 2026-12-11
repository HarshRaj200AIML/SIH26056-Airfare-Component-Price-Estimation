# Phase 17 — Authentication & Authorization Security

## Scope

The shared API-key architecture: validation, constant-time comparison, missing/invalid key behaviour,
production fail-closed, endpoint protection, ownership scoping of alerts and history, information
leakage, and an architecture design for real identity — without inventing accounts.

## Baseline architecture (as shipped in Phases 1–16)

```text
X-API-Key ──► require_api_key (dependency on history + alert-scoped routes)
              │  no key configured  → open  (documented prototype mode)
              │  key configured     → secrets.compare_digest(provided, settings.api_key)
              │                       mismatch/missing → 401 UnauthorizedError
              └─► AlertService.owner_key_for(key)
                    no key  → "local-single-tenant"
                    key     → sha256("alerts:" + key)[:64]   (the key itself is never stored)
```

Production gate: `Settings._require_api_key_in_production` raises at startup when
`ENVIRONMENT=production` and `API_KEY` is empty. The message tells the operator how to generate a key
(`openssl rand -hex 32`) and never echoes a value.

## Verified behaviour (isolated instance, port 8012, `API_KEY=phase17-probe-key`)

| Case | Request | Result |
|---|---|---|
| Missing key | `GET /api/v1/predictions` | **401** |
| Wrong key | `GET /api/v1/predictions` with `X-API-Key: wrong` | **401** |
| Correct key | same header with the real key | **200** |
| Production, no key | `Settings(environment="production", api_key=None)` | `ValueError: API_KEY is required…` (test) |

Evidence: `artifacts/phase_17/logs/auth_ratelimit_probe.txt`;
`backend/tests/test_phase17_hardening.py::test_production_still_refuses_to_start_without_api_key`.

Constant-time comparison is real: `secrets.compare_digest` on the raw strings, so response timing does
not reveal a key prefix.

## Findings

| # | Sev | Finding | Status |
|---|---|---|---|
| 1 | H | `/predictions` is not owner-scoped: **any** valid key reads **all** prediction history. One key is a deployment-wide password, not an identity. | Documented; per-user scoping needs real identity (design below). Mitigation available today: one deployment = one trusted team, and the key is required in production. |
| 2 | M | Alerts are scoped by a hash of the key, so rotating the key orphans existing alerts under the old owner hash. | Documented in `ENVIRONMENT_CONFIGURATION_REPORT.md` (rotation procedure includes re-owning). |
| 3 | M | With `API_KEY` empty (development), every protected route is open. | Intended for local use; production cannot start in that state. |
| 4 | L | `/docs`, `/redoc`, `/openapi.json` were public in every environment. | **Fixed**: production hides them unless `EXPOSE_API_DOCS=true`. |
| 5 | L | No `WWW-Authenticate` challenge header on 401 (it is a key, not a bearer scheme). | Left as is: adding a bearer challenge would misdescribe the scheme. |

## Changes made

Only the documentation gate (finding 4). No auth mechanism was added, replaced or simulated.

## Architecture design for real identity (future phase — not implemented)

```text
                    ┌─────────────────────────────────────────────┐
  client ──login──► │ POST /auth/login  {email, password}          │
                    │  argon2id verify → session                   │
                    │  access JWT (15 min, aud=api)                │
                    │  refresh token (opaque, hashed at rest, 30d) │
                    └──────────────┬──────────────────────────────┘
                                   │ Authorization: Bearer <jwt>
                    ┌──────────────▼──────────────────────────────┐
                    │ require_user  → claims.sub (uuid)            │
                    │  every repository call takes owner_id=sub    │
                    └──────────────┬──────────────────────────────┘
                                   │
        users(id, email, argon2_hash, created_at, disabled_at)
        sessions(id, user_id, refresh_hash, expires_at, revoked_at, ua, ip)
        prediction_history.owner_id → users.id   (backfill: NULL = legacy)
        alerts.owner_id            → users.id
        roles: viewer | analyst | admin  (policy table, checked per route)
```

Non-negotiable properties for that phase:

1. Passwords hashed with **argon2id** (or bcrypt cost ≥ 12); never SHA-2/MD5.
2. Access tokens short-lived and verified against a rotating key set; refresh tokens stored **hashed**,
   revocable per session, with reuse detection.
3. Every query filtered by `owner_id` **from the token**, never from a client-supplied field.
4. Ownership checks are enforced in the repository layer, not only in routers, so a new route cannot
   forget them.
5. `401` for unauthenticated, `403` for wrong-owner — never `404`-as-403 guessing games mixed up.
6. API keys remain as a machine-to-machine credential with scopes, rotatable per key, hashed at rest.
7. No secrets in frontend bundles; tokens in memory + `HttpOnly` refresh cookie.
8. Migration backfills legacy rows to a designated `legacy` owner instead of exposing them to everyone.

Explicitly **not** done in Phase 17: no tables, no endpoints, no stub users, no "demo login". A
half-built auth system is worse than a documented limitation.

## Tests executed

| Command | Result |
|---|---|
| `pytest backend/tests/test_phase17_hardening.py backend/tests/test_phase14_alerts.py -q` | 20 passed, exit 0 |
| Live auth probe on 8012 (no key / wrong key / correct key) | 401 / 401 / 200 |
| Full suite | 248 passed, 10 skipped, 1 failed (accepted), exit 1 |

## Limitations

- **Not multi-tenant.** No user records, no per-user isolation, no roles. Saying otherwise would be
  false.
- Key rotation is manual and orphans alerts owned by the old hash.
- Brute-force protection on the key header relies on the shared per-IP rate limiter; there is no
  per-key lockout.

## Remaining work

Build the identity layer above in a dedicated phase, with `owner_id` columns, argon2id hashing, refresh
revocation and repository-level scoping, then retire the shared key for user-facing access.
