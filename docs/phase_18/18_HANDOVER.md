# Phase 18 handover

## Status
**COMPLETE WITH LIMITATIONS.** All requested functionality is implemented and verified; limitations
are listed below and in `11_LIMITATIONS.md`. No production-readiness claim is made.

## 24-item handover checklist

1. **Feature implemented end to end** — CSV/XLSX upload → parse → map → validate → predict → results → export.
2. **Formats restricted** — `.csv` and `.xlsx` only; `.xls`, `.xlsm`, `.xlsb`, executables and archives rejected.
3. **Extension + content validation** — MIME is secondary and never trusted.
4. **Configurable, finite limits** — size, rows, columns, cell length, processing time, jobs, retention.
5. **Columns limited to the real model schema** — canonical names and documented aliases only.
6. **No fare/target column as a model input** — detected as ignored; override rejected.
7. **Downloadable template from the actual schema** — `GET /template` and the UI button.
8. **Row-level validation** — stable `row_number` and `source_row`; valid/warning/invalid with reasons.
9. **No silent row loss** — invalid rows remain in results, errors and exports.
10. **Prediction reuses the existing predictor/service** — `ModelService.predict` / `FarePredictor`.
11. **Feature ordering, model version and row order preserved.**
12. **Per-row interval returned**; never described as a guaranteed range.
13. **No invented confidence or fabricated predictions** — stats/histogram from real outputs only.
14. **Endpoints under `/api/v1/batch-predictions`** with existing auth, rate-limit and error conventions.
15. **Shared-key single-tenant honesty** — owner hash scoping, one 404 for missing/foreign/expired ids.
16. **Security controls** — size/extension/content checks, in-memory storage, random ids, workbook
    defence, rate limiting, no uploaded data in logs, formula-injection escaping on export.
17. **Frontend** — nav entry, five screens, stats/chart/table/pagination/search/sort, disclaimer.
18. **Dedicated backend tests** — 37 passed; full backend 311 passed, 10 skipped, 1 pre-existing failure.
19. **Frontend tests** — 5 new, 69 total passed; typecheck and build clean.
20. **Real-Chromium E2E** — 2 batch journeys passed against the local API, no mocked predictions.
21. **Performance benchmarks** — `benchmark_phase18.json` (500 rows ≈ 20 s, ~25 rows/s).
22. **Deployment occurred: NO.** No hosting, domain, TLS, cloud service, paid provider or external AI
    call on uploaded data. **No Git command was run.**
23. **Documentation and evidence** — docs 00–18 here; evidence, inventories, backups and model hash
    under `artifacts/phase_18/`.
24. **Model integrity preserved** — SHA-256 `da384bc6…6bf6f4` unchanged; canonical Economy estimate
    ₹3,390.58 (₹1,519.43–₹5,261.73) verified in tests, smoke and browser.

## Known limitations to carry forward
In-memory transient jobs (lost on restart, per-worker), synchronous prediction, in-process rate
limiting, shared-key rather than per-user identity, 5 MB/500-row defaults, unchanged model scope and
accuracy, no date/calendar modelling, and PostgreSQL/Redis/Docker/Caddy not exercised here.

## Where to start reading
`00_PHASE_18_OVERVIEW.md` → `02_ARCHITECTURE.md` → `06_API_REFERENCE.md` → `09_TESTING.md` →
`11_LIMITATIONS.md` → this handover.
