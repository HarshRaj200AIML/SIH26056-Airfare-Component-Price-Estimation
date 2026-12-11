# Phase 20 — Dataset Audit

## Source

| Property | Value |
|---|---|
| Path | `data/raw/kaggle_flight_price_prediction_2022.csv` |
| SHA-256 | `c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3` |
| Raw rows | 300,153 |
| Raw columns | 12 |
| Target | `price` (INR, single adult one-way) |
| Licence | CC0 (recorded in `data/manifests/dataset_manifest.json`) |
| Collection window | 2022-02-11 to 2022-03-31 per publisher; **no per-row date** |
| Reconstructed artifact | `artifacts/phase_20/data/feature_dataset.pkl` |
| Dataset fingerprint | `e0b9bf138950f6b22e5faf446f2327ff883378e6098225af6ffe5c64bcacd35b` |

Raw columns: `Unnamed: 0` (pandas index, dropped), airline, flight, source_city, departure_time,
stops, arrival_time, destination_city, class, duration, days_left, price.

## License and immutability

The raw file hash matches the manifest and was not modified. The raw file is read-only for Phase 20.
All cleaning and feature artifacts are new files under `artifacts/phase_20/`.

## Cleaning and missingness

| Check | Result |
|---|---:|
| Cleaned rows | 300,153 |
| Rows removed (exact duplicates) | 0 |
| Missing cells | 0 |
| Exact duplicate rows in raw | 0 |
| Fare non-positive | 0 |
| Fare outside ₹500–₹200,000 policy | 0 |
| Duration outside 0.5–60 h | 0 |
| Same-city rows | 0 |
| Negative days_left | 0 |
| Unknown stops / time slots | 0 |
| Any quality flag | 0 |

`days_left` ranges 1–49. No row was imputed, clipped or dropped. The source corpus is unusually clean;
the modeling risk is not missingness but the lack of a date/time dimension.

## Target distribution

| Statistic | Value |
|---|---:|
| Mean | ₹20,889.66 |
| Std | ₹22,697.77 |
| Min | ₹1,105 |
| Max | ₹123,071 |
| Skew | 1.061 |
| Excess kurtosis | −0.396 |
| p1 / p5 / p25 / p50 | ₹1,776 / ₹2,436 / ₹4,783 / ₹7,425 |
| p75 / p95 / p99 / p99.9 | ₹42,521 / ₹63,277 / ₹76,736 / ₹92,772 |

The target is strongly bimodal because Economy and Business fares occupy different ranges. Overall
means therefore hide cabin-specific behaviour; every segment report includes cabin.

## Outliers

| Definition | Count | Share |
|---|---:|---:|
| IQR fence on price | 123 | 0.041% |
| Outside configured policy ₹500–₹200,000 | 0 | 0% |

Outliers were **classified and retained**, not deleted or clipped: extreme Business fares are real
observations and removing them would bias the comparison. Extreme-value errors are reported in the
residual analysis.

## Categorical distributions

The reconstructed artifact contains six airlines, six cities, 30 directed routes and two cabins. The
full counts are stored in `dataset_audit.json` under `categorical_distributions`.

- Six time slots per direction: Early_Morning, Morning, Afternoon, Evening, Night, Late_Night.
- `is_metro_pair` is constant 1 (all six cities are metros).
- `route_id` has 30 directed levels; every split contains all 30 routes.
- Business share: train 31.54%, validation 30.65%, test 29.81%.

## Split

| Split | Rows | Share | Itinerary groups | Routes | Business share |
|---|---:|---:|---:|---:|---:|
| Train | 210,116 | 70.00% | 3,477 | 30 | 31.54% |
| Validation | 45,004 | 14.99% | 773 | 30 | 30.65% |
| Test | 45,033 | 15.00% | 802 | 30 | 29.81% |

Strategy: group-disjoint `group_random` by `itinerary_group_id` (flight + source + destination + class),
seed 42. Itinerary-group overlap between every pair of splits is **0**. The split is not chronological;
the corpus has no date column, so no chronological claim is made.

## Reproducibility

The dataset was rebuilt by the unchanged Phase 2 functions and checked against Phase 3:

- split counts match exactly;
- the original model's validation MAE/RMSE/R² and test MAE/RMSE/R² match the Phase 3 metadata to four
  decimal places (`baseline/split_verification.json`).

The fingerprint is computed as
`sha256(header + pandas.util.hash_pandas_object(model_features + target))`. It is a content
fingerprint, not a hash of the pickle container.

## Known limitations

- No travel date, booking timestamp or exact clock time: weekday/month/season/holiday effects cannot
  be learned or evaluated. `days_left` is used exactly as published.
- Single market (six Indian metros), single 2022 collection window, single OTA.
- City-level routes only.
- The dataset is observational and not a live fare feed.
