# 03 — Historical trend intelligence

Implementation: `backend/app/services/temporal_intelligence/stats.py` and `analytics.py`.
Evidence: `artifacts/phase_26/fare_distribution.json`, `/api/v1/temporal-intelligence/fare-distribution`.

## What is computed

For any recorded fare sample: `n`, mean, median, minimum, maximum, sample standard deviation
(`ddof = 1`), P25, P50, P75, P90, IQR, the IQR outlier count and share, and a 1st–99th percentile
trimmed `n` / mean / median. Samples below 30 observations are flagged `insufficient` and are never
dropped from the output.

## Overall corpus

| Metric | Value |
|--------|-------|
| Observations | 300,153 |
| Median | ₹7,425 |
| Mean | ₹20,890 |
| P25 – P75 | ₹4,783 – ₹42,521 |
| P90 | ₹57,920 |
| Sample σ | ₹22,698 |
| IQR outliers | 123 (0.04 %) |
| Trimmed median (1–99 %) | ₹7,425 |

The mean is 2.8× the median because the corpus mixes two cabins with very different fare levels. This
is why the dashboard leads with median and quartiles rather than the mean.

## By cabin

| Cabin | n | Median | P25 | P75 | Mean | σ |
|-------|---|--------|-----|-----|------|---|
| Economy | 206,666 | ₹5,772 | ₹4,173 | ₹7,746 | ₹6,572 | ₹3,744 |
| Business | 93,487 | ₹53,164 | ₹45,185 | ₹60,396 | ₹52,540 | ₹12,969 |

Cabins are not comparable to each other and the API never ranks across them.

## By airline (all cabins pooled)

| Airline | n | Median | P25 | P75 |
|---------|---|--------|-----|-----|
| Vistara | 127,859 | ₹15,543 | ₹6,412 | ₹55,377 |
| Air India | 80,892 | ₹11,520 | ₹5,623 | ₹45,693 |
| IndiGo | 43,120 | ₹4,453 | ₹3,219 | ₹6,489 |
| Go First | 23,173 | ₹5,336 | ₹4,205 | ₹6,324 |
| AirAsia | 16,098 | ₹3,276 | ₹2,361 | ₹4,589 |
| SpiceJet | 9,011 | ₹5,654 | ₹4,197 | ₹7,412 |

Pooled airline medians are confounded by route and cabin mix: Vistara and Air India carry most of the
Business rows. The API therefore also computes each airline's median **within each cabin** before
labelling a comparison (see `07_AIRLINE_TREND_ANALYSIS.md`).

## By stops

| Stops | n | Median |
|-------|---|--------|
| Non-stop | 36,004 | ₹4,499 |
| 1 stop | 250,863 | ₹7,959 |
| 2+ stops | 13,286 | ₹8,307 |

## By duration

| Duration band | n | Median |
|---------------|---|--------|
| ≤ 1.5 h | 3,914 | ₹1,788 |
| 1.5–3 h | 31,600 | ₹4,500 |
| 3–6 h | 24,194 | ₹5,488 |
| 6–12 h | 101,996 | ₹6,844 |
| 12–24 h | 110,054 | ₹11,247 |
| > 24 h | 28,395 | ₹10,777 |

## What this does and does not say

It says: in the recorded corpus, Business fares sit far above Economy, non-stop rows are cheaper than
connecting rows, and longer durations are associated with larger fares.

It does not say: that any of these factors *causes* a price, that a given itinerary will cost this
amount, that an airline is cheaper in general, or that fares will move in any direction. No recorded
observation carries a date, so nothing here is a trend over time.

## Robustness policy

- Outliers are counted, never removed, and the trimmed summary is published beside the full one.
- Empty samples return `null` statistics and `n = 0` rather than a placeholder number.
- All quantiles are computed on the recorded values; no imputation, smoothing or interpolation is
  applied.
- All API responses are deterministic for the same artifact.

Continue with `04_BOOKING_WINDOW_ANALYSIS.md`.
