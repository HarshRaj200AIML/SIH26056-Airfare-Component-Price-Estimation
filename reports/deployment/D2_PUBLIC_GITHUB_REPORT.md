# D2 Public GitHub Repository Report

Audit date: 2026-12-11

## Status

**BLOCKED**

D2 preparation is complete as far as local inspection permits, but public publication cannot proceed because this
workspace has no GitHub remote or authenticated GitHub CLI session.

## Repository preparation

- Existing Git repository: **present**
- Existing remote: **none configured**
- Proposed public repository name: `SIH26056-Airfare-Price-Estimation`
- Proposed owner: `freebuff`
- Availability probe: GitHub returned HTTP 404 for `https://github.com/freebuff/SIH26056-Airfare-Price-Estimation`,
  indicating the repository name is not currently occupied or is not publicly visible.
- Git identity currently configured:
  - name: `SIH26056 QA`
  - email: `sih26056@example.invalid`
- This placeholder identity is not suitable for a public project commit.

## Secret scan

- A focused secret-pattern scan found no real `.env`, private-key, GitHub-token, AWS-key, or credential material.
- Matches were limited to:
  - test-fixture API keys,
  - placeholder/example secret names,
  - CI reference variables,
  - documentation describing intentionally disposable test credentials.
- These findings do not contain a publishable real secret.
- `.env`, private keys, PEM files, databases, virtual environments, model binaries, raw data, and build output are
  ignored by `.gitignore`.
- Tracked environment files found by D1 are templates/examples only.

Classification: **READY_WITH_LIMITATIONS** for the secret-safety portion.

## Data and model rights

- Existing dataset licence report records the primary corpus as CC0/Public Domain.
- The report also records that the scraper/OTA provenance makes blanket commercial redistribution a caveat.
- The raw dataset is currently ignored and is not tracked.
- The report explicitly recommends not republishing the raw file as a repository artifact.
- No repository-level code licence has been selected by the owner.

Classification: **REQUIRES_USER_ACTION** — approve repository redistribution terms and select a code licence before
public publication.

## Large files

- `new.zip` is 251.746 MB and is untracked.
- The 24.683 MB raw CSV is ignored.
- Model binaries are ignored by `.gitignore`.
- The generated D1/D2 reports are the only deployment report files added so far.

No GitHub 100 MB tracked-file issue was identified for the proposed public source set.

## Publication blockers

1. GitHub CLI (`gh`) 2.106.1 is now installed, but no successful GitHub authentication status was established.
2. GitHub device authorization was initiated and timed out/could not be confirmed by D2.
3. No Git remote is configured.
4. Git identity is placeholder QA identity.
5. Repository owner and public visibility are not yet confirmed by a live authenticated create operation.
6. Code licence remains owner-selected.

## Explicitly not performed

- No commit was created.
- No files were staged.
- No remote was added or changed.
- No force push or destructive Git operation was used.
- No public repository was created.
- No credentials or secrets were requested or exposed.
