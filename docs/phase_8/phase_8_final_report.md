# Phase 8 — Final Report
## Hosted Staging & Production Rollout — SIH26056

Date: 2026-11-16 · Repository: `freebuff/48c703b46fb31f49f94f0502` at `f9fe1a2`, tag `phase-6-qa-complete`
· No model was retrained, no feature was rebuilt.

---

## Decision

### **DEPLOYMENT BLOCKED**

No public staging or production deployment exists, because this environment has:

1. **no container runtime** — the Docker daemon socket is root-only, `NoNewPrivs: 1` blocks `sudo`, and
   a user namespace here cannot mount a cgroup2 hierarchy, so `runc`/`dockerd` cannot start a container
   (`docker_host_verification.md` §2 has the failing syscalls);
2. **no cloud account, credentials, domain or DNS access**, and no authenticated GitHub session, so no
   host, database, certificate or pipeline could be created.

A staging deployment requires a publicly reachable URL serving a working application with PostgreSQL,
valid HTTPS and passing smoke tests. None of that can be produced here, so claiming it would be false.
The local production-mode runtime is **not** presented as a deployment anywhere in this phase.

---

## What was delivered

### 1. A deployable production package (new)

| Artefact | Purpose | Verified |
|---|---|---|
| `frontend/Dockerfile` | CI already built this path — **the file did not exist** | static review, `nginx` config syntax |
| `frontend/nginx.conf` | SPA fallback, same-origin `/api` proxy, cache headers, 64 KiB cap | config reviewed |
| `deploy/docker-compose.prod.yml` | api + web + Caddy edge, external managed DB | ✅ `docker compose config` valid (121 lines) |
| `deploy/Caddyfile` | automatic TLS, HSTS, CSP, JSON logs, `-Server` | reviewed (cannot run without a host) |
| `deploy/bootstrap-host.sh` | Docker, ufw 22/80/443, log caps, directories | ✅ `bash -n` |
| `deploy/.env.production.example` | the production variable contract | ✅ drives a valid compose render |

### 2. Five defects found and fixed

| # | Defect | Severity | Fix | Test |
|---|---|---|---|---|
| P1 | Production started **without** `API_KEY`, leaving the whole prediction history publicly readable (compose defaults it to empty) | **High** | fail-fast `model_validator` when `is_production` | 3 new config tests |
| P2 | Startup validation errors echoed the settings dict, i.e. the **database password**, into platform logs | **High** | `hide_input_in_errors=True`; verified with a sentinel password (0 occurrences) | covered by P1 tests |
| P3 | CI's `docker` job built `frontend/Dockerfile`, which did not exist — the pipeline could never pass | **High** | added the image + nginx config | config validated |
| P4 | `qa/start_staging.sh` exited silently on a clean host (`free_port` + `pipefail`) | Medium | `|| true` on the PID lookup | runtime started from scratch |
| P5 | Explain endpoint returned 8 of 20 features while claiming additivity — the visible list under-counted the estimate by **₹978.56** | Medium | `other_contributions_inr` + `contributions_omitted`, methodology updated | new additivity test |

### 3. Provider evaluation (`cloud_provider_evaluation.md`)

Six options compared with prices read on 2026-11-16. **Recommendation: one Docker VPS (2 vCPU / 4 GB,
≈ $5–12/month) + Neon Free PostgreSQL ($0) + Caddy TLS**, because the existing SSH-based deploy
workflows work unchanged, TLS is automatic, and it is the cheapest option that actually runs
scikit-learn. Free PaaS tiers were rejected with reasons (30-day Postgres expiry, 512 MB RAM caps,
15-minute spin-downs). Cloudflare Workers/Freebuff Sites are structurally impossible here (no Python,
no native wheels).

---

## Verified in this phase (all executed today)

| Check | Result |
|---|---|
| Backend test suite (incl. 8 PostgreSQL integration tests) | **118 passed** |
| Phase 2/3 regression | **69 passed** |
| Frontend tests / TypeScript / production build | **42 passed** / clean / ✅ 727 ms build |
| Ruff / Bandit | clean / **0 issues** (High 0, Medium 0, Low 0) |
| PostgreSQL 16.2 from `initdb` → migrations | ✅ `prediction_history`, 15 columns, 4 indexes, 2 CHECK, `timestamptz` |
| `docker compose config` — dev and prod stacks | ✅ valid; both fail closed without required variables |
| Contract battery on the production-mode runtime | `/health` 200 · `/ready` 200 · `/model-info` 200 · Economy **₹3,390.58** [1,519.43, 5,261.73] · Business **₹32,143.45** · explain reconciles exactly · history 401/200 · invalid 422 · unknown 404 |
| Backup/restore drill | dump 5,771 bytes → restore into scratch DB → **2 → 2 rows**, same `alembic_version`, scratch dropped |
| Fail-fast without `API_KEY` | aborts with an actionable message, no secret in the traceback |
| SIH claim audit | 2 corrections applied, no invented claims found |

**Totals: 229 automated tests** (118 + 69 + 42) plus the contract battery, 0 failures.

## Not verified (be explicit)

Container build/run/restart/persistence/graceful shutdown; public HTTPS and DNS; managed PostgreSQL TLS
(`sslmode=require`); any step of `deploy-staging.yml` / `deploy-production.yml` beyond `build`; GitHub
Actions actually running; alert delivery; cross-browser (Firefox/WebKit cannot launch here); container
restart data persistence.

## Environment note

Mid-phase, this workspace was restored from a checkpoint: the virtualenv, `node_modules` and the local
PostgreSQL instance disappeared while the source, documentation and previously captured evidence
survived. Dependencies were reinstalled from the lockfiles (no version changes), PostgreSQL was
re-initialised, and **every check in this report was re-run afterwards** — the numbers above are
post-restore. The only figure that changed as a result is the row count in the restore drill, which
now reflects the freshly created database.

## Known limitations (unchanged, still visible)

No departure date or booking timestamp → no seasonality, no future-date accuracy; metrics from a
group-disjoint split, not a chronological backtest; MAE ₹2,613.28, p90 ₹7,186.82, bias +₹297.78;
Hyderabad–Bangalore Business is a weak case; Business intervals are wide (₹9,971.65 half-width, 78.39 %
coverage); SHAP is associational, not causal; estimates come from historical patterns and are **not**
live fares. One shared API key grants read access to all stored predictions; rate limiting is
per-worker; single-host architecture.

## What the user must authorize to move forward

| # | Action | Cost | Who |
|---|---|---|---|
| 1 | Create a Docker VPS (2 vCPU/4 GB) | $5–12/month | user |
| 2 | Create a Neon (or provider) PostgreSQL and share the DSN via secrets only | $0 on Free | user |
| 3 | Point a hostname at the VPS | ~$10/year + DNS | user |
| 4 | Create the GitHub repo, push the branch, add `STAGING_*` / `PRODUCTION_*` secrets and the `staging`/`production` environments with required reviewers | — | user |
| 5 | Dispatch `deploy-staging.yml`, then approve a `v1.0.0` tag for production | — | user |

Then, in order: `deploy/bootstrap-host.sh` → fill `/srv/sih26056/.env.production` → `docker compose up -d`
→ verify `/ready`, `/predict`, `/explain`, history → run the 16-point public smoke suite in
`public_smoke_test_report.md` §3 → only then tag a release.

## Phase 9 (suggested)

**Hosted rollout execution:** provision the VPS and managed database, execute the blocked checks
(container runtime, TLS on a real domain, managed-backup restore, alert delivery), replace the shared
API key with per-user authentication and ownership scoping, externalise rate limiting, and retake the
SIH screenshots from the public URL.
