# File inventory

Machine-generated with sizes, SHA-256 prefixes and line-ending counts:
`artifacts/phase_18/evidence/file_inventory.txt`.

## New backend (8)
```
backend/app/schemas/batch.py
backend/app/services/batch_columns.py
backend/app/services/batch_parsing.py
backend/app/services/batch_validation.py
backend/app/services/batch_store.py
backend/app/services/batch_export.py
backend/app/services/batch_service.py
backend/app/api/routes/batch.py
```

## New tests / QA (6)
```
backend/tests/test_phase18_batch.py
frontend/src/pages/BatchPredictionPage.test.tsx
frontend/src/tests/fixturesPhase18.ts
qa/e2e/batch.spec.ts
qa/phase18_smoke.py
qa/bench_phase18_batch.py
```

## New frontend (8)
```
frontend/src/lib/download.ts
frontend/src/components/batch/status.tsx
frontend/src/components/batch/UploadStep.tsx
frontend/src/components/batch/PreviewStep.tsx
frontend/src/components/batch/ValidationStep.tsx
frontend/src/components/batch/ProgressStep.tsx
frontend/src/components/batch/ResultsStep.tsx
frontend/src/pages/BatchPredictionPage.tsx
```

## Modified (11)
```
backend/app/core/config.py
backend/app/core/middleware.py
backend/app/main.py
backend/requirements.txt
frontend/src/lib/api/types.ts
frontend/src/lib/api/endpoints.ts
frontend/src/lib/api/client.ts
frontend/src/App.tsx
frontend/src/components/layout/Sidebar.tsx
frontend/src/components/layout/AppShell.test.tsx
frontend/src/tests/server.ts
```

## Fixtures
`qa/e2e/fixtures/phase18_batch.csv` (2 predictable + 1 invalid row) and
`qa/e2e/fixtures/phase18_batch.xlsx` (same data, sheet `Input`, alias headers).

## Line endings
Existing files were patched CRLF-preserving; the inventory records CRLF/LF counts per file. New files
are LF. No file was reformatted wholesale.
