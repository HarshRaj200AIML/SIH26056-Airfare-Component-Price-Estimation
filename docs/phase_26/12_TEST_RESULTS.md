# 12 — Test results

All commands below were executed on 2 December 2026 in this workspace. Counts are copied from the
command output; nothing here is inferred from earlier phases.

## Backend

Command:

```bash
PYTHONPATH=. PYTHONIOENCODING=utf-8 ./.venv/Scripts/python.exe -m pytest backend/tests -q -rs
```

| Result | Count |
|--------|-------|
| Passed | **556** |
| Failed | **0** |
| Skipped | **14** |
| Duration | 100.12 s |

The 14 skips are all PostgreSQL tests that require `TEST_POSTGRES_URL`; no PostgreSQL server is
available in this workspace. They are skipped by an explicit environment guard, not by a failure.
Baseline before Phase 26 was 526 passed / 14 skipped; Phase 26 adds 30 passing tests.

Phase 26 subset:

```bash
... -m pytest backend/tests/test_phase26_temporal.py -q
# 30 passed
```

Phase 26 + Phase 25 + Phase 25.1 regression subset: 68 passed.

### What the Phase 26 tests cover

| Area | Tests |
|------|-------|
| Statistics | non-finite handling, empty sample returns nulls, quartiles/IQR, sample σ, outlier counted without removal, trimmed summary, thin-sample flag, comparison label gate |
| Booking buckets | inclusive boundaries, all seven bands, counts sum to n, shares, empty bucket visible, negative/out-of-range days excluded, adjacent IQR overlap |
| Analytics | row-count conservation, duplicates disclosed, every distribution dimension populated, airline labels restricted to the allowed vocabulary, route join to Phase 25 evidence |
| Service | missing artifact raises, pagination/sorting/search, 404/422 inputs, cabin selection, combined filter rejection |
| API | all ten endpoints, cabin/airline filters, route detail incl. LOW route, invalid sort, limit bounds, unknown values, 503 on missing evidence, POST 405 |
| Real evidence | model hash + canonical prediction match, 300,153 rows, 1–49 days, 30 routes, capability code, bucket counts sum, experiments not active and not promoted |
| Compatibility | prediction endpoint still returns an estimate inside its interval |

## Frontend

Command: `cd frontend && npx vitest run`

| Result | Count |
|--------|-------|
| Test files | **18 passed** |
| Tests | **113 passed** |
| Failures | **0** |
| Duration | ~14–30 s depending on worker warm-up |

Baseline before Phase 26 was 105 tests across 17 files. Phase 26 adds 8 tests in one new file and
updates the existing sidebar count assertion (18 → 19 links).

### Dashboard tests

Overview cards and capability badge; the two distribution charts and grouped tables; booking-window
table, interpretation text and cabin filter; route table with LOW disclosure and the detail panel;
empty state for a route search; experiment table labelled Experimental plus calibration coverage;
the timestamp limitation notice; and the API error state with retry.

## TypeScript and build

| Check | Result |
|-------|--------|
| `npm run typecheck` (`tsc -b --noEmit`) | clean, no output |
| `npm run build` | ✓ built in **1.08 s**; `TemporalIntelligencePage` chunk 44.63 kB (11.27 kB gzip) |

## Lint

```bash
./.venv/Scripts/python.exe -m ruff check <phase 26 paths>
# All checks passed!
```

## Browser verification

| Check | Result |
|-------|--------|
| Live page `http://127.0.0.1:5175/temporal-intelligence` | Renders with real evidence |
| All seven section requests | HTTP 200 |
| Console errors | none |
| Desktop 1440 px | No horizontal page overflow (`scrollWidth` 1425) |
| Mobile 390 px | No horizontal page overflow (`scrollWidth` 375) |
| Charts | Three Recharts surfaces render; booking-window composed chart shows median, P25/P75, counts |
| Weak route | Hyderabad–Bangalore listed first by MAE with LOW badge and warning panel |

Screenshots: `artifacts/phase_26/dashboard-desktop-2.png`,
`artifacts/phase_26/dashboard-mobile.png` (plus earlier captures in the same directory).

## Not available

| Check | Status |
|-------|--------|
| Playwright / E2E | **NOT AVAILABLE** — no `frontend/playwright.config.*`, no Playwright dependency in this repo |
| PostgreSQL integration tests | **SKIPPED** — `TEST_POSTGRES_URL` unset, no server authorized in this workspace |
| Screen-reader audit | not performed; accessibility was checked structurally (landmarks, table captions, labelled controls, `aria-busy` loading) |

## Claims discipline

Tests prove the code paths and the artifacts' shape and internal consistency. They do not prove that
any forecast is accurate — there is no forecast — and they do not turn R² into accuracy.

Continue with `13_SECURITY_AUDIT.md`.
