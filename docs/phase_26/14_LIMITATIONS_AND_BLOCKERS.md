# 14 — Limitations and blockers

## Scientific limitations (permanent for this corpus)

1. **No timestamps.** No departure date, booking timestamp or observation period exists, so calendar,
   seasonal, year-over-year and chronological forecasting cannot be computed or validated.
   Machine code: `TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA`.
2. **`days_left` is a booking window.** It is never converted into a date, weekday, month or holiday.
3. **Cross-sectional only.** Booking-window, route, airline and cabin differences are descriptive
   differences between recorded groups, not causal effects and not future movement.
4. **Random group split is not chronological validation.** It prevents leakage between related
   itineraries; it says nothing about generalisation over time.
5. **Recorded 2022 corpus.** Every statistic describes recorded fares; none is a live quotation or a
   guarantee.
6. **Cabin confounding.** Pooled booking-window and airline curves mix Economy and Business; the
   within-cabin views are the honest comparison and are published alongside.
7. **Outlier asymmetry.** IQR outlier counts differ sharply by group (e.g. 22.4 % of non-stop rows vs
   0.04 % overall) because IQR is a group-relative rule on skewed fares. Counts are reported, never
   used to delete rows.

## Research limitations

1. The conditional HGB experiment does **not** beat the active model on validation MAE
   (₹2,780.78 vs ₹2,773.20) and is ₹15.44 worse on test MAE, although better on RMSE.
2. The quantile band under-covers: 73.94 % empirical at 80 % nominal, with 13 quantile crossings.
3. The route-holdout experiment is ₹30.56 worse on MAE than the active model on unseen routes.
4. Experiments are fitted on a deterministic 120,000-row subsample for bounded runtime.
5. Nothing is promoted; promotion would require a separate, approved evaluation.

## Verification limitations

| Item | Status | Reason |
|------|--------|--------|
| Playwright / E2E | **NOT AVAILABLE** | No Playwright config or dependency in the repository |
| PostgreSQL integration tests | **SKIPPED (14)** | `TEST_POSTGRES_URL` unset; no PostgreSQL server installed or authorized |
| Screen-reader / axe audit | not performed | Structural accessibility checked only (landmarks, captions, labels) |
| Forecast accuracy | **not applicable** | No forecast exists; no accuracy claim is made |
| Live fare validation | **not available** | Out of scope and prohibited; no scraping, no live feed |

## Blockers

No blocker prevents the supported functionality from running. The only hard scientific blocker is
the absence of timestamps, which is a property of the data, not an implementation gap. Phase 26 is
therefore **COMPLETE WITH LIMITATIONS**, not BLOCKED.

## Explicit non-claims

- Not 99 % accurate; R² is not accuracy.
- Not a future fare guarantee.
- Not live airfare availability or pricing.
- Not a claim that waiting lowers a fare.
- Not a claim that any airline is cheaper in general.
- Not a chronological trend, seasonality or holiday effect.
- Not an automatic change to Buy/Wait or to alerts.

Continue with `15_FINAL_HANDOVER.md`.
