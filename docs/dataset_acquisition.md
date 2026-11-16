# Dataset Acquisition Report

_Phase 2, SIH26056. All values below were produced by the run recorded in
`data/manifests/dataset_manifest.json` and `data/manifests/pipeline_status.json`._

## 1. What was acquired

| Field | Value |
|---|---|
| Dataset | `kaggle_flight_price_prediction_2022` |
| Canonical page | https://www.kaggle.com/datasets/shubhambathwal/flight-price-prediction |
| Canonical file | `Clean_Dataset.csv` |
| Owner / publisher | Shubham Bathwal |
| Licence (canonical page) | **CC0: Public Domain** |
| Download used | `https://huggingface.co/spaces/Srinika/flight_price_prediction/resolve/main/Dataset.csv` (Kaggle downloads require an authenticated account) |
| Second mirror cross-checked | `https://raw.githubusercontent.com/neelsathwara1/Flight-Price-Prediction/Study/Clean_Dataset.csv` |
| Mirror agreement | **byte-identical** — both 24,683,279 bytes, SHA-256 `c27377aa…f1aaf7a3` |
| Immutable raw copy | `data/raw/kaggle_flight_price_prediction_2022.csv` |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |
| Size | 24,683,279 bytes |
| Rows × columns | 300,153 × 12 |
| Published row count | 300,261 → **difference −108** |
| Data period | 2022-02-11 → 2022-03-31 (collection window, per the dataset description) |

The two independent mirrors producing the same hash is the strongest available evidence that the
file is an unmodified copy of the published artefact. That is *not* the same as verifying it against
Kaggle's own download; the Kaggle page is the authority for provenance and licence, and the hash
pins exactly what we used.

## 2. Why a mirror, and what that means

Kaggle dataset downloads require an authenticated account and are rate-limited per user. The
acquisition path therefore records **both** the canonical URL (provenance, licence, owner) and the
mirror URL actually fetched (bytes). Re-acquiring later can be done with:

```bash
python -m src.acquisition.download_dataset --url <mirror> --name <file>
python -m src.acquisition.dataset_manifest          # rebuild the manifest + hash
python -m src.acquisition.dataset_manifest --check  # validate required fields
python -m src.acquisition.download_dataset --verify # recompute hash, compare with manifest
```

The pipeline refuses to run if the raw file's hash differs from the manifest, so an accidentally
modified corpus cannot silently enter modelling.

## 3. The 108-row difference

The publisher states 300,261 records; the distributed `Clean_Dataset.csv` contains 300,153. Both
numbers are recorded (the manifest stores `row_count` and
`row_count_reported_by_publisher` side by side). We did **not** attempt to delete or add rows to make
them agree. Plausible explanations — deduplication before publication, a later version of the file,
or a stale count in the description — cannot be distinguished from the artefact, so the difference
is documented as an unexplained provenance discrepancy of 0.036%.

## 4. What the corpus does and does not contain

**Present:** `airline` (6 values), `flight` (1,561 codes), `source_city`/`destination_city`
(6 metros → 30 directional routes), `departure_time`/`arrival_time` (6 slots each),
`stops` (zero/one/two_or_more), `class` (Economy/Business), `duration` (hours),
`days_left` (1–49), `price` (INR, target). Plus a pandas row-index column `Unnamed: 0`.

**Absent — and this is the important part:**

| Absent | Consequence |
|---|---|
| `departure_date` (per-row travel date) | No chronological split; no weekday/month/seasonal features; no date-based evaluation |
| `booking_timestamp` | The booking window cannot be independently verified; `days_left` is trusted as published |
| Airport codes | City-level routes only (Delhi, Mumbai, Bangalore, Kolkata, Hyderabad, Chennai) |
| Exact clock times | Times are 6-slot bins; only a slot-midpoint proxy is possible |
| Ancillaries / fare brand | Target is the published base fare, not a full trip cost |
| Return / multi-city legs | Single-direction observations only |

Phase 1's dataset plan assumed a travel-date column would exist. **It does not.** This is the single
most consequential Phase 2 finding, and it triggered the documented fallback in the split protocol
(see `leakage_report.md`) rather than an invented date column.

## 5. Redistribution and ethics

- CC0 places the published file in the public domain; we still keep the raw copy out of version
  control (`.gitignore`) to avoid shipping a 24 MB binary and to keep provenance explicit.
- The underlying data was **scraped** from a commercial OTA (EaseMyTrip) with Octoparse, per the
  publisher's own description. CC0 is the publisher's assertion; the original site's terms are not
  observable from here. We therefore use the corpus for research/education, do not re-publish it as
  a product, and do not scrape any site ourselves.
- No personal data exists in the corpus: no names, accounts, emails, or payment details.

## 6. Reproduction

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.lock.txt   # or requirements.txt
python -m src.acquisition.download_dataset --url <mirror> --name kaggle_flight_price_prediction_2022.csv
python -m src.run_pipeline
```

The acquisition step is idempotent: an existing raw copy is not overwritten without `--force`.
