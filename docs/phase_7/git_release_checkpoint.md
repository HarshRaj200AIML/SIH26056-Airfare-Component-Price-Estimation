# Phase 7 — Git Repository & Release Checkpoint

## 1. State found at the start of Phase 7

| Item | Value |
|---|---|
| Inside a work tree | yes (`git rev-parse --is-inside-work-tree` = true) |
| Branch | `freebuff/48c703b46fb31f49f94f0502` |
| Prior commits | `60f918c Initial cloud project`, `e9b60aa Import cloud project files` (skeleton only) |
| Working tree | **19 untracked entries** — the entire Phase 1–6 implementation was untracked |
| Tags | none |
| `.gitignore` | present and already correct for secrets/data/venv/node_modules |

So the repository had no meaningful history: nothing from Phase 1–6 had ever been committed.

## 2. Ignore rules audited before committing

`.gitignore` excludes, and the staged set was verified against:

`.env`, `.env.*.local`, `*.pem`, `*.key` · `data/raw|interim|processed|external|features|splits` ·
`*.csv`, `*.parquet` (with `!tests/fixtures/*.csv`) · `models/**/*.joblib|pkl|cbm|onnx|bin` ·
`__pycache__`, `.venv/`, `.ruff_cache`, `.pytest_cache`, `.coverage`, `htmlcov` · `node_modules/`,
`dist/`, `build/`, `.vite/`, `coverage/` · `*.db`, `*.db-journal` · OS/editor junk.

Verification after staging:

```
git diff --cached --name-only | grep -E '\.env$|\.env\.local$|\.db$|node_modules|\.venv/|\.joblib$|\.csv$|\.parquet$'
→ none
```

**Model binaries are deliberately not committed.** `models/phase3/best_model.joblib` (8.3 MB) and the
candidate models (84 MB total) stay ignored per the Phase 3 decision. Metadata and schema
(`model_metadata.json`, `model_metrics.json`, `feature_schema.json`, `conformal.json`, per-candidate
`.json` scorecards) **are** committed, so the model's contract and metrics are auditable without the
binaries.

## 3. Checkpoint created

```
b97972c  chore: establish project repository at phase 6 QA completion
        355 files changed, 36,352 insertions(+)

tag  phase-6-qa-complete  (annotated)
     "Phase 6 QA complete: 262 tests, 41/41 API contract checks, PostgreSQL verified, READY FOR STAGING"
```

Post-commit state: `git status --porcelain` → **0 lines**; `git ls-files | grep -E '(^|/)\.env$|\.pem$|\.key$|\.db$'`
→ **none**.

## 4. Reproducing the checkpoint

```bash
git clone <repo> && cd <repo>
git checkout phase-6-qa-complete

python3 -m venv .venv && ./.venv/bin/python -m pip install -r requirements.txt -r backend/requirements.txt
./.venv/bin/python -m pip install pytest-cov ruff bandit pgserver locust httpx

# the model binary is provisioned, not cloned:
#   - copy models/phase3/best_model.joblib from the Phase 3 artefact store, or
#   - regenerate with the Phase 3 pipeline (src/models/...), which writes the same version string
ls models/phase3/best_model.joblib   # required before the API or an image build will work

./.venv/bin/pytest tests -q                 # 69
./.venv/bin/pytest backend/tests -q         # 110 (PostgreSQL suite skips without TEST_POSTGRES_URL)
cd frontend && npm ci && npx vitest run && npm run build
```

A fresh clone **cannot serve predictions** until the artifact is provisioned — that is the intended
design, and it is called out in `models/README` style guidance in the deployment docs. `verify_artifact`
in `qa/start_staging.sh`'s build step will fail loudly rather than start a service without a model.

## 5. Commit strategy after the checkpoint

Phase 7 changes are committed separately so the checkpoint stays a faithful snapshot of Phase 6:

| Commit | Contents |
|---|---|
| `fix: parse comma-separated CORS origins and survive container env` | `backend/app/core/config.py`, `backend/tests/test_config_env.py` |
| `deploy: add staging runtime and production preview proxy` | `qa/start_staging.sh`, `frontend/vite.config.ts` |
| `ci: add staging and production delivery workflows` | `.github/workflows/deploy-*.yml` |
| `docs: add phase 7 deployment and SIH submission material` | `docs/phase_7/` |

Nothing was rewritten, force-pushed or rebased. No commit contains a credential.
