# Airfare Price Estimation — SIH 2026 (Problem Statement SIH26056)

Regression-based airfare price estimation: estimate a fare from route, airline, travel date, journey
duration and booking-window features; compare models on MAE / RMSE / R²; expose feature importance;
serve an interactive estimator.

**Status**

| Phase | Scope | State |
|---|---|---|
| 1 | Problem analysis, requirements, feasibility, architecture, DB/API design | ✅ complete (`docs/00`–`docs/14`) |
| 2 | Dataset acquisition, data engineering, quality audit, leakage audit, ML-ready dataset | ✅ complete, 14/14 gates, 34 tests passing |
| 3 | Regression modelling, model comparison, feature importance | ✅ complete — Random Forest `phase3-v1.0.0`, test MAE ₹2,613.28, R² 0.9531, SHAP + conformal intervals |
| 4 | FastAPI service, SQLAlchemy/Alembic, PostgreSQL | ✅ complete — 12 OpenAPI paths, 43 modules |
| 5 | React 19 + TypeScript frontend, 7 routes | ✅ complete — real backend integration, responsive UI |
| 6 | End-to-end integration & QA | ✅ complete — **READY FOR STAGING** ([`docs/phase_6/`](docs/phase_6/README.md)) |

Phase 2 produced **no trained model** and claims **no accuracy metric**; modelling happened in Phase 3,
whose metrics are quoted from the served artifacts (`/api/v1/model-info`), never re-estimated.

---

## Phase 6 status in one screen

| Item | Result |
|---|---|
| Automated tests executed | **262 passing, 0 failures** (69 Phase 2/3 · 110 backend · 42 frontend · 41 API contract) |
| Backend line coverage | 93.6 % |
| PostgreSQL | Verified on a real 16.2 server (8/8 integration tests); fixed an Alembic bug that silently discarded all DDL |
| Browser journeys | 5/5 in Chromium against the PostgreSQL-backed API, 0 console errors |
| Performance | `/predict` p50 35 ms at 1 user (Phase 4 baseline 35.4 ms); 72 req/s aggregate at 50 users, 0 errors, 93 % of one core |
| Accessibility | axe-core: 109 contrast nodes → **0 violations**; manual keyboard/dialog/chart checks documented |
| Security | ruff clean · bandit 0/34 files · npm audit 0 · 1 runtime advisory deferred with rationale |
| Docker | `docker compose config` valid; image build/run **BLOCKED** (daemon permission denied in the sandbox) |
| Cross-browser | Chromium only; Firefox/WebKit **BLOCKED** (missing system libraries) |
| Decision | **READY FOR STAGING** — see [`docs/phase_6/phase_6_final_report.md`](docs/phase_6/phase_6_final_report.md) |

Known limitations are documented rather than hidden: no user accounts (shared API key, single history
namespace), in-process rate limiting, single worker, no frontend image, no CSP, and the ML limits from
Phase 2/3 (no departure date, no chronological evaluation).

---

## Phase 6 — how to run the checks

```bash
# PostgreSQL (bundled binaries, no root needed)
PGBIN=./.venv/lib/python3.12/site-packages/pgserver/pginstall/bin
$PGBIN/pg_ctl -D /tmp/pgdata_phase6 -o "-h 127.0.0.1 -p 5433 -k /tmp/pgdata_phase6" -l /tmp/pg_phase6.log start

./.venv/bin/pytest tests -q                       # 69
TEST_POSTGRES_URL="postgresql+psycopg2://airfare:airfare@127.0.0.1:5433/airfare_test" \
  ./.venv/bin/pytest backend/tests -q --cov=backend.app   # 110
cd frontend && npx tsc --noEmit && npx vitest run && npm run build && cd ..   # 42 + build

bash qa/start_servers.sh start && ./.venv/bin/python qa/api_contract.py       # 41 checks
bash qa/start_servers.sh stop
bash qa/restart_api.sh pg && bash qa/run_load.sh 30s                          # load scenarios
```

Full report set: [`docs/phase_6/README.md`](docs/phase_6/README.md).

---

## Phase 2 in one screen

| Item | Value |
|---|---|
| Corpus | Kaggle *Flight Price Prediction* (owner **Shubham Bathwal**, licence **CC0: Public Domain**) |
| Raw file | `data/raw/kaggle_flight_price_prediction_2022.csv` · 24,683,279 bytes |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |
| Rows × columns | 300,153 × 12 (publisher states 300,261 — a 108-row difference is recorded, not reconciled) |
| Missing cells | 0 |
| Exact duplicate rows | 0 |
| Feature dataset | 300,153 × 42 (27 columns in the model allowlist, target `price`) |
| Split (group-disjoint) | train 210,116 · validation 45,004 · test 45,033 |
| Booking window | `days_left` 1–49, all 300,153 rows, 49 distinct values |
| Booking-window signal | incremental **R² 0.0710** over route×cabin×airline×duration cell means |
| Quality score | 65/100 (grade C) — driven by two **structural** gaps, not dirty data |

**Two findings that shape Phase 3**

1. The corpus has **no `departure_date`** (and no booking timestamp). The Phase 1 chronological
   protocol is therefore unsupported; the split falls back to a deterministic, group-disjoint
   70/15/15 with whole itineraries kept intact, and no forward-in-time claim may be made.
   Calendar/seasonal features **cannot be trained** on this corpus.
2. The booking window is genuinely informative: fares rise as departure approaches
   (within-itinerary Spearman ρ median **−0.5507**, negative in 224 of 235 groups).

Read [`docs/phase2_completion.md`](docs/phase2_completion.md) for the gate table and the formal
scope-reduction recommendation.

---

## Quickstart

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.lock.txt    # exact versions; requirements.txt for ranges

python -m src.acquisition.download_dataset --url <mirror-url> --name kaggle_flight_price_prediction_2022.csv
python -m src.acquisition.dataset_manifest                     # manifest + SHA-256
python -m src.run_pipeline                                     # verify → inspect → clean → validate
                                                               # → features → split+leakage → export → report
./.venv/bin/python -m pytest tests -q                          # 34 tests
```

The pipeline is idempotent, refuses to run if the raw file's hash no longer matches the manifest, and
never overwrites the raw copy without `--force`. `AIRFARE_DATA_ROOT` and `config/pipeline.yaml`
control paths and thresholds.

---

## Repository map

```
├── README.md
├── requirements.txt / requirements.lock.txt
├── config/pipeline.yaml              # paths, dataset metadata, cleaning bounds, split protocol
├── data/
│   ├── raw/                          # immutable corpus (git-ignored)
│   ├── external/  interim/           # staging + intermediate artefacts (git-ignored)
│   ├── processed/cleaned_flights.parquet + outlier_flags.parquet + data_dictionary.csv
│   ├── features/feature_dataset.parquet + feature_allowlist.csv
│   ├── splits/{train,validation,test}.parquet + *_manifest.json (row-id hashes)
│   └── manifests/dataset_manifest.json + pipeline_status.json
├── notebooks/01…05                   # thin, reproducible wrappers over the artefacts
├── src/
│   ├── acquisition/                  # download + manifest/hash verification
│   ├── data_processing/              # cleaning, profiling, missing values, duplicates, outliers
│   ├── features/                     # temporal (guarded), route, flight, build_features
│   ├── validation/                   # schema, rule validation, leakage/split audit, booking window
│   ├── reporting/                    # figures, HTML report, markdown report generator
│   └── run_pipeline.py               # single entry point
├── tests/                            # cleaning, features, validation, leakage
├── reports/{figures,data_quality,eda,leakage}/
└── docs/                             # Phase 1 design set + Phase 2 data documents
```

---

## Documentation index

**Phase 2 (data engineering)**
- [`docs/dataset_acquisition.md`](docs/dataset_acquisition.md) — provenance, mirrors, hashes, what the corpus lacks
- [`docs/dataset_licence_report.md`](docs/dataset_licence_report.md) — CC0, scraping caveat, compliance checklist
- [`docs/data_quality_report.md`](docs/data_quality_report.md) — scorecard, missingness, duplicates, outliers
- [`docs/eda_report.md`](docs/eda_report.md) — fare/cabin/airline/route/duration/booking-window analysis
- [`docs/feature_engineering.md`](docs/feature_engineering.md) — features created, excluded, encoding plan
- [`docs/leakage_report.md`](docs/leakage_report.md) — protocol feasibility, split summary, checks
- [`docs/booking_window_feasibility.md`](docs/booking_window_feasibility.md) — the decision-critical analysis
- [`docs/ml_ready_dataset.md`](docs/ml_ready_dataset.md) — artefacts, target, split reproducibility
- [`docs/phase2_completion.md`](docs/phase2_completion.md) — gates, dimensions, limitations, Phase 3 decision
- `reports/data_quality/data_quality_report.html` — the human-readable report with all figures

**Phase 1 (design)**
- `docs/00-project-documentation.md` — abstract, objectives, scope, SRS digest, tech-stack justification
- `docs/01`–`docs/14` — problem analysis, market research, FR/NFR, feasibility, ML strategy,
  architecture, DB design, API spec, security/ethics, risk, roadmap, repo foundation, checklist
- `docs/SOURCES.md` — every external claim with its URL

---

## Honesty rules this repository follows

- No fabricated rows, timestamps, dates or statistics. Where a column is absent, the pipeline says so
  and skips the feature instead of inventing it.
- Every number in every document is an output of `src.run_pipeline`; the markdown reports are
  generated, not hand-written.
- Model metrics are quoted from the Phase 3 artifacts served by `/api/v1/model-info`; they are never
  re-estimated or rounded up in documentation.
- Failures, blocked checks and limitations are recorded in `data/manifests/pipeline_status.json`, the
  Phase 6 reports and the CI artifacts — never suppressed. A check that could not run is reported as
  blocked, not as passed.
