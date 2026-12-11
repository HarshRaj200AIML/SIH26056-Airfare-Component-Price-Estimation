# Requirements traceability

| Requirement | Implementation | Verification |
| --- | --- | --- |
| Upload CSV and XLSX only | `batch_parsing.SUPPORTED_EXTENSIONS` | `test_rejected_files`, smoke |
| Reject `.xls`, `.xlsm`, executables, archives | extension allowlist + content check | `test_rejected_files` |
| Validate content, MIME secondary | `_parse_csv` / `_parse_xlsx`, `ALLOWED_MIME_TYPES` warning | `test_mime_type_is_secondary_to_the_checked_content` |
| Configurable size/row/column/cell/time/job limits | `Settings.batch_*` | `test_limits_are_configured_and_finite`, `test_configured_limits_are_enforced` |
| Template from the real schema | `template_header()` + `template_rows(predictor)` | `test_template_columns_are_the_real_model_schema` |
| Columns only from the model schema | `MODEL_INPUTS`, `ALIASES` | `test_column_mapping_reports_missing_and_ignores_fare_column` |
| No target/fare column as a model input | `FARE_COLUMNS`, override rejection | `test_mapping_override_rejects_a_fare_column` |
| Row-level validation with stable numbers | `validate_dataset`, `row_number`/`source_row` | `test_csv_upload_reports_every_row_in_file_order` |
| Valid / Warning / Invalid + reasons | `VALID/WARNING/INVALID`, `issues[].code` | same test, `test_errors_endpoint_lists_reasons_not_rows_to_hide` |
| Never silently discard rows | every data row retained in results/export | `test_invalid_rows_are_skipped_but_kept` |
| Reuse existing predictor/service | `ModelService.predict`, `validate_payload` | `test_batch_prediction_matches_the_single_prediction_endpoint` |
| Preserve feature ordering, version, row order | predictor `MODEL_FEATURES`; rows stored in order | parity test |
| Per-row interval | predictor conformal output stored per row | parity test |
| No invented confidence or guaranteed range | `INTERVAL_NOTE`, no confidence field | export/UI copy checks |
| Endpoints under `/api/v1/batch-predictions` | `routes/batch.py` | API tests |
| Auth/rate-limit/error conventions | `require_api_key`, rate-limit prefix, `AppError` | errors tested; middleware unchanged for other paths |
| Owner-scoped jobs, id probing defence | `owner_key_for`, one 404 message | `test_jobs_are_owner_scoped_and_deleted`, `test_unknown_job_ids_share_one_message` |
| App-controlled storage, random ids | in-memory store, `uuid4().hex` | store tests / inspection |
| Zip-bomb / corrupt workbook defence | read-only openpyxl, row/column/size caps | corrupt-file and limit tests |
| Cleanup on success and failure | no files; TTL + cap + delete endpoint | `test_jobs_are_owner_scoped_and_deleted` |
| No uploaded data in logs | log lines carry counts/ids only | code inspection |
| CSV UTF-8, XLSX with metadata sheet | `build_csv`, `build_xlsx` | `test_xlsx_export_has_predictions_invalid_rows_and_metadata` |
| Formula-injection escaping | `guard_text` on every text cell | `test_csv_export_guards_formula_injection`, XLSX cell check |
| Five frontend screens | upload/preview/validation/progress/results | `BatchPredictionPage.test.tsx`, E2E |
| Nav entry | Sidebar “Batch prediction” → `/batch` | `AppShell.test.tsx` |
| Disclaimer | upload/results/export metadata | tests + E2E copy assertion |
| Dedicated backend tests | `backend/tests/test_phase18_batch.py` | 37 passed |
| Frontend tests | `BatchPredictionPage.test.tsx` | 4 passed |
| Real-Chromium E2E, no mocked predictions | `qa/e2e/batch.spec.ts` | 2 passed |
| Performance benchmarks | `qa/bench_phase18_batch.py` | `benchmark_phase18.json` |
| Docs 00–18 + evidence | this directory / artifacts | review |
| Backups before edits | `artifacts/phase_18/backups/20261127_123436/` | `backup_inventory.txt` |
| Model byte-identical | hash before/after | `model_hash.txt` |
| No deployment | none performed | handover item 22 |
