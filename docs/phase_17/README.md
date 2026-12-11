# Phase 17 — Advanced Engineering, Security, Performance & Production Readiness

**SIH26056 — Airfare Component Price Estimation**

This directory is the Phase 17 evidence set. Phase 17 changed no prediction behaviour, removed no feature,
published nothing and deployed nothing. Its purpose was to harden, measure and document the existing
system so that deployment can be considered in a later phase.

**Final status: COMPLETE WITH LIMITATIONS** — see `PHASE_17_FINAL_REPORT.md`.
The limitation is infrastructure, not engineering: Docker, PostgreSQL 16, Redis and Caddy do not exist on
this machine, so the paths that need them are documented as **unverified** instead of being simulated.

## Reports

| Document | Covers |
|---|---|
| [ARCHITECTURE_AUDIT.md](ARCHITECTURE_AUDIT.md) | read-only audit: layering, diagram, 12 prioritised findings, what was checked and found clean |
| [BACKEND_ENGINEERING_REPORT.md](BACKEND_ENGINEERING_REPORT.md) | endpoint review, the two backend fixes, the docs gate, what was deliberately not changed |
| [DATABASE_ENGINEERING_REPORT.md](DATABASE_ENGINEERING_REPORT.md) | SQLite behaviour, offline PostgreSQL DDL proof, 10 skipped PG tests, future verification steps |
| [RATE_LIMITING_ENGINEERING.md](RATE_LIMITING_ENGINEERING.md) | current limiter verified, Redis-ready interface design, why nothing Redis was shipped |
| [AUTH_SECURITY_ENGINEERING.md](AUTH_SECURITY_ENGINEERING.md) | shared-key behaviour (401/401/200), ownership scoping, real-identity design for a later phase |
| [SECURITY_HARDENING_REPORT.md](SECURITY_HARDENING_REPORT.md) | 17 security areas, Bandit before/after, CORS/413/422 probes, header strategy |
| [MODEL_SERVING_PERFORMANCE.md](MODEL_SERVING_PERFORMANCE.md) | measured p50/p95 per endpoint, cold vs warm SHAP, optimizer profile (54 estimates) |
| [FRONTEND_ENGINEERING_REPORT.md](FRONTEND_ENGINEERING_REPORT.md) | 13 navigation entries, 64 tests, typecheck, build, E2E, documented gaps |
| [OBSERVABILITY_RELIABILITY.md](OBSERVABILITY_RELIABILITY.md) | liveness vs readiness, request ids, log hygiene, poller failure handling |
| [ENVIRONMENT_CONFIGURATION_REPORT.md](ENVIRONMENT_CONFIGURATION_REPORT.md) | every variable the code reads, templates, fail-safe gates, key rotation |
| [DEPENDENCY_AUDIT_REPORT.md](DEPENDENCY_AUDIT_REPORT.md) | pip-audit, npm audit, lockfile drift, image pinning findings |
| [BACKUP_RECOVERY_GUIDE.md](BACKUP_RECOVERY_GUIDE.md) | SQLite/PostgreSQL backup and restore, migration recovery, artefact integrity |
| [PHASE_17_REGRESSION_REPORT.md](PHASE_17_REGRESSION_REPORT.md) | every suite, exact counts, exit codes, skips and the accepted failure |
| [FUTURE_DEPLOYMENT_READINESS.md](FUTURE_DEPLOYMENT_READINESS.md) | static review of Docker/Compose/Caddy/CI, requirements, rollback |
| [PHASE_17_FINAL_REPORT.md](PHASE_17_FINAL_REPORT.md) | the 23-point final report and the status decision |
| [FINAL_HANDOVER.md](FINAL_HANDOVER.md) | what to run next, in what order, and what must never be assumed |

## What changed in the repository

| File | Change |
|---|---|
| `backend/app/core/config.py` | `expose_api_docs` setting + `docs_enabled` property |
| `backend/app/main.py` | `/docs`, `/redoc`, `/openapi.json` gated in production |
| `backend/app/services/alert_service.py` | SHA-1 `usedforsecurity=False`; `assert` → explicit guard |
| `backend/tests/test_phase17_hardening.py` | **new** — 4 tests for the documentation gate |
| `backend/.env.example`, `deploy/.env.production.example` | document `EXPOSE_API_DOCS` |
| `deploy/scripts/preflight_production_env.py` | accepts `EXPOSE_API_DOCS` |

Everything else in this directory is a new file. Existing backups were preserved; files modified in this
phase were backed up first to `artifacts/phase_17/backups/`.

## Headline numbers

| Measure | Value |
|---|---|
| Backend tests | 248 passed, 10 skipped, 1 accepted failure (exit 1) |
| Frontend tests | 64 / 64 passed (exit 0) |
| TypeScript / build | exit 0 / exit 0 |
| Playwright E2E | 14 / 14 passed (exit 0) |
| Bandit | 1 high + 1 low → **0** |
| npm audit | 0 vulnerabilities |
| pip-audit (installed env) | no known vulnerabilities |
| Model SHA-256 | unchanged (`da384bc6…6f4`) |
| Prediction before/after | ₹6144.12 both times |

## Evidence layout

```text
artifacts/phase_17/
  bench_phase17.py, bench_phase17.txt/.json      latency measurements
  profile_optimizer_phase17.py                   cProfile of one optimize request
  alembic_offline_postgresql.sql                 generated PostgreSQL DDL (331 lines)
  preflight_pass.env.txt, preflight_fail.env.txt preflight fixtures
  oversized_body.json, oversized_response.json   413 evidence
  smoke_phase17.txt                              pre-change 30-route smoke
  backups/                                       pre-change copies of modified files
  logs/                                          pytest, vitest, e2e, bandit, pip-audit, bench, smoke
  venv_audit/                                    throwaway scanner venv (pip-audit, bandit)
```
