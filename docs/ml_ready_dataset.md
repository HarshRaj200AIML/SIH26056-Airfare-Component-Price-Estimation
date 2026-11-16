# ML-Ready Dataset Report

_Generated 2026-11-15T08:47:04Z._

## Artefacts

| File | Rows | Columns | Purpose |
|---|---|---|---|
| `data/processed/cleaned_flights.parquet` | 300,153 | 22 | cleaned + audited rows, quality flags retained |
| `data/features/feature_dataset.parquet` | 300,153 | 42 | model inputs + target + split column |
| `data/splits/train.parquet` | 210,116 | — | row-level training partition |
| `data/splits/validation.parquet` | 45,004 | — | row-level validation partition |
| `data/splits/test.parquet` | 45,033 | — | row-level test partition |

## Target

`price` — fare in INR, single adult, one direction, taxes included
as published by the source. Never used as an input.

## Feature allowlist (27 columns)

`airline`, `flight`, `source_city`, `destination_city`, `class`, `departure_time`, `arrival_time`, `route`, `route_id`, `route_unordered`, `is_metro_pair`, `duration_hours`, `duration_minutes`, `total_stops`, `is_nonstop`, `departure_slot_ordinal`, `arrival_slot_ordinal`, `departure_hour_proxy`, `arrival_hour_proxy`, `is_red_eye`, `is_early_departure`, `duration_per_stop`, `days_left`, `booking_window_category`, `lead_time_group`, `is_low_cost`, `airline_route`

Categorical: `airline`, `flight`, `source_city`, `destination_city`, `class`, `departure_time`, `arrival_time`, `route`, `route_id`, `route_unordered`, `booking_window_category`, `lead_time_group`, `airline_route`
Numeric: `is_metro_pair`, `duration_hours`, `duration_minutes`, `total_stops`, `is_nonstop`, `departure_slot_ordinal`, `arrival_slot_ordinal`, `departure_hour_proxy`, `arrival_hour_proxy`, `is_red_eye`, `is_early_departure`, `duration_per_stop`, `days_left`, `is_low_cost`

High-cardinality columns to encode inside CV folds only:
`flight` (1,561), `airline_route` (177), `route_id` (30)

## Encoding discipline for Phase 3

1. One-hot for `airline`, `class`, slots, `booking_window_category`, `lead_time_group`.
2. Target/impact encoding for `route_id`, `airline_route`, `flight` — **fitted on training folds only**,
   smoothed, out-of-fold for the training matrix.
3. Numeric scaling for linear models only; trees are scale-invariant.
4. No frequency or target statistics were computed at dataset-build time; the feature dataset
   therefore cannot leak validation/test information into those encodings.

## Split reproducibility

- Strategy: `group_random`
- Seed: `42`
- Group key: `itinerary_group_id`
- Row identifiers persisted in `data/splits/*.parquet` and the three split manifests.

## Readiness conditions still open

- Calendar/seasonal features are unavailable (no travel date in the corpus).
- The evaluation is group-disjoint but **not chronological**; no forward-in-time claim is supported.
- The corpus is a single 50-day, single-market snapshot (Feb–Mar 2022).
