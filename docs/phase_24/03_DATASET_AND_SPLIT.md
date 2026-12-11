# Phase 24 — Dataset, features and split protocol

## 1. Source

| Property | Value |
| --- | --- |
| File | `data/raw/kaggle_flight_price_prediction_2022.csv` |
| Bytes | 24,683,279 |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |
| Rows | 300,153 |
| Documented manifest | `data/manifests/dataset_manifest.json` |

The hash is checked against the approved constant before the cache is built or reused; a mismatch raises
`Phase24Error` and stops the study.

## 2. Rebuild path

`pyarrow` is absent, so the Phase 2 parquet export is unreadable here. `phase24/data.py` calls the
original Phase 2 functions in order:

1. `cleaning.clean_dataset(raw, cfg)` — 300,153 in, 300,153 out, 0 rows removed
2. `build_features.build_feature_dataset(cleaned)` — 42 columns, 27 allowlisted inputs
3. `leakage_checks.make_splits(features, cfg)` — group-disjoint 70/15/15, seed 42

Result is cached as `artifacts/phase_24/cache/prepared_phase24.joblib` (6.1 MB) plus a JSON sidecar with
the fingerprints. A rebuild takes ~12 s; `--force-prepare` rebuilds.

## 3. Model features (unchanged from Phase 3)

**Numeric (13):** `days_left`, `duration_minutes`, `total_stops`, `is_nonstop`, `departure_hour_proxy`,
`arrival_hour_proxy`, `departure_slot_ordinal`, `arrival_slot_ordinal`, `is_red_eye`,
`is_early_departure`, `is_low_cost`, `duration_per_stop`, `is_metro_pair`

**Categorical (7):** `airline`, `class`, `source_city`, `destination_city`, `route_id`,
`departure_slot`, `arrival_slot`

**Target:** `price` (identity transform). After preprocessing: **75 transformed features**.

No target-derived column is an input. `src.models.feature_spec.FORBIDDEN` is not consulted by the model
because those columns never enter `MODEL_FEATURES`.

## 4. Split

| Split | Rows | Purpose |
| --- | ---: | --- |
| train | 210,116 | fitting (screening uses a fixed 60,000-row subsample) |
| validation | 45,004 | all selection decisions |
| test | 45,033 | frozen candidates only, once |

Grouping key: `itinerary_group_id` = `flight|source|destination|class`. Whole itineraries stay in one
split, so a service cannot be memorised across the boundary. Verified overlap: 0 groups between any pair.

Fingerprint: `artifacts/phase_24/prepare.json` → `split.counts`, `split.group_overlap`,
`split.row_ids_sha256` per split. Feature-schema fingerprint
`71fbb77f881bce623620a2ba38903c3e7338f853a0605075849d619f6d0b09a2` (20 features + category vocabulary).

## 5. Temporal honesty

The corpus has **no departure date and no booking timestamp**. `leakage_checks.make_splits` records that a
chronological split is unsupported (`protocol_supported: false`) and falls back to a deterministic
group-disjoint split. Phase 24 inherits that limitation and repeats it: **no weekday, month, season,
holiday or festival effect is modelled**, and no chronological accuracy is claimed.

## 6. Excluded records

The six Phase 23 demonstration fare observations (deliberately seeded UI data) are **never** used for
training or evaluation. They live in the application database, not in this CSV, and Phase 24 reads only the
CSV plus its own cache.
