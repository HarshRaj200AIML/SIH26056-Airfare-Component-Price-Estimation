# Phase 22 — 06 Phase 17 / 17.1 / 17.2 Verification

## Phase 17 — Hardening baseline

| Requirement | Evidence in this run | Status |
|---|---|---|
| API documentation security gate | `Settings(environment="production", api_key="x").docs_enabled == False`; `expose_api_docs=True` re-enables only by explicit opt-in | pass |
| Trusted proxy validation | `trusted_proxy_ips` parsed and validated at boot; wildcard rejected; 11 proxy tests passed | pass |
| Rate limiter behaviour | in-process per-IP limiter on all expensive prefixes; 429s observed on an over-limit run and the limiting suite passes | pass |
| Backup safeguards | `docs/phase_17/BACKUP_RECOVERY_GUIDE.md` present; no destructive operation executed here | documented |
| Deployment configuration consistency | `deploy/` templates present; production needs `API_KEY` (boot refused without it, verified) | pass |
| Authentication behaviour | 6 auth tests passed; missing key → 401 on protected bulk paths | pass |
| Security regression tests | `test_phase17_hardening.py` 4 passed | pass |

CORS was probed live: a foreign `Origin: https://evil.example` receives **no**
`Access-Control-Allow-Origin`; the configured `http://localhost:5173` receives the echoed origin.

## Phase 17.1 — Verifications and remediation

Sub-suites re-run in Phase 22: auth **6 passed**, proxy trust **11 passed**, deployment config
**9 passed** — exit 0 each. The documented outcomes hold:

- Proxy trust is strict (no wildcard, header ignored when no proxy is configured).
- Production startup fails closed on a missing API key.
- API docs are hidden in production by default.
- PostgreSQL remains unverified (see 17.2 below).
- Redis is **not** implemented; the rate limiter is in-process only.

## Phase 17.2 — PostgreSQL drill

Phase 17.2 reports a PostgreSQL backup/restore drill in a prior environment. **It was not
re-executable here**: no PostgreSQL server is available and `TEST_POSTGRES_URL` is unset, so all 10
database-integration tests skip with a message naming that cause.

Reported honestly as: configuration verified, execution unverified in this environment. Nothing in
this phase claims a live PostgreSQL result.

## Consolidated security posture (unchanged by Phase 22)

- No secret is returned by any endpoint; `/model-info` is asserted leak-free for
  `/workspace`, `models/phase3`, `postgresql://`, `password` and `secret`.
- Startup validation errors hide input values (`hide_input_in_errors=True`).
- Upload paths are extension- and size-bounded; spreadsheet exports escape formula prefixes.
- No new dependency was added and no audit finding was suppressed.
