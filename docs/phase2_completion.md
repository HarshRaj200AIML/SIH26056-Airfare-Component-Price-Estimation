# Phase 2 Completion Report

_Generated from the pipeline run recorded in `data/manifests/pipeline_status.json`. Every number here
is a measured output of that run; none is estimated._

## 1. Quality gates (14 / 14 passed)

| Gate | Result |
|---|---|
| G1 source verified (manifest valid, licence present) | ✅ |
| G2 licence recorded as verified on the canonical page | ✅ |
| G3 SHA-256 generated | ✅ |
| G4 raw data preserved (immutable copy present) | ✅ |
| G5 schema validated, zero rule errors | ✅ |
| G6 cleaning decisions documented (transformation log) | ✅ |
| G7 missing values analysed | ✅ |
| G8 duplicates investigated | ✅ |
| G9 outliers classified | ✅ |
| G10 feature engineering reproducible | ✅ |
| G11 leakage checks pass or documented | ✅ (1 documented warning: temporal ordering) |
| G12 booking-window feasibility evaluated | ✅ |
| G13 splits reproducible (row-id hashes in manifests) | ✅ |
| G14 reports generated | ✅ |

Pipeline duration: **109.5 s** on the reference sandbox (1 vCPU class), 8 stages, deterministic seed 42.

## 2. Final dataset dimensions

| Artefact | Rows | Columns |
|---|---|---|
| Raw (`data/raw/…csv`) | 300,153 | 12 |
| Cleaned (`data/processed/cleaned_flights.parquet`) | 300,153 | 22 |
| Feature dataset (`data/features/feature_dataset.parquet`) | 300,153 | 42 |
| Model allowlist (`data/features/feature_allowlist.csv`) | — | 36 |
| Train / validation / test | 210,116 / 45,004 / 45,033 | — |

Rows removed in cleaning: **0** (no exact duplicates existed after column standardisation).
Missing cells: **0 of 3,601,836**.

## 3. Headline findings

1. **Zero missing values and zero exact duplicates.** The corpus is unusually clean structurally;
   the risk here is not dirt, it is representational narrowness.
2. **`days_left` is real and strong.** It explains an incremental **R² = 0.0710** of log-fare
   variance over route×cabin×airline×duration cell means (7.31% of what is explainable at that
   granularity); within-itinerary Spearman ρ has median **−0.5507** across 235 groups, negative in
   224 of them — later booking systematically costs more.
3. **But the corpus has no travel date and no booking timestamp.** Phase 1's chronological protocol
   is therefore **not supported**, and calendar/seasonal features cannot be trained. The split falls
   back to a deterministic, group-disjoint 70/15/15 assignment with whole itineraries kept intact.
4. **14,028 itineraries appear at more than one booking window** (median 14 distinct lead times, max
   49) — that repetition is the temporal signal and was preserved, not deduplicated.
5. **305 itineraries show conflicting prices at identical published conditions.** This is an
   irreducible-noise floor: same flight, same route, same cabin, same slot, same duration, same
   `days_left`, different fare. No model can fit that variation, and Phase 3 must not chase it.
6. **Quality score 65/100 (grade C)** — driven entirely by the two high-severity structural gaps
   (absent travel date, absent booking timestamp), not by dirty values.

## 4. Known limitations (carried into Phase 3)

| Limitation | Impact |
|---|---|
| No `departure_date` | No chronological evaluation; no weekday/month/holiday features; no forward-in-time claim |
| No `booking_timestamp` | Booking window trusted as published, not independently verified |
| Single market, single 50-day window (Feb–Mar 2022) | No seasonality; 2026 price levels will differ in absolute terms |
| City-level routes only (6 metros, 30 directional pairs) | No airport/terminal effects; no long-tail routes |
| Binned times, not clock times | Only a slot-midpoint proxy exists |
| Business class is 31.2% of rows (not the real-world mix) | Aggregate metrics will not transfer to a realistic passenger population |
| 305 conflicting-price itineraries | Sets a noise floor on achievable MAE |
| Publisher row count differs by 108 | Unexplained provenance difference, recorded |

## 5. Deliverables produced

- Pipeline: `src/` (acquisition, cleaning, profiling, features, validation, leakage, booking-window,
  reporting) with a single entry point `python -m src.run_pipeline`.
- Data: raw (immutable), interim, processed, features, splits with manifests, data dictionary.
- Reports: HTML data-quality report, 5 CSV report sets, 10 figures, 5 markdown documents.
- Notebooks: `notebooks/01…05` as thin reproducible wrappers over the artefacts.
- Tests: 34 tests across cleaning, features, validation and leakage — **all passing**.

## 6. Phase 3 decision

**Recommendation: proceed to Phase 3, with a formally reduced temporal scope.**

The dataset is genuinely ready for regression modelling of *booking-window-aware fare estimation*:
the target is valid, the feature set is explicit and leakage-guarded, splits are reproducible from
row-id hashes, and the booking-window signal is measured rather than assumed.

It is **not** ready for the chronological evaluation promised in Phase 1. Per the Phase 1 kill
criteria (risk R-01 / decision D5), the scope reduction must be stated rather than papered over:

> Phase 3 will train and evaluate on a group-disjoint split, not a chronological one, and will not
> claim forward-in-time generalisation. Calendar features remain inference-time inputs only until a
> dated corpus is added.

Phase 3 may therefore proceed on three conditions:
1. Report MAE/RMSE/R² **with** the split caveat and the noise floor (§3.5) as context.
2. Keep all encoders fold-fitted; the leakage test suite must stay green.
3. Treat any "should I book now?" output as a **model-implied** statement over `days_left`, never as
   a forecast of future prices.
