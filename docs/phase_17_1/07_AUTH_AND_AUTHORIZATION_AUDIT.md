# 07 — Authentication and Authorization Audit

## Scope

The shared-API-key model that guards stored prediction history and derives alert ownership, plus the
public/private route split and the leak surface around it. No user-account system is introduced.

## Baseline and current behaviour

- `require_api_key` (dependency on the history router) reads `X-API-Key`, compares it with
  `secrets.compare_digest`, and raises `UnauthorizedError` → `401 UNAUTHORIZED`.
- When no `API_KEY` is configured (development), the history endpoints are open — documented.
- In production the application refuses to start without a non-blank `API_KEY`
  (`Settings._require_api_key_in_production`), so an unconfigured deployment cannot silently publish
  history.
- Alert ownership is `owner_key_for(api_key)` = `sha256("alerts:" + key)[:64]`; with no key it is the
  constant `LOCAL_OWNER`. The key itself is never stored.
- Re-verified probes (Phase 17, isolated ports): no key → 401, wrong key → 401, correct key → 200.

## Work performed

1. Read the dependency, the configuration validator, the alert ownership helper and the route
   wiring; confirmed which routers are protected (`history`, `alerts`, `notifications`) and which are
   intentionally public (health, catalog, prediction, advice, calendar, routes, anomaly, eco, model-info).
2. Confirmed constant-time comparison and that a blank/whitespace header cannot pass.
3. Added six focused tests (`backend/tests/test_phase17_1_auth.py`) instead of changing behaviour:
   blank and whitespace keys, case-insensitive header name with exact value, upper-cased value
   rejected, key absent from the 401 body, public endpoints unaffected, ownership scope derived and
   stable, and a request id present even on a 401.
4. Verified no secret is written to logs: the middleware logs method, path, status, duration and
   client address only; the request body and headers are never logged, and settings use
   `hide_input_in_errors=True` so a validation error cannot echo `DATABASE_URL`/`API_KEY`.

## Files modified

- `backend/tests/test_phase17_1_auth.py` (new). No production code change: the behaviour audited was
  correct; it simply was not pinned by tests.

## Tests executed

`pytest backend/tests/test_phase17_1_auth.py -q` → **6 passed**, exit 0. Whole backend suite → 274
passed, 10 skipped, 1 accepted failure.

## Exact results

| Requirement | Result |
|---|---|
| Missing key → 401 | Verified (`test_blank_and_whitespace_keys_are_rejected`, Phase 17 probe) |
| Empty key header → 401 | Verified: `""`, `"   "` and `" <correct key>"` all 401 |
| Wrong key → 401 | Verified |
| Correct key → 200 | Verified, including header name in any case (`x-api-key`) |
| Value is case-sensitive | Verified: `KEY.upper()` → 401 |
| Constant-time comparison | Verified by inspection: `secrets.compare_digest` |
| Production startup validation | Verified (`test_config_env.py`, unchanged) — missing/blank key raises |
| Public routes unaffected | Verified `/health` 200 without a key |
| Key never echoed | Verified: 401 body does not contain the key; `hide_input_in_errors=True` |
| Ownership scope | Verified: stable 64-char SHA-256 prefix, different per key, never the key, `LOCAL_OWNER` when unset |
| Request id on rejected requests | Verified: `X-Request-ID` present on 401 and echoed when supplied |

## Security posture — stated plainly

This is a **single-tenant, shared-key** design.

- Any holder of the key can read every stored prediction, every alert and every notification. There
  is no per-user segmentation, no tenancy, no row-level authorisation and no audit trail of who read
  what.
- The key is a bearer secret in a header; it is not rotated automatically, not expirable, and not
  per-device. Compromise means full read access to stored history until the operator rotates the
  environment variable and restarts.
- Alert ownership is a *scope label*, not an authorisation boundary: the scope is derived from the
  same key for all callers.

No claim of multi-tenant security is made.

## Evidence

- `backend/tests/test_phase17_1_auth.py`
- `backend/app/core/middleware.py` (`require_api_key`), `backend/app/core/config.py`
  (`_require_api_key_in_production`), `backend/app/services/alert_service.py` (`owner_key_for`)
- `artifacts/phase_17_1/logs/pytest_backend.txt`

## Limitations

- No real reverse-proxy auth test and no TLS termination were exercised (no proxy available).
- No rate limit specific to failed authentication attempts: an attacker can brute-force the header at
  the general per-IP limit (120/min by default) without lockout. Documented gap.
- No key rotation procedure beyond "change the env var and restart"; in-flight clients fail with 401.

## Remaining work

Introduce per-identity keys with scopes and a rotation overlap window, add per-key quotas and failed-auth
throttling, and record an audit log of history reads.
