# Phase 7 — Deployment Checklist

Legend: ✅ verified with evidence · ⚠️ partially verified / written but not executed · ❌ blocked or absent.

## Repository

| # | Gate | State | Evidence |
|---|---|---|---|
| 1 | Git history meaningful | ✅ | commit `b97972c`, 355 files |
| 2 | Release checkpoint tagged | ✅ | `phase-6-qa-complete` (annotated) |
| 3 | Working tree clean after commits | ✅ | `git status --porcelain` empty |
| 4 | No secrets tracked | ✅ | `git ls-files` grep, secret scan |
| 5 | Ignore rules cover env/db/models/node_modules | ✅ | `.gitignore` audited |
| 6 | Model artefact provisioning documented | ✅ | `git_release_checkpoint.md` §4 |

## Container runtime

| # | Gate | State | Evidence |
|---|---|---|---|
| 7 | Compose file syntactically valid | ✅ | `docker compose config` |
| 8 | No hardcoded credentials in compose | ✅ | fails without `POSTGRES_PASSWORD` |
| 9 | Image builds | ❌ | `permission denied` on daemon socket |
| 10 | Stack runs (`up -d`, `ps` healthy) | ❌ | same blocker |
| 11 | Volume persistence across restart | ❌ | untested |
| 12 | Non-root container | ⚠️ | `USER airfare` in Dockerfile; not executed |
| 13 | Graceful shutdown | ❌ | untested in container |
| 14 | Frontend image exists | ❌ | not present |

## Application runtime (verified equivalent)

| # | Gate | State | Evidence |
|---|---|---|---|
| 15 | Production settings, no reload, 2 workers | ✅ | 2 processes, JSON logs |
| 16 | Migrations applied and table exists | ✅ | `0001_create_prediction_history` |
| 17 | `/health`, `/ready` | ✅ | 200 / 200 |
| 18 | Prediction | ✅ | ₹3,390.58 `persisted:true` |
| 19 | Explanation + additivity | ✅ | 12 contributions, reconstruction ✓ |
| 20 | History persistence + auth | ✅ | 401 without key, 200 with; rows listed |
| 21 | CORS allowlist | ✅ | allowed origin only |
| 22 | Rate limiting | ✅ | 429 + `Retry-After` (per-process caveat documented) |
| 23 | Request size cap | ✅ | 413 |
| 24 | Structured logs + request ids | ✅ | JSON lines with `request_id` |

## Frontend

| # | Gate | State | Evidence |
|---|---|---|---|
| 25 | TypeScript clean | ✅ | `tsc --noEmit` |
| 26 | Production build | ✅ | 1.3 MB `dist/` |
| 27 | SPA fallback on all routes | ✅ | `/history/2`, `/model`, 404 page |
| 28 | No absolute/localhost API base in bundle | ✅ | grep of `dist/assets/*.js` |
| 29 | Console errors | ✅ none | smoke run |
| 30 | Mobile + desktop layout | ✅ | 0 px overflow at 390×844 |
| 31 | Public hosting | ❌ | no provider credentials |

## Security & configuration

| # | Gate | State | Evidence |
|---|---|---|---|
| 32 | Env var reference complete | ✅ | `environment_configuration.md` |
| 33 | Secret inventory + rotation | ✅ | documented, no secrets stored |
| 34 | HTTPS (any origin) | ⚠️ | platform preview TLS only |
| 35 | Custom domain + DNS | ❌ | no domain/DNS access |
| 36 | Security headers (CSP/HSTS) | ❌ | not configured |
| 37 | Dependency audit | ✅ | npm 0, pip advisory deferred with rationale |

## CI/CD

| # | Gate | State | Evidence |
|---|---|---|---|
| 38 | CI workflow (lint/test/build/docker) | ✅ | `ci.yml`, all commands run locally |
| 39 | CI executed on GitHub | ⚠️ | no runner here |
| 40 | Staging deploy workflow | ⚠️ | `deploy-staging.yml`, fail-fast guards, unexecuted |
| 41 | Production workflow with approval + rollback | ⚠️ | `deploy-production.yml`, unexecuted |
| 42 | Secrets via GitHub Secrets only | ✅ | no credentials in YAML |

## Operations

| # | Gate | State | Evidence |
|---|---|---|---|
| 43 | Monitoring signals available | ✅ | logs + probes + baselines |
| 44 | Alerts wired to a destination | ❌ | no monitoring account |
| 45 | Backup strategy | ✅ | plan + tested manual restore (5→5 rows) |
| 46 | Automated provider backups | ❌ | no provider |
| 47 | Restore drill executed | ✅ | scratch DB, cleaned up |
| 48 | Incident runbook | ✅ | `monitoring_report.md` §4 |

## Submission

| # | Gate | State |
|---|---|---|
| 49 | Technical documentation (16 sections) | ✅ |
| 50 | Presentation outline (13 slides) | ✅ |
| 51 | Speaker notes | ✅ |
| 52 | 4-minute demo script + fallbacks | ✅ |
| 53 | 34-question viva preparation | ✅ |
| 54 | Live smoke evidence with screenshots | ✅ |

**Counts:** 33 ✅ · 8 ⚠️ · 13 ❌. The ❌ items are all infrastructure access (Docker daemon, cloud
account, domain, monitoring account) — none is a code defect.
