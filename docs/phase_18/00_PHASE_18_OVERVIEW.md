# Phase 18 — Batch Dataset Prediction

## Purpose
Let a user upload a CSV/XLSX of itineraries, see exactly what will be predicted and why a row is
rejected, run the **same trained model** used by `POST /api/v1/predict`, and export the results.

## What was built
| Layer | Addition |
| --- | --- |
| Parsing | `backend/app/services/batch_parsing.py` — in-memory CSV/XLSX parsing with limits |
| Mapping | `batch_columns.py` — canonical inputs + documented aliases only |
| Validation | `batch_validation.py` — delegates every row to `FarePredictor.validate_payload` |
| Jobs | `batch_store.py` — bounded, expiring, owner-scoped in-process job store |
| Prediction | `batch_service.py` — file-order prediction, time cap, stats, distribution |
| Export | `batch_export.py` — CSV/XLSX with formula-injection guarding |
| API | `backend/app/api/routes/batch.py` — 11 endpoints under `/api/v1/batch-predictions` |
| UI | `frontend/src/pages/BatchPredictionPage.tsx` + 6 components under `components/batch/` |
| Tests | 37 backend, 4 frontend, 2 real-Chromium E2E journeys |
| Docs | this directory (00–18) |
| Evidence | `artifacts/phase_18/evidence/` |

## Deliberate design decisions
1. **No database persistence and no migration.** Uploaded datasets are transient user data; keeping
   them in PostgreSQL would create a retention problem with no product benefit. Jobs live in a
   bounded in-process store and expire after `BATCH_RETENTION_MINUTES`.
2. **No temporary files.** Bytes are decoded from memory (`BytesIO`), so there is nothing on disk to
   leak or forget to delete.
3. **Synchronous, not fake-async.** There is no Celery/Redis/queue. Upload+validate happens in the
   upload request; prediction is one bounded call. The UI says so.
4. **The model is never modified.** SHA-256 before and after:
   `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`.
5. **A fare column in the file is never a model input.** It is shown as ignored and may only be used
   for an explicitly requested post-prediction evaluation.

## Status
**COMPLETE WITH LIMITATIONS.** The feature works end to end and is verified; the limitations are
listed in `11_LIMITATIONS.md` and are properties of the deployment model, not hidden defects.
Deployment occurred: **NO**.
