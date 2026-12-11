# 15 — Acceptance Report

## 15.1 Criteria

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Existing Phase 1–22 features remain functional | **PASS** | Full backend suite 443 passed / 14 skipped, exit 0; Phase 18 = 37, 19 = 35, 20 = 17, 21 = 21 passed; `/predict` explicitly re-tested after the change; frontend 86/86, typecheck and build exit 0. |
| 2 | Original Phase 3 model hash unchanged | **PASS** | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` before and after (`evidence/model_hashes_{baseline,final}.txt`); asserted by a test. No retrain, no artifact write, no pipeline edit. |
| 3 | Ingestion validation works | **PASS** | CSV and XLSX round trips; 19-rule engine; 31 ingestion + 27 quality tests; live preview of the sample file reported 5 accepted / 1 warning / 0 stored. |
| 4 | Duplicate detection works | **PASS** | In-batch and database duplicate detection plus a unique fingerprint constraint; re-import of the same file stored **0** rows and reported 6 duplicates; `test_reimport_is_idempotent`. |
| 5 | Timestamp semantics documented and enforced | **PASS** | `03_DATA_DICTIONARY.md` §timestamp semantics; four independent columns; `IMPOSSIBLE_ORDERING` / `FUTURE_OBSERVATION` / `COLLECTION_BEFORE_OBSERVATION` / `TIMESTAMP_ASSUMED_UTC`; tested. |
| 6 | Provider integration honest and permission-based | **PASS (capability)** / **BLOCKED (data)** | Adapter contract implemented, disabled until name + endpoint + credential are configured; `/providers` reports `live_data_available: false`; `/ingestions/provider` → 503 `PROVIDER_NOT_CONFIGURED`; no scraping, no invented API. |
| 7 | Historical observations can be stored and queried | **PASS** | 6 rows imported over real HTTP and queried by route, airline, cabin, provider, status, window and fare; route history returns points, monthly medians and a summary; 9 indexes. |
| 8 | API and frontend tests pass | **PASS** | 443 backend tests; 86 frontend tests; 4 page tests covering the honest-labelling and import flows. |
| 9 | Backend/frontend regression recorded | **PASS** | `11_TEST_RESULTS.md` with exact commands, counts, exit codes and log paths. |
| 10 | Documentation matches implementation | **PASS** | 16 reports written from the code as shipped, including the counts and the limitations; every endpoint, code and setting named in the docs exists. |
| 11 | No deployment or Git operation occurred | **PASS** | No `git` command, no publish, no cloud resource, no domain, no paid service, no infrastructure install. Only local migrations, local servers and local files. |

## 15.2 Exact counts

| Metric | Value |
|---|---|
| Backend tests collected | 457 |
| Backend passed / skipped / failed | **443 / 14 / 0** (exit 0) |
| New Phase 23 backend tests | 62 collected (58 pass, 4 PostgreSQL-skipped) |
| Frontend test files / tests | 14 / **86** passed (exit 0) |
| Typecheck / build | exit 0 / exit 0 |
| Ruff (Phase 23 files) | all checks passed |
| API operations (OpenAPI) | 64 paths (was 55) |
| New tables / indexes / migration | 3 / 9 on observations + 5 job + 2 issue / `0004_phase23_fare_observations` |
| Model SHA-256 | unchanged |

## 15.3 Remaining limitations (summary)

1. **No live provider data** — BLOCKED: no authorised endpoint/credential exists; the system says so
   instead of pretending.
2. **PostgreSQL NOT VERIFIED** — 4 (of 14 skipped) Phase 23 tests gated on `TEST_POSTGRES_URL`.
3. **`tests/test_validation.py` uncollectable** — pre-existing missing `pandera`; unrelated.
4. **Not verified**: concurrency race on the dedup constraint, browser-driven upload, load/soak,
   real historical outlier distribution.
5. **Deliberate**: model untouched and observation-unaware; no observation editing/deletion; fixed
   currency and cabin allow-lists; mixed-currency aggregates suppressed; synchronous import.

Full list with reasons: `13_LIMITATIONS.md`.

## 15.4 Decision

**Phase 23 is ACCEPTED — complete with documented limitations.** The data foundation, ingestion
pipeline, quality engine, persistence, APIs and UI all exist, are tested, and are honest about what
this deployment cannot do. Nothing was deployed and the Phase 3 model is bit-identical.

## 15.5 Recommendation for Phase 24 (not started)

Only two things are needed to turn this foundation into data intelligence:

1. **Obtain one authorised source.** Either a provider API with written permission (set
   `FARE_PROVIDER_NAME` / `FARE_PROVIDER_API_ENDPOINT` / `FARE_PROVIDER_API_KEY`) or a licensed
   historical fare dataset in the documented CSV/XLSX shape.
2. **Run the PostgreSQL verification** (`TEST_POSTGRES_URL=…`) and, if concurrent imports are expected,
   add a two-request race test.

Then, and only after a real observation window exists, consider: observation-backed research features
(route-level trend context clearly separated from model estimates), a scheduled collection job, and
finally a *separate* model experiment that may use departure dates — strictly outside the Phase 3
artifact, with the Phase 20 selection guards repeated. Do not inject calendar features into the
original model, and do not relabel imported history as live pricing.
