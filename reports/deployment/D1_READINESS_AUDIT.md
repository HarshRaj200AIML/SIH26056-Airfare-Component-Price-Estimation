# D1 Deployment Readiness Audit

Audit date: 2026-12-11
Workspace: active Freebuff worktree

## Overall classification

**READY_WITH_LIMITATIONS**

No critical model-integrity or secret-exposure issue was found in D1. Deployment preparation may proceed, but public
publication and hosting remain blocked by repository/credential decisions and the recorded frontend test failures.

## Repository state

- Existing Git worktree: **present**
- Existing changes: substantial modified and untracked files are present.
- Safety: no destructive Git operation was used.
- Remote: `freebuff/airfare-price-estimation-project-foundation`
- Branch: worktree branch is not clean and must not be published without an explicit commit/staging decision.
- Existing public visibility, repository rename availability, and hosting credentials: **not verified**.

Classification: **REQUIRES_USER_ACTION** — confirm how existing modified/untracked work should be included before
any first public commit or push.

## Model integrity

- Active artifact: `models/phase3/best_model.joblib`
- SHA-256: `DA384BC6D5E99C77AEB5E4DF2769677751037C6727EBCCFC481E56ABE96BF6F4`
- Required SHA-256: `DA384BC6D5E99C77AEB5E4DF2769677751037C6727EBCCFC481E56ABE96BF6F4`
- Result: **READY**
- Direct predictor result for the canonical Economy itinerary: `₹3390.58`
- Canonical interval: `[1519.43, 5261.73]`
- Canonical API result through FastAPI lifespan: HTTP 200, `estimated_fare = 3390.58`
- Model version: `phase3-v1.0.0`
- Model family: bagging / Random Forest
- Result: **READY**

The required artifact was not modified, retrained, renamed, or overwritten.

## Backend

- Entry point: `backend.app.main:app`
- App factory: `backend.app.main:create_app`
- Health endpoint: `/health`
- Readiness endpoint: `/ready`
- Prediction endpoint: `/api/v1/predict`
- API prefix: `/api/v1`
- Backend test suite: **556 passed, 14 skipped, 0 failures**
- Real HTTP startup: **READY**
  - `/health` returned HTTP 200 with model `ready`
  - `/ready` returned HTTP 200
  - canonical POST returned HTTP 200 with fare `3390.58`
- Production bind entry uses `0.0.0.0`; Uvicorn port is configurable for the host, while the Docker default is 8000.
- CORS is allowlist-based and credentials are disabled.
- Structured logging and a request ID are implemented.
- API docs are disabled by default for production settings.

Classification: **READY**.

## Frontend

- Framework: React 19 + TypeScript + Vite
- API configuration: `VITE_API_BASE_URL`; same-origin `/api`, `/health`, `/ready` proxy fallback exists
- TypeScript typecheck: **PASS**
- Production build: **PASS**
- Test suite: **108 passed, 5 failed, 0 crashes**
- The 5 failures are all in `src/pages/BatchPredictionPage.test.tsx`.
- Vite production output was generated successfully in `frontend/dist`.

Classification: **READY_WITH_LIMITATIONS** — deployment should not be declared complete until the batch page test
failures are investigated and resolved or explicitly accepted by the owner.

## Streamlit

- A separate `streamlit_app/` application is **not present**.
- No Streamlit dependency file or Streamlit deployment configuration was found.

Classification: **REQUIRES_USER_ACTION** — D5 implementation is needed after the backend deployment is available.

## Environment and database

- Environment templates exist at repository root and in backend/deploy/frontend locations.
- `.env`, `.env.local`, `.env.production`, and `.env.staging` are ignored.
- Database settings support SQLite and PostgreSQL.
- Current local example uses SQLite for a demo.
- D1 verified that persistence can be disabled for a temporary deployment.
- SQLite on ephemeral cloud storage will not provide durable history or ingestion persistence.
- PostgreSQL migration support exists, but a managed PostgreSQL service is not configured and must not be silently added.

Classification: **REQUIRES_USER_ACTION** — decide whether cloud persistence is required and provide approval/configuration
for PostgreSQL if so.

## Large files and public repository hygiene

- `new.zip`: 251,746,796 bytes; not currently Git-tracked according to D1.
- `data/raw/kaggle_flight_price_prediction_2022.csv`: 24,683,279 bytes and ignored by the current `.gitignore`.
- Largest tracked model/artifact binaries: model binaries are ignored and were not found among tracked files.
- `.gitignore` excludes:
  - local environment files
  - raw/intermediate data
  - model binaries
  - virtual environments
  - databases
  - frontend build output
  - caches
- Tracked `.env` files found by D1 are templates/examples only, not real `.env` files.
- No tracked real database file or private key file was found.

Classification: **READY_WITH_LIMITATIONS** — D2 requires a complete secret scan and explicit review of which
untracked/generated files will be included.

## Public release and licensing

- Dataset: existing documentation records CC0/public-domain provenance for the Kaggle corpus.
- Raw CSV redistribution: the license review is present, but D2 must verify and document any mirrors/scraping caveats.
- Model redistribution: existing rights evidence was not independently re-authorized in D1; owner approval is required.
- Project code license: no selected license was confirmed.

Classification: **REQUIRES_USER_ACTION** — owner must approve model/dataset publication and select a repository license.

## Dependency compatibility

- Backend requirements are present.
- Frontend lockfile is present and `npm ci` installed 243 packages successfully.
- `npm audit` returned 0 vulnerabilities.
- Backend Dockerfile uses Python 3.12 and the production requirement file.
- Docker daemon deployment was not tested in D1; it was not needed for readiness verification.

Classification: **READY_WITH_LIMITATIONS** — provider-specific dependency compatibility remains for D3/D4.

## D1 gate

Proceed to D2 only for repository preparation and only while preserving existing user work.

Do not proceed with a public push until:

1. the owner confirms inclusion of the current dirty/untracked state;
2. the complete secret scan passes;
3. dataset/model rights and repository license are approved;
4. an authenticated GitHub user/credential is available; and
5. repository name/public visibility are confirmed.
