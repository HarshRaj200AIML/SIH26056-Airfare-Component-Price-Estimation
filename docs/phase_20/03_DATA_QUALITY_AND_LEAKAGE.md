# Phase 20 — Data Quality and Leakage Analysis

## Leakage checks

The project's `leakage_checks.audit` was run on the reconstructed train/validation/test frame.

| Check | Status | Result |
|---|---|---|
| Itinerary-group disjointness | PASS | 0 groups shared by train/validation, train/test or validation/test |
| Target / forbidden features | PASS | `price` and all price-derived columns absent from the 20 model inputs |
| Duplicate model-input vectors across splits | WARN | 2,387 distinct input signatures appear in more than one split |
| Preprocessing fitted on full data | PASS | no `_encoded`, `_scaled` or `_target_enc` columns exist at dataset build time |
| Distribution shift | PASS | train-vs-held-out KS statistic below 0.05 for price |
| Temporal ordering | WARN | not applicable: no per-row travel date or booking timestamp exists |

The duplicate-vector WARN is **not row duplication**. It reflects different physical flights that
share the same 20 published model inputs (route, class, time slot, duration, stops, days_left, etc.).
The split is disjoint by `itinerary_group_id`, but the model feature vector intentionally excludes the
flight identifier, so identical input signatures can occur across itineraries. This is a property of
the published feature contract, not test-set contamination.

## Target leakage

- `price` is never in `MODEL_FEATURES`.
- `FORBIDDEN` columns (`price_zscore`, group medians, outlier flags, IQR bounds, etc.) are absent.
- No target encoding, frequency encoding or group statistic is fitted at dataset-build time.
- The 75 transformed columns are produced inside the model pipeline, fitted on the training fold only
  during cross-validation and on the full training partition for the final refit.
- All candidate pipelines reuse the same `ColumnTransformer` and the same feature order.

## Duplicate leakage

- Raw exact duplicate rows: 0.
- Cleaned rows removed as exact duplicates: 0.
- Cross-split duplicate input signatures: 2,387 (WARN, explained above).
- No duplicate row IDs across splits: group overlap is zero and row IDs are unique.

## Conflicting fares at identical published conditions

The corpus contains genuine target noise. Two definitions were measured:

| Definition | Groups with >1 price | Rows involved |
|---|---:|---:|
| All raw non-price columns identical | 1,555 | — |
| All 20 model inputs identical | 4,862 of 293,045 groups | 9,757 |

Rows with identical model inputs but different fares impose an irreducible error floor: no model using
these 20 inputs can distinguish them. This is reported rather than “fixed” by dropping rows, because
dropping them would change the evaluation population and flatter the metrics.

## Temporal and booking-window integrity

- There is no `departure_date`, `date_of_journey` or booking timestamp in the source.
- `days_left` is used exactly as published; it is not converted into a date.
- No weekday, month, season, holiday or festival feature is created.
- No row is duplicated or synthesised to create a time series.
- The split is group-random, not chronological. The Phase 3 limitation remains: no forward-in-time
  generalisation is claimed.

## Test-set isolation in Phase 20

Enforced mechanically:

- `03_train_candidates.py` slices only `split == "train"` and `split == "validation"`; every candidate
  metadata records `test_rows_used: 0`.
- `04_select_and_test.py` writes `metadata/selection.json` with `test_split_used: false` **before** it
  reads the test partition. Only then does it score test metrics.
- The same 45,033 test rows are used for the original and every candidate.
- Hyperparameter search was scored by GroupKFold MAE on a training subsample; validation chose the
  winner; test was not consulted.

## Data-quality limitations

- Single market/period/OTA; no external validity beyond six Indian metros in the 2022 window.
- Strong bimodality and a long right tail; aggregate MAE hides cabin-specific behaviour.
- No exact clock times; time-of-day is a six-slot proxy.
- `is_metro_pair` is constant and carries no information in this corpus.
- 123 IQR outliers were retained to avoid selection on the target.
