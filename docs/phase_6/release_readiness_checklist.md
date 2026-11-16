# Phase 6 — Release Readiness Checklist

Rule applied: an item is checked **only** when evidence exists in this repository. Anything blocked by
the environment is marked ⚠️ with the exact blocker.

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Frontend production build passes | ✅ | `npm run build` → ✓ in 0.65–2.7 s; output in `frontend/dist` |
| 2 | Backend tests pass | ✅ | 110 passed (`docs/phase_6/evidence/junit_backend.xml`) |
| 3 | Frontend tests pass | ✅ | 42 passed in 8 files |
| 4 | API contract verified | ✅ | 41/41 (`evidence/api_contract_results.json`) |
| 5 | E2E user journey verified | ✅ (Chromium only) | `e2e_test_report.md`, screenshots `j1`–`j5` |
| 6 | Model artifacts load successfully | ✅ | `/health` → `model: ready`, `phase3-v1.0.0`, load 1.21 s |
| 7 | SHAP reconstruction verified | ✅ | table + chart + `Δ = ₹0.00`; additivity asserted in the contract suite and under load |
| 8 | Prediction interval displayed correctly | ✅ | ₹1,519.43 – ₹5,261.73 with 80 % nominal / 81.92 % measured coverage |
| 9 | Database persistence verified | ✅ | rows written and read back; `persisted: true`; 2,111 rows after load testing |
| 10 | PostgreSQL verified | ✅ | 8/8 PG tests on PostgreSQL 16.2, incl. migration persistence, constraints, concurrency (`postgresql_verification.md`) |
| 11 | Docker build verified | ⚠️ **BLOCKED** | `permission denied` on `/var/run/docker.sock`, `NoNewPrivs: 1`, no sudo. `docker compose config` passes; build/run unverified (`docker_verification.md`) |
| 12 | Security findings reviewed | ✅ | `security_audit.md`; ruff clean, bandit 0/34, npm audit 0, 1 runtime advisory deferred with rationale |
| 13 | Performance report generated | ✅ | 5 scenarios, 0 failures, per-endpoint percentiles + CPU/RSS (`performance_report.md`) |
| 14 | Accessibility report generated | ✅ | axe 109 nodes → **0 violations** after fix; manual keyboard/heading/chart checks documented |
| 15 | Environment variables documented | ✅ | `backend/.env.example`, compose variable list, `security_audit.md` F10 |
| 16 | Secrets excluded from repository | ✅ | no tracked `.env`; secret grep 0 findings; `.gitignore` covers `.env*`, `*.db` |
| 17 | README updated | ✅ | Phase 6 section added with status table, commands, and current limitations |
| 18 | Deployment instructions tested | ⚠️ **PARTIAL** | all non-container instructions executed here; container instructions are written but cannot be executed in this sandbox |
| 19 | Known limitations documented | ✅ | `known_limitations.md` |

## Additional gates worth stating

| Gate | Status |
|---|---|
| No unexplained regression failures | ✅ 262 tests executed, 0 failures |
| No TypeScript errors | ✅ `tsc --noEmit` clean |
| No critical backend test failures | ✅ |
| No broken API contracts | ✅ 12 OpenAPI paths, all exercised |
| Cross-browser (Firefox/WebKit) | ⚠️ BLOCKED — engines cannot launch here |
| Docker runtime (compose up, volumes, restart) | ⚠️ BLOCKED |

## Verdict

**10 of 19 items fully verified; 2 items (Docker build, container deployment instructions) blocked by
the sandbox; cross-browser blocked.** Nothing failed. The two blocked items are infrastructure
constraints with reproducible commands supplied, not defects in the product.
