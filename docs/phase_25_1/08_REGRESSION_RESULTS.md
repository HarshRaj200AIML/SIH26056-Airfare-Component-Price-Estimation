# Phase 25.1 — Regression Results

All commands run in the active workspace on this machine. Exact counts below.

## 1. Phase 25 / 25.1 focused tests

```
pytest backend/tests/test_phase25_reliability.py \
       backend/tests/test_phase25_reliability_api.py \
       backend/tests/test_phase25_1_audit.py -q
56 passed
```

- 45 Phase 25 tests (metrics, buckets, calibration, OOD, decisions, API contracts, backward
  compatibility, model-hash immutability).
- 11 new Phase 25.1 tests: served bounds reported verbatim, Phase 25 width labelled when no served
  bounds, schema accepts `source`/`route_context`, HB Business never HIGH, favourable slice carries
  weak route context, strong route has no weak context, unknown airline not HIGH, rare pair flagged
  and still served, missing calibration degrades safely, determinism, population reconciliation.

## 2. Full backend suite

```
PYTHONPATH=. PYTHONIOENCODING=utf-8 ./.venv/Scripts/python.exe -m pytest backend/tests -q -rs
526 passed, 14 skipped, 64 warnings in 97.01s
```

Baseline before 25.1 was 515 passed; the difference is the 11 new audit tests. The 14 skips are
PostgreSQL integration tests (`TEST_POSTGRES_URL` unset, server not installed — prohibited by the
brief). No test was skipped or weakened in 25.1.

One existing assertion was **strengthened**, not relaxed: the prediction-integration test previously
expected `3390.58 ± 1871.09`; it now requires the reliability bounds to equal the served
`lower_bound`/`upper_bound` exactly and to carry `source: served-phase3-conformal`.

## 3. Ruff

```
ruff check backend/app/ml/reliability backend/app/services/reliability_service.py \
           backend/app/services/prediction_service.py backend/app/schemas/reliability.py \
           backend/scripts/phase25_1 backend/tests/test_phase25_1_audit.py \
           backend/tests/test_phase25_reliability_api.py
All checks passed!
```

(One unused variable in the new audit script was found by ruff and removed.)

## 4. Frontend tests

```
cd frontend && npx vitest run
Test Files  17 passed (17)
     Tests  105 passed (105)
```

Phase 25 baseline was 104; the new test is the route-context disclosure in `ReliabilityPanel`.

## 5. TypeScript and build

```
npm run typecheck   → tsc -b --noEmit, clean
npm run build       → ✓ built in 743ms
```

## 6. Browser smoke tests

| Check | Result |
| --- | --- |
| `/route-reliability` desktop 1440×900 | loads, values match the API, no console errors, no overflow |
| `/route-reliability` mobile 390×844 | no overflow (verified in Phase 25; toolbar fix retained) |
| `/predict` → `/results` (HB Business) | fare ₹12,270.76, interval card and reliability panel identical, `LOW`, weak-route sentence, no overflow at 390 |
| Console | no errors (Vite HMR/info messages only) |

## 7. Playwright / E2E

**Not available.** No Playwright configuration, dependency entry, script or spec exists in the
repository. Reported as unavailable — not executed, not claimed.

## 8. Security checks

No SAST/DAST tool is configured. Manual review of the 25.1 diff: no new input surface, no new file
path parameter, no write path outside `artifacts/phase_25_1/`, no secrets, no absolute paths in
responses.
