# D2 — Public GitHub Preparation Report

Date: 2026-12-11

## Status

**BLOCKED FROM PUBLICATION PENDING OWNER APPROVAL**

Repository preparation and frontend test repair are complete for this phase. No repository was created, no commit
was made, no remote was changed, no files were staged, and no push or publication operation was attempted.

## 1. Workspace and Git state

The active workspace is a Git worktree with substantial existing uncommitted changes:

- Modified tracked files: numerous source, configuration, workflow, and frontend files
- Untracked source/configuration trees: backend, frontend, docs, deployment, models, QA, reports, and artifacts
- Existing remote: none is configured
- Branch and commit history were preserved
- No destructive Git command was used

The existing work is not being discarded or overwritten.

## 2. GitHub CLI authentication

- GitHub CLI `gh` is installed: version `2.106.1`
- `gh auth status` reports: no authenticated GitHub hosts
- GitHub Copilot sign-in was not shared with the standalone `gh` CLI
- Official GitHub device login was initiated twice
- The browser/device codes were not reflected as authenticated by `gh auth status`
- No password or token was requested or collected in chat

Pending action: the owner must complete GitHub CLI device authentication in the browser and verify
`gh auth status` before any GitHub operation.

## 3. Batch Prediction frontend test repair

### Root cause

All five Batch Prediction tests used:

```text
/dataset file/i
```

That broad accessible-name expression matched two inputs:

- `Dataset file`
- `No-limit dataset file`

Testing Library correctly reported multiple matching elements.

### Surgical fix

The selector was changed to exact accessible-name matching:

```text
/^dataset file$/i
```

It is used for the normal upload input in the three test helper/error locations that need it.

### Verification

- Batch Prediction test file: **5/5 passed**
- Complete frontend suite: **18/18 test files passed**
- Complete frontend suite: **113/113 tests passed**
- Frontend TypeScript typecheck: **passed**
- Frontend production build: **passed**
- No model or backend code was changed during this repair.

## 4. `.gitignore` review

The existing `.gitignore` excludes:

- `.env`, `.env.local`, `.env.production`, `.env.staging`
- Private key and PEM extensions
- deployment environment files
- raw/intermediate/processed data
- CSV, XLSX, Parquet, and database files
- virtual environments
- Python and Node caches
- model binary formats
- frontend build output
- coverage and editor files

The real root `.env` is present and ignored. It contains only local SQLite/development settings and no real secret.

Strength/limitations:

- `new.zip` is not ignored and remains untracked.
- `artifacts/`, QA reports, and some generated outputs are not uniformly covered by the ignore rules.
- Model binary files are ignored, including `models/phase3/best_model.joblib`, so publishing the original model
  will require an explicit, approved exception and a rights decision.

## 5. Environment files and credentials

Found real local environment file:

- `.env` — local development, SQLite, no API key

Not found:

- private key or PEM file
- `.env.local`, `.env.production`, or `.env.staging`
- backend/frontend/deploy real environment files
- real token, password, or API-key value in the scoped scan

Template files containing placeholders are present and remain safe to publish:

- `.env.example`
- `.env.local.example`
- `backend/.env.example`
- `frontend/.env.example`
- `deploy/.env.production.example`

The production template uses placeholders and explicit `CHANGE_ME`/blank values.

## 6. Secret scan

A focused repository scan found no real GitHub token, AWS key, private key, or credential value.

Findings that are not publishable secrets:

- test fixtures and test-only API keys
- placeholder values such as `CHANGE_ME`
- CI variables such as `${{ secrets.GITHUB_TOKEN }}`
- disposable passwords explicitly documented as test-only
- documentation snippets containing historical test configuration

## 7. Dataset licence and redistribution

The existing report [dataset_licence_report.md](../../docs/dataset_licence_report.md) states:

- Primary Kaggle corpus: CC0/Public Domain
- Publisher: Shubham Bathwal
- Existing project decision: do not redistribute the raw corpus
- Scraping provenance: the publisher states data was scraped from EaseMyTrip
- CC0 assertion by the uploader does not independently prove rights to the original OTA records
- Personal fields, accounts, emails, and payment details are not present in the corpus

The raw CSV is 24.683 MB and is excluded by `.gitignore`.

Classification:

- Raw data publication: **NOT APPROVED / EXCLUDE**
- CC0 statement: **documented and reviewable**
- Commercial redistribution: **requires owner/legal review**

## 8. Model rights and integrity

Active model artifact:

- `models/phase3/best_model.joblib`
- SHA-256: `DA384BC6D5E99C77AEB5E4DF2769677751037C6727EBCCFC481E56ABE96BF6F4`
- Required hash: matches exactly
- Canonical prediction: ₹3,390.58
- No retraining or model modification occurred

The repository has no explicit owner-approved model redistribution licence. The model is ignored by Git.

Classification:

- Model publication: **REQUIRES OWNER APPROVAL**
- Model integrity: **VERIFIED**
- Model modification: **NONE**

## 9. Proposed public publication manifest

The following is proposed, subject to owner approval of the final file list.

### Include — currently tracked

- README and project documentation
- `src/`
- `backend/`
- `frontend/`
- `tests/`
- `config/`
- `deploy/`
- `.github/` workflows
- `.gitignore` and environment placeholder templates
- `pyproject.toml`
- Python and backend requirement files
- reports and documentation that do not contain private or generated credentials
- data manifests and provenance documents
- generated model metric cards and JSON evidence that contain no binaries

There are currently 430 tracked files.

### Include only after explicit approval

- `models/phase3/best_model.joblib`
- The repository-level code licence
- Any screenshots or genuine UI evidence
- A public model redistribution statement

### Include after source review

- Relevant Phase 24–26 source files currently untracked under:
  - `backend/`
  - `frontend/src/`
  - `docs/`
  - `deploy/`
  - `qa/` source/configuration only
  - `reports/deployment/`
- New `.env.local.example`

Untracked publishable source counts by top-level tree:

| Tree | Untracked files |
|---|---:|
| `.env.local.example` | 1 |
| `backend/` | 104 |
| `deploy/` | 3 |
| `docs/` | 241 |
| `frontend/` | 39 |
| `models/` | 107 |
| `qa/` | 11 |
| `reports/` | 3 |

The `models/` count includes ignored/untracked experimental and candidate binaries. It does not imply that all
models should be published.

### Exclude

- `.env` and every real environment file
- `.venv/`, `.venv312/`, `node_modules/`, `dist/`, caches
- `artifacts/`
- `data/raw/` and all raw corpora
- `new.zip`
- database files and SQLite files
- QA generated output, screenshots not approved, logs, test-results, and Playwright output
- experimental model binaries except the explicitly approved original Phase 3 artifact
- private keys and credentials
- generated deployment secrets

## 10. Repository identity

Existing documentation suggests repository name `airfare-price-estimation-sih26056`.
A previously checked proposed name `SIH26056-Airfare-Price-Estimation` was not resolvable as a public
repository through GitHub's public API, but no live authenticated repository check can be performed until `gh`
authentication succeeds.

## 11. Pending owner actions

1. Complete GitHub CLI authentication and confirm `gh auth status`.
2. Approve the final public file list in this report.
3. Approve or reject publication of `models/phase3/best_model.joblib`.
4. Approve dataset redistribution treatment and final dataset caveat.
5. Select a repository code licence or explicitly approve no licence.
6. Confirm repository owner and preferred repository name.
7. Confirm whether generated reports/screenshots may be published.
8. Review the 5 failing test result fix if desired; the suite is now passing.

## 12. No publication performed

No commit, repository creation, branch creation, remote creation, staging, push, or release was performed.
