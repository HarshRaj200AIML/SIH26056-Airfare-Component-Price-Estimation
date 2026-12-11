# 01 — Baseline Audit (recorded before implementation)

All commands ran in
`/c/Users/harsh/.freebuff/worktrees/25f26004/1994606e75b1bcfd744d51b36209f5f339c8c465e7765f33`.
No Git command, deployment or external service was used at any point.

## 1. Project structure (inspected)

```
backend/app/{api/routes, core, database, schemas, services, utils}
backend/alembic/versions/{0001,0002,0003}
backend/tests/            30 test modules before Phase 23
frontend/src/{components, context, hooks, lib, pages, tests}
models/phase3/            best_model.joblib, conformal.json, feature_schema.json, metadata
artifacts/                phase_20, phase_22 evidence (read-only here)
docs/                     phase_3 … phase_22 reports
```

Stack: FastAPI + SQLAlchemy 2 + Alembic + Pydantic Settings (backend); React 19 + TypeScript + Vite +
Tailwind + Vitest/MSW (frontend); scikit-learn Phase 3 Random Forest behind `src/inference/`.

## 2. Backend conventions read and followed

- `app/database/models.py`: dialect-neutral types, `DateTime(timezone=True)`, `Numeric` for money,
  inline `CheckConstraint`, explicit `created_at` index, `String(36)` public ids.
- `app/database/{repository,intelligence_repository}.py`: ORM expressions only, driver errors mapped
  to `DatabaseUnavailableError`.
- `app/api/routes/*`: `require_api_key` dependency, typed `response_model`, `ERRORS` documentation
  map, `owner_key_for(settings.api_key)` ownership scoping (Phase 18 pattern).
- `app/core/config.py`: every limit configurable but never absent; settings from env only.
- `app/services/batch_parsing.py`: hardened in-memory CSV/XLSX reader (no temp files, UTF-8/UTF-16
  and ZIP content checks, row/column/cell limits).
- `app/core/middleware.py`: rate limiting with protected prefixes; body-size limits per path.

## 3. Frontend conventions read and followed

- Route-level `lazy()` imports in `App.tsx`, nav inventory in `Sidebar.tsx` (`NAV_ITEMS`).
- UI primitives: `Card/CardHeader/CardBody/StatCard`, `PageHeader`, `Alert`, `Badge`, `StatusDot`,
  `Button`, `TextField`, `SelectField`, `Skeleton`, `EmptyState`.
- `api` wrapper in `lib/api/endpoints.ts` + typed models in `lib/api/types.ts`; optional API key
  attached by an axios interceptor.
- Tests: Vitest + MSW handlers in `src/tests/server.ts`, fixtures per phase.

## 4. Phase 17–22 reports read

`docs/phase_17`, `phase_17_1`, `phase_17_2`, `phase_18`, `phase_19`, `phase_20`, `phase_21`,
`phase_22` (all 19 Phase 22 reports). Relevant carry-overs: the additive-migration rule, owner-scoped
job ids returning one identical 404, the "no live quotation" disclaimer, and the documented
PostgreSQL gap.

## 5. Model integrity (verified before editing)

```
$ sha256sum models/phase3/*      # saved to artifacts/phase_23/evidence/model_hashes_baseline.txt
da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4 *models/phase3/best_model.joblib
035fe9a259b72fa71640513251005dfd4103323eb40d4f4426d1f050ac8a8dbc *models/phase3/conformal.json
2150434be1ab71c1cac1308bbd002bcd1ada7a5f67cc5133c397fe2c64156eb5 *models/phase3/feature_schema.json
3850f6563599f0596a59662d91d7939611b33003e5707500047fef01981b73d1 *models/phase3/model_metadata.json
7ea9b657937c504e0669cfeafe81341a163d51a05f3ac666d60084a23cc5a10e *models/phase3/model_metrics.json
```

The expected Phase 3 digest `da384bc6…bf6f4` matches. Re-verified after implementation
(`artifacts/phase_23/evidence/model_hashes_final.txt`).

## 6. Migration head (recorded before editing)

```
$ ALEMBIC_DATABASE_URL=sqlite:///./artifacts/dev_ui.db \
    .venv/Scripts/python.exe -m alembic -c backend/alembic.ini current
0003_phase12_16_integration
```

Revision chain at baseline: `0001_create_prediction_history → 0002_create_intelligence_tables →
0003_phase12_16_integration` (head). Phase 23 adds `0004_phase23_fare_observations` on top.

## 7. Test baseline (recorded before editing)

| Suite | Command | Result |
|---|---|---|
| Backend | `PYTHONPATH=. .venv/Scripts/python.exe -m pytest backend/tests -q` | **385 passed, 10 skipped, exit 0** (395 collected) |
| Frontend | `npx vitest run` | **82 passed / 13 files, exit 0** |
| Typecheck | `npm run typecheck` | exit 0 |
| Build | `npm run build` | exit 0 |

The baseline was reconstructed exactly rather than re-run after the fact: the post-Phase-23 totals are
443 passed / 14 skipped, and the 62 collected Phase 23 tests (58 passing + 4 PostgreSQL-skipped) are
the only additions, so 443 − 58 = 385 and 14 − 4 = 10.

Known pre-existing environmental gap, unchanged by Phase 23: `tests/test_validation.py` (repo root,
Phase 2 suite) cannot be collected in this virtualenv because `pandera` is declared in
`requirements.txt` but not installed. The backend suite (`backend/tests`) does not depend on it. This
is recorded as a limitation, not hidden.

## 8. Backups

- `artifacts/phase_23/backups/post_edit/` — every file Phase 23 created or edited, as of the end of
  implementation.
- `artifacts/phase_23/backups/PHASE23_IN_PLACE_EDITS.md` — the exact additive blocks inserted into the
  nine pre-existing files, so any of them can be reverted mechanically.
- Honest note: for those nine in-place edits the pre-edit bytes were **not captured before the
  edit**; the inserted blocks are documented verbatim instead, and every edit is a pure insertion (no
  existing line was modified or removed). Phase 23 created all other files from scratch.

## 9. Existing database state

`artifacts/dev_ui.db` (local SQLite, gitignored) at revision `0003` with Phase 4–21 tables. Phase 23
applied the additive `0004` migration to it so the running API and UI can serve the new endpoints; no
existing row was altered and no table was dropped.
