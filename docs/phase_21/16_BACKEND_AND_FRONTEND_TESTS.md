# 16 — Backend and Frontend Tests

## Dedicated Phase 21 backend suite

Command:

```bash
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe -m pytest backend/tests/test_phase21_model_evaluation.py -q
```

Result: **21 passed**, exit **0**. The 21 tests cover:

1. Overview endpoint and active/best status.
2. All five models and statuses.
3. Exact metric consistency with `model_comparison.csv`.
4. Route evaluation.
5. Airline evaluation.
6. Cabin evaluation and the +4.6898% Economy regression.
7. Residual endpoint and unavailable raw-chart flags.
8. Experiment history being recorded, not live.
9. Limitations/dataset fingerprint.
10. Pagination offsets.
11. Sorting.
12. Search filtering.
13. Invalid query parameters (422).
14. Public read-only access + rate limiting.
15. Missing artifact handling (503).
16. No path/secret leakage.
17. No model load/training.
18. No candidate loading (joblib monkeypatched to raise).
19. Selection guards/no eligible candidate.
20. Phase 20 selection record unchanged.
21. Service fails closed when evidence is absent.

The full log is `artifacts/phase_21/logs/phase21_backend.log` (from the dedicated run; the final consolidated run is `backend_full.log` plus the focused logs).

## Full backend suite

```bash
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe -m pytest backend/tests -q
```

Result: **384 passed, 10 skipped, 1 failed**, exit **1** (56.79 s).

The failure is the documented pre-existing Phase 20 failure:

```text
FAILED backend/tests/test_model_loading.py::test_model_info_has_no_paths_or_secrets
```

Root cause: the legacy model card's `_known_weaknesses()` reads `reports/phase3/bias_by_cabin.csv` and `reports/phase3/error_by_route.csv`; both files are absent from this workspace, so the known-weaknesses list is empty and the test fails. Phase 21 did not modify those reports and did not weaken the test. This is reported, not hidden.

The skipped count is the PostgreSQL integration suite (no PostgreSQL server available). No Phase 21 test is skipped.

## Focused regression suites

| Suite | Result | Exit | Log |
|---|---:|---:|---|
| Phase 18 batch | 37 passed | 0 | `phase18_backend.log` |
| Phase 19 explanations | 35 passed | 0 | `phase19_backend.log` |
| Phase 20 optimization | 17 passed | 0 | `phase20_backend.log` |

## Frontend tests

```bash
cd frontend
npm run test:run
```

Result: **82 passed in 13 files**, exit **0**. The dashboard file contributes **10 passed**:

- active model/five models/status;
- charts and accessible names;
- route/airline/cabin sections + Economy regression;
- residuals + unavailable states;
- experiment history;
- dataset limitations;
- overview API error;
- empty route state;
- route search request;
- accessibility/captioned tables.

Log: `artifacts/phase_21/logs/frontend_tests.log`.

## Typecheck and build

```bash
cd frontend
npm run typecheck
npm run build
```

Both exit **0**. Build output includes `ModelEvaluationPage-*.js` at 55.81 kB / 13.78 kB gzip.

## Test-change note

One existing frontend test changed: `AppShell.test.tsx` expected 14 navigation links and now expects 15, with an added assertion that the Model evaluation link points to `/model-evaluation`. This is a required navigation change, not a weakened assertion; all existing link assertions remain. No backend test was weakened or skipped.

## No model training in tests

The dashboard tests call only GET endpoints and monkeypatch `joblib.load` to fail. The full backend suite still exercises the normal prediction/model tests separately; Phase 21 does not touch the training pipeline.
