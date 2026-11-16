# Phase 7 — CI/CD Pipeline

## 1. What exists now

| Workflow | Trigger | Jobs | Executed here? |
|---|---|---|---|
| `.github/workflows/ci.yml` | push to `main`, every PR, manual | `backend` (ruff, bandit, tests, coverage, pip-audit), `postgres` (service container + Alembic assertion + PG suite), `frontend` (tsc, vitest, build, npm audit), `docker` (compose config, image builds, non-root assertion) | **No** — no GitHub runner in this environment; every command it calls was executed locally instead (`docs/phase_6/ci_cd_documentation.md`) |
| `.github/workflows/deploy-staging.yml` | **manual `workflow_dispatch` only** | `build` (GHCR push, fails if the model artefact is missing) → `deploy` (SSH pull/migrate/restart) → smoke test against `vars.STAGING_URL` | **No** — no host, no credentials |
| `.github/workflows/deploy-production.yml` | **release tag `v*`** or manual promotion of an existing tag | `preflight` → `build` → `deploy` under the `production` environment (approval required) → health/readiness/predict/explain verification → **automatic rollback** to the previously recorded image on failure | **No** — same reason |

All three files parse as valid YAML with the expected jobs (verified with `yaml.safe_load`).

## 2. CI design (already documented in Phase 6, unchanged)

- Hard gates: ruff, bandit, Phase 2/3 tests, Phase 4 tests, PostgreSQL integration tests, `tsc`,
  frontend tests, production build, Docker build + non-root assertion.
- Advisory only: `pip-audit` / `npm audit` (a published CVE must not block unrelated work).
- Real PostgreSQL service container, plus the assertion that `prediction_history` exists after
  `alembic upgrade head` — the exact failure mode Phase 6 found.
- Artifacts: JUnit XML (backend, PostgreSQL, frontend) and coverage XML, uploaded `if: always()`.
- No deployment from CI. Deploy lives in separate, explicitly triggered workflows.

## 3. Deliverable pipeline behaviour

| Requirement | How it is met |
|---|---|
| Trigger only from approved branches/tags | CI on PR/push to `main`; staging only manual; production only `v*` tags or manual promotion |
| Build release artefacts | `docker/build-push-action@v6` with GHA layer cache, tagged by commit SHA / release tag |
| Deploy staging | `docker compose pull` → `alembic upgrade head` → `up -d` over SSH; staging environment protection rules apply |
| Smoke tests | `curl /ready`, `/health`, `/model-info`, `POST /predict`, `POST /predict/explain` after deploy; the job fails if any is missing/unhealthy |
| Approval before production | `environment: production` with required reviewers (configured in repo settings, not in YAML) |
| Rollback | the previous image is recorded before deploy, and an `if: failure()` step redeploys it |
| Secrets | `secrets.STAGING_*`, `secrets.PRODUCTION_*`, `GITHUB_TOKEN` only; nothing hardcoded; no deploy credentials in source |
| Pinned actions | `actions/checkout@v4`, `setup-python@v5`, `setup-node@v4`, `upload-artifact@v4`, `docker/setup-buildx-action@v3`, `docker/login-action@v3`, `docker/build-push-action@v6` |
| Model artefact guard | both deploy workflows fail with an explicit error when `models/phase3/best_model.joblib` is absent, so an image can never be published without a model |

## 4. Honest limitations

1. **The deploy workflows have never run.** They contain fail-fast guards that abort with a clear
   message when `STAGING_HOST` / `PRODUCTION_HOST` or the target URL variable is missing — which is the
   current state. Treat them as reviewed configuration, not evidence of a working deployment.
2. The SSH/Compose rollout assumes a single Docker host with `/srv/sih26056/docker-compose.yml`. A PaaS
   (Render/Railway/Fly) would replace the `deploy` job with a platform API call or `flyctl deploy`; the
   build/push/smoke structure stays the same.
3. `docker compose up` in the deploy step uses the compose file under `backend/`; the host layout must
   mirror it (documented in `deployment_architecture.md`).
4. No SBOM, image signing (cosign) or provenance attestation yet.
5. Production deploys depend on the tag being created **after** CI is green; that is a process rule,
   enforced by branch protection rather than by the workflow graph.

## 5. Local reproduction of every CI step

```bash
./.venv/bin/ruff check backend qa
./.venv/bin/bandit -q -r backend -x backend/tests -f txt
./.venv/bin/pytest tests -q
TEST_POSTGRES_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare_test" \
  ./.venv/bin/pytest backend/tests -q --cov=backend.app
cd frontend && npx tsc --noEmit && npx vitest run && npm run build
cd .. && python -c "import yaml,glob;[yaml.safe_load(open(p)) for p in glob.glob('.github/workflows/*.yml')]"
```

Results of the last local run: ruff clean · 114 backend tests · 69 Phase 2/3 tests · 42 frontend tests ·
build ✓ · all three workflows parse.
