# 14 — Backup and Restore

## 14.1 What was backed up

```
artifacts/phase_23/backups/post_edit/…        25 files: every file Phase 23 created or edited
artifacts/phase_23/backups/PHASE23_IN_PLACE_EDITS.md
                                              the exact additive blocks inserted into the nine
                                              pre-existing files, so each can be reverted mechanically
artifacts/phase_23/evidence/model_hashes_baseline.txt   model hashes before implementation
artifacts/phase_23/evidence/model_hashes_final.txt      model hash after implementation (identical)
```

### Honest note on ordering

For the **nine pre-existing files** edited in place, the pre-edit bytes were not captured *before* the
edit. Every one of those edits is a pure insertion — no existing line was modified or deleted — and
`PHASE23_IN_PLACE_EDITS.md` records each inserted block verbatim, so removal is mechanical and cannot
affect surrounding code. The sixteen files Phase 23 created have no pre-edit state.

The database was not backed up by copying: it is a gitignored local SQLite file, and the migration is
additive, so the only schema change is the creation of three new tables.

## 14.2 Precise list of changed/added files

**Backend — added**
```
backend/alembic/versions/0004_phase23_fare_observations.py
backend/app/api/routes/data_intelligence.py
backend/app/schemas/data_intelligence.py
backend/app/database/observation_repository.py
backend/app/services/ingestion/__init__.py
backend/app/services/ingestion/normalization.py
backend/app/services/ingestion/quality.py
backend/app/services/ingestion_service.py
backend/tests/test_phase23_ingestion.py
backend/tests/test_phase23_data_quality.py
backend/tests/test_phase23_postgres.py
```
**Backend — edited in place (insertions only)**
```
backend/app/database/models.py    + JSON import, + 3 model classes (~200 lines appended)
backend/app/core/config.py        + Phase 23 settings block (21 lines)
backend/app/main.py               + import, tag, service wiring, body limits, rate prefix, router
backend/tests/test_phase9_schema.py   HEAD_REVISION → 0004_phase23_fare_observations (one line)
```
**Frontend — added**
```
frontend/src/pages/DataIntelligencePage.tsx
frontend/src/pages/DataIntelligencePage.test.tsx
frontend/src/tests/fixturesPhase23.ts
```
**Frontend — edited in place (insertions only)**
```
frontend/src/App.tsx                        + lazy import, + route
frontend/src/components/layout/Sidebar.tsx  + Database icon, + nav item
frontend/src/components/layout/AppShell.test.tsx  nav count 15 → 16, + new link assertion
frontend/src/lib/api/client.ts              + data-intelligence in needsApiKey
frontend/src/lib/api/endpoints.ts           + DATA const, + 9 typed wrappers
frontend/src/lib/api/types.ts               + Phase 23 type section (appended)
frontend/src/tests/server.ts                + 7 MSW handlers
```
**Docs / artifacts — added**: `docs/phase_23/*` (16 files), `artifacts/phase_23/*`.

Nothing in `src/` (the ML package), `models/phase3/`, `artifacts/phase_20/`, `artifacts/phase_22/`,
`docs/phase_3`…`phase_22`, `docker-compose`, `deploy/` or `config/` was modified.

## 14.3 Restore the code

```bash
# Inspect what Phase 23 added to a pre-existing file
less artifacts/phase_23/backups/PHASE23_IN_PLACE_EDITS.md

# Restore any file to its post-implementation state
cp artifacts/phase_23/backups/post_edit/backend/app/main.py backend/app/main.py

# Revert Phase 23 entirely
rm -rf backend/app/services/ingestion backend/app/services/ingestion_service.py \
       backend/app/api/routes/data_intelligence.py backend/app/schemas/data_intelligence.py \
       backend/app/database/observation_repository.py \
       backend/alembic/versions/0004_phase23_fare_observations.py \
       backend/tests/test_phase23_ingestion.py backend/tests/test_phase23_data_quality.py \
       backend/tests/test_phase23_postgres.py \
       frontend/src/pages/DataIntelligencePage.tsx \
       frontend/src/pages/DataIntelligencePage.test.tsx \
       frontend/src/tests/fixturesPhase23.ts
# then remove the blocks listed in PHASE23_IN_PLACE_EDITS.md from the nine edited files
```

## 14.4 Restore the database

The migration is reversible:

```bash
# Back up the SQLite file first (it is gitignored local state)
cp artifacts/dev_ui.db artifacts/dev_ui.db.bak

# Downgrade removes only the three Phase 23 tables
ALEMBIC_DATABASE_URL="sqlite:///./artifacts/dev_ui.db" \
  .venv/Scripts/python.exe -m alembic -c backend/alembic.ini downgrade 0003_phase12_16_integration

# Re-apply
ALEMBIC_DATABASE_URL="sqlite:///./artifacts/dev_ui.db" \
  .venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head
```

Verified on a throwaway database by
`test_migration_upgrade_and_downgrade_round_trip`: after downgrade the three tables are gone and
`prediction_history` remains; after upgrade they are back.

To remove only the demonstration rows but keep the tables:

```sql
DELETE FROM ingestion_row_issues;
DELETE FROM fare_observations WHERE source_provider = 'sample_schema_example';
DELETE FROM ingestion_jobs;
```

(No API endpoint deletes observations — deliberately. This is an operator-level action on a local
database.)

## 14.5 Restart the services (if they are not running)

```bash
# API (from the repo root)
PYTHONPATH=. .venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011

# Frontend
cd frontend && npm run dev -- --port 5175 --host 127.0.0.1
```
