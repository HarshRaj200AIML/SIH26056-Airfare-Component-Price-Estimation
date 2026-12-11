# Phase 22 — 14 Security Audit

## Scanners (exact commands and results)

| Tool | Command | Findings | Exit |
|---|---|---|---|
| Bandit | `./.venv/Scripts/python.exe -m bandit -r backend/app -f json -o artifacts/phase_22/logs/bandit.json` | **0** (11,382 LOC; 0 high/medium/low) | 0 |
| pip-audit (runtime) | `python -m pip_audit -r backend/requirements.txt` | **0 known vulnerabilities** | 0 |
| pip-audit (lockfile) | `python -m pip_audit -r requirements.lock.txt` | **4 advisories, all in `black` 25.12.0** | 1 |
| npm audit (production) | `cd frontend && npm audit --omit=dev` | **0 vulnerabilities** | 0 |

The lockfile advisories are `PYSEC-2026-2120`, `PYSEC-2026-2121` (twice) and `CVE-2026-114134` for
`black`, a formatting tool that is not part of the runtime or the served image. They were **not**
suppressed, reclassified or fixed. Upgrading `black` is a broad dev-tool change and was not
authorized in this phase, so it is reported as an outstanding non-critical advisory. This differs from
the Phase 21 note that named pyarrow and pytest: those packages are not present with vulnerabilities
under the current resolution, while `black` is. The current measurement is authoritative for Phase 22.

## Manual checks

| Area | Check | Result |
|---|---|---|
| API keys | No key in source, frontend, logs or responses; production requires `API_KEY` | pass |
| Authentication | Missing key → 401 on protected bulk/history paths (6 auth tests) | pass |
| Authorization | Alerts and batch jobs are owner-scoped; no cross-owner read path found | pass |
| Secret exposure | `/model-info` scanned live for `/workspace`, `models/phase3`, `postgresql://`, `password`, `secret` | pass |
| Env usage | Frontend uses only `VITE_API_BASE_URL`; backend values hidden on validation errors | pass |
| CORS | Foreign origin receives no ACAO header; configured origins echoed; `allow_credentials=false` | pass |
| Trusted proxy | Validated networks only, wildcard rejected; header ignored with no proxy configured | pass |
| Rate limiting | In-process per-IP on all expensive prefixes; no distributed claim | pass (single process) |
| File upload | Extension allow-list, 5 MiB cap, row/column/cell caps, re-validation after parse | pass |
| CSV/XLSX injection | Formula prefixes escaped on export (Phase 18 suite) | pass |
| Path traversal | Uploads are never written to disk by path; no user-controlled filesystem path | pass |
| Input validation | `extra="forbid"`, bounded numerics, enum checks; 422 verified live | pass |
| Exception leakage | Central handler returns code/message only; no traceback in responses | pass |
| Sensitive logging | Request logs include method/path/status/request-id; no body or credential logging | pass |
| Dependency drift | No dependency added or changed in Phase 22 | pass |
| Frontend build | No secret literals; a test asserts the env object has no API key | pass |

## Defect fixed (security/contract)

`/api/v1/model-info` silently dropped the documented weak-segment disclosure when
`reports/phase3/error_by_route.csv` was absent. This is a transparency/contract defect rather than a
vulnerability, but it made the API fail its own regression test. The fix adds an evidence-backed
fallback (`docs/phase3/EXPLAINABILITY_REPORT.md`) and changes nothing else.

## Residual risk

- The rate limiter is per-process; a multi-worker deployment would multiply the effective limit.
  Redis is not implemented. Documented.
- PostgreSQL row-level security is not used; authorization is application-level and per-owner key.
- No WAF/TLS/reverse-proxy hardening was exercised (services unavailable).

No critical or high-severity security issue remains unresolved in the tested configuration.
