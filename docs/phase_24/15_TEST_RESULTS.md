# Phase 24 — Test results

## 1. Backend

Command (from the repository root, Git Bash on Windows):

```bash
PYTHONPATH=. PYTHONIOENCODING=utf-8 ./.venv/Scripts/python.exe -m pytest backend/tests -q -rs
```

Result: **470 passed, 14 skipped** in 168.79 s (re-run during final verification, after the nullable-cell
fix in `_coerce_row` and the added regression test; ruff was also applied to the Phase 24 modules).

The 14 skips are the pre-existing PostgreSQL integration tests (`TEST_POSTGRES_URL` is not set); they are
skipped, not passed, and PostgreSQL behaviour remains **NOT VERIFIED** in this environment. Phase 23's
baseline was 443 passed / 14 skipped, so Phase 24 adds **26 passing tests** and no new skips.

### New Phase 24 tests

`backend/tests/test_phase24_study.py` (13 tests) — protocol and analysis guards:

* writes are refused outside `models/phase24`, `artifacts/phase_24`, `reports/phase24`;
* the Phase 3 model path is never a valid write target;
* the candidate grid is bounded per family, has unique ids and excludes unavailable libraries;
* optional libraries report `AVAILABLE` / `NOT AVAILABLE` with a version or an explicit reason;
* experiment ids are deterministic and configuration-sensitive;
* `extended_metrics` preserves every Phase 3 metric definition and adds the extras;
* the MAPE policy excludes zero actuals and counts them;
* segment metrics flag small groups instead of dropping them;
* the ensemble needs two members, averages by weight, and rejects zero total weight;
* blend weights are chosen from validation predictions only;
* ranking uses validation MAE and ignores test, and excludes failed experiments.

`backend/tests/test_phase24_research_api.py` (14 tests) — the read-only endpoints over a synthetic evidence
directory: no-promotion statement, `NOT AVAILABLE` passthrough, stage/status filters, experiment detail with
rank movement, 404 for unknown ids, comparison rows and ranking rule, segment small-sample flagging and
boolean coercion, **unevaluated `test_mae` cells serialised as `null` (not an empty string)**, 422 for an
unknown dimension, leaderboard contents, **503 when evidence is missing**, and one integration test against
the real recorded artifacts (skipped automatically if the study has not been run).

## 2. Frontend

```bash
cd frontend
npx vitest run        # 15 files, 91 tests, all passing
npm run typecheck     # clean (tsc -b --noEmit)
npm run build         # succeeded in 898 ms
```

Phase 23's baseline was 86 tests in 14 files; Phase 24 adds `ModelResearchPage.test.tsx` (5 tests) and
extends `AppShell.test.tsx` (17 navigation links). Total: **91 passed / 15 files**, zero failures.

Lint: `ruff check` over `backend/app/ml/experiments/phase24`, the research route/service/schema and
`backend/scripts/phase24` is **clean** (41 findings fixed during final verification). The wider repository
baseline is not clean (60 findings in `backend/app`, 112 in `src/`), which is pre-existing and untouched.

## 3. Study execution (not unit tests, but the checks that matter)

| Stage | Outcome |
| --- | --- |
| prepare | dataset sha256 matches; 300,153 rows; split 210,116/45,004/45,033; 0 group overlap; 20 features |
| baseline | reproduction PASS with delta 0.0000 on MAE, RMSE and R² |
| screen | 24/24 candidates completed in 339.6 s |
| finalize | 8/8 finalists completed in 482.5 s |
| ensembles | 1 blend, validation-only weights |
| freeze | 1 candidate frozen, **1 test evaluation** |
| cv | 2 models × 3 GroupKFold folds |
| report | comparison.csv (35 rows), 8 segment CSVs, bias_stability.csv, leaderboard.json, report.md |

## 4. Known gaps in verification

* The original Phase 24 run (this document) used component tests and `TestClient` only. Final verification
  closed both gaps: the page was opened in a real browser against the live API and all six endpoints were
  exercised over HTTP — see `docs/phase_24/19_FINAL_VERIFICATION_AND_CLOSURE.md`.
* Playwright is still not configured in this repository (no `playwright.config.*`, no E2E script in
  `frontend/package.json`), so browser checks are manual/scripted, not a regression suite.
* The repository-root `tests/test_validation.py` remains uncollectable because `pandera` is not installed —
  pre-existing, unrelated to Phase 24, and not modified.
