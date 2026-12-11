# Performance benchmark

Harness: `qa/bench_phase18_batch.py` — real model, real parser, real exports, FastAPI TestClient.
Machine: local Windows workstation, single worker, model loaded once.
Raw data: `artifacts/phase_18/evidence/benchmark_phase18.json`.

| Rows | Upload + validate | Predict | Rows/s | CSV export | XLSX export |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 81.84 ms | 463.04 ms | 21.6 | 5.01 ms | 307.89 ms |
| 100 | 17.41 ms | 3,929.08 ms | 25.5 | 9.22 ms | 73.92 ms |
| 500 | 30.57 ms | 20,083.17 ms | 24.9 | 19.30 ms | 314.69 ms |

Repeated 100-row prediction (5 runs): median **4,063.12 ms**, max 4,063.12 ms.

## Reading these numbers
* Prediction is roughly **25 rows/s** because each row goes through the same single-row pipeline and
  conformal interval used by `/predict`. A 500-row file takes ~20 s, inside the 120 s configured cap.
* Upload+validate is dominated by parsing and validation, not I/O: the file is already in memory.
* CSV export is negligible. XLSX includes styling and three sheets; the first call also pays for
  openpyxl import.
* The first 10-row upload is slower because it is the first request through the app in a fresh test
  client; later uploads are 17–31 ms.

## Limits that bound the work
`BATCH_MAX_ROWS=500`, `BATCH_MAX_PROCESSING_SECONDS=120`, `BATCH_MAX_JOBS=10`,
`BATCH_RETENTION_MINUTES=30`. These are defaults and configurable; the benchmark is not a claim about
other hardware or concurrent load.
