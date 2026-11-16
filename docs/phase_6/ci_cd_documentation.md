# Phase 6 — CI/CD Documentation

The repository is Git-based; `.github/workflows/ci.yml` was added in this phase (no CI existed
before). **It has not run on GitHub from this environment** — it was validated by inspection and by
running every command it invokes locally. That distinction matters and is stated in the final report.

## 1. Pipeline shape

```
push / pull_request / manual
├── backend        lint → bandit → Phase 2/3 tests → Phase 4 tests (+coverage) → pip-audit (report)
├── postgres       service container postgres:16 → alembic upgrade head → assert table exists
│                  → PG integration suite (8 tests)
├── frontend       npm ci → tsc --noEmit → vitest (JUnit) → npm run build → npm audit (report)
└── docker         compose config → build backend image → assert non-root user
```

Design choices:

- **Verification only.** No deploy job exists. Releases stay manual and deliberate.
- **No secrets required.** Every job runs with the default `GITHUB_TOKEN`; `permissions: contents: read`.
  Nothing is pushed to a registry, no cloud credentials are used.
- **Pinned toolchain.** Python 3.12, Node 22; dependency install uses `requirements.txt` /
  `package-lock.json` (`npm ci`), never a floating upgrade.
- **Fails on real regressions, not on advisories.** `pip-audit` and `npm audit` are advisory
  (`|| true`) so a published CVE cannot block unrelated work, while `ruff`, `bandit`, type checks,
  tests and the build are hard gates.
- **PostgreSQL is a real service**, and the job asserts the table exists *after* `alembic upgrade`,
  which is precisely the failure mode found in Phase 6 (D1).
- **The docker job asserts non-root**, converting a static review into an executable check.

## 2. Local equivalent of every job

| CI job | Local command (all verified here) |
|---|---|
| backend lint | `./.venv/bin/ruff check backend qa` → clean |
| backend bandit | `./.venv/bin/bandit -q -r backend -x backend/tests -f txt` → 0 issues / 34 files |
| Phase 2/3 tests | `./.venv/bin/pytest tests -q` → 69 passed |
| Phase 4 tests + coverage | `TEST_POSTGRES_URL=… ./.venv/bin/pytest backend/tests -q --cov=backend.app` → 110 passed, 93.6 % |
| postgres job | `bash qa/restart_api.sh pg` … `pytest backend/tests/test_postgres_integration.py -q` → 8 passed |
| frontend types | `cd frontend && npx tsc --noEmit` → clean |
| frontend tests | `cd frontend && npx vitest run` → 42 passed |
| frontend build | `cd frontend && npm run build` → ✓ |
| npm audit | `cd frontend && npm audit` → 0 vulnerabilities |
| docker job | **cannot run here** (daemon permission denied) — see `docker_verification.md` |

## 3. Artifacts

| Artifact | Produced by | Path in CI |
|---|---|---|
| `junit-phase23.xml` | Phase 2/3 tests | `reports/` |
| `junit-backend.xml`, `coverage-backend.xml` | Phase 4 tests | `reports/` |
| `junit-postgres.xml` | PostgreSQL suite | `reports/` |
| `junit-frontend.xml` | vitest | `reports/` |

Uploaded with `actions/upload-artifact@v4` (`if: always()`), so failures keep their evidence.

## 4. What is intentionally **not** in the pipeline

- Deployment, migrations against a shared database, or image pushes.
- The 41-check API contract suite: it needs five differently-configured processes. It is reproducible
  with `qa/start_servers.sh` + `qa/api_contract.py` and could be added later as a job that starts
  those processes, but wiring five background servers in one runner was judged out of scope for a
  first pipeline. This is a documented gap, not an oversight.
- Browser E2E (the sandbox cannot launch Playwright engines; see `accessibility_report.md`).
- Load tests (destructive-ish, environment-specific, run on demand via `qa/run_load.sh`).

## 5. Deployment guidance for Phase 7

1. Build and push images in a separate workflow gated on a tag (`v*`), using repository secrets for the
   registry only.
2. Apply migrations as an explicit step before rollout, and keep the "table exists" assertion — it is
   cheap and catches the class of bug that PostgreSQL exposed.
3. Never bake `POSTGRES_PASSWORD`, `API_KEY` or model credentials into an image; the compose file
   already fails fast when they are missing.
4. Keep `EXPECTED_MODEL_VERSION` pinned per environment so a stale artifact cannot silently serve.
