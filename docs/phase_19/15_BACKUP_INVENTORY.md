# Phase 19 — Backup Inventory

Every pre-existing file that Phase 19 modified was copied before editing to:

```
artifacts/phase_19/backups/20261127_153551/
```

| Original path | Backup |
|---|---|
| `backend/app/core/config.py` | `backend/app/core/config.py` |
| `backend/app/main.py` | `backend/app/main.py` |
| `backend/app/api/routes/batch.py` | `backend/app/api/routes/batch.py` |
| `backend/app/services/batch_service.py` | `backend/app/services/batch_service.py` |
| `backend/app/services/model_service.py` | `backend/app/services/model_service.py` |
| `frontend/src/pages/ExplainPage.tsx` | `frontend/src/pages/ExplainPage.tsx` |
| `frontend/src/pages/ExplainPage.test.tsx` | `frontend/src/pages/ExplainPage.test.tsx` |
| `frontend/src/tests/server.ts` | `frontend/src/tests/server.ts` |
| `frontend/src/lib/api/types.ts` | `frontend/src/lib/api/types.ts` |
| `frontend/src/lib/api/endpoints.ts` | `frontend/src/lib/api/endpoints.ts` |

Files created by Phase 19 (schemas, services, routes, tests, fixtures, E2E spec, docs) had no
pre-existing version and therefore no backup.

## Restore procedure

Copy a backup back over its original path. Do not restore the whole directory blindly: the files are
independent and the Phase 19 tests/fixtures expect the new contracts. Restoring any backend file also
requires deleting `backend/app/__pycache__` and restarting the API so Python reloads the module.

## Line endings

The modified TypeScript/TSX files are CRLF, matching the originals. New source files were normalised
to CRLF as well. Python and Markdown files use LF.

## Integrity

Sizes for every backup are recorded in `artifacts/phase_19/evidence/backup_inventory.json`. The model
artifact was never modified and is not part of this backup set; its integrity is covered by
[16_MODEL_INTEGRITY.md](16_MODEL_INTEGRITY.md).
