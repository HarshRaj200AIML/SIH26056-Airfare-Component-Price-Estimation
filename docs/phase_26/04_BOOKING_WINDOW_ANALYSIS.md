# 04 — Booking-window analysis

Implementation: `backend/app/services/temporal_intelligence/buckets.py`.
Evidence: `artifacts/phase_26/booking_windows.json`, `/api/v1/temporal-intelligence/booking-windows`.

## Buckets

The observed range is 1–49 days, verified from the prepared corpus before the bucket list was fixed.
The documented buckets are inclusive and fixed so every client renders the same bands:

| Bucket | Range (days) | n | Median | P25 | P75 | σ | Outliers |
|--------|--------------|---|--------|-----|-----|---|----------|
| 0-3 | 0–3 | 10,201 | ₹16,572 | ₹11,573 | ₹47,943 | ₹23,834 | 0.27 % |
| 4-7 | 4–7 | 21,912 | ₹12,978 | ₹9,241 | ₹45,921 | ₹23,022 | 0.11 % |
| 8-14 | 8–14 | 42,805 | ₹12,118 | ₹7,982 | ₹44,280 | ₹21,448 | 0.03 % |
| 15-21 | 15–21 | 45,151 | ₹6,590 | ₹4,755 | ₹41,314 | ₹22,602 | 0.04 % |
| 22-30 | 22–30 | 58,423 | ₹6,133 | ₹4,417 | ₹41,314 | ₹22,724 | 0.02 % |
| 31-45 | 31–45 | 97,200 | ₹6,056 | ₹4,173 | ₹41,281 | ₹22,671 | 0.01 % |
| 46-60 | 46–60 | 24,461 | ₹5,896 | ₹3,998 | ₹41,064 | ₹22,624 | 0.00 % |

All 300,153 rows fall in exactly one bucket, so the sample counts sum to the corpus. The last bucket
is empty above day 49 by construction; the observed maximum is published beside it.

## Distribution overlap

Every adjacent pair of buckets has overlapping interquartile ranges (all six pairs report
`overlap: true`). Booking windows differ in their central tendency on this corpus, but the spread
inside one window is large enough to overlap its neighbours. The dashboard shows P25/P75 lines next
to the median so this overlap is visible rather than hidden behind a single line.

## Within-cabin view (the important correction)

The pooled curve is confounded by cabin mix: short booking windows contain a much higher share of
Business rows.

| Bucket | Economy median | Economy n | Business median | Business n |
|--------|----------------|-----------|-----------------|------------|
| 0-3 | ₹13,182 | 7,105 | ₹59,306 | 3,096 |
| 4-7 | ₹10,680 | 14,460 | ₹54,608 | 7,452 |
| 8-14 | ₹9,945 | 29,033 | ₹53,209 | 13,772 |
| 15-21 | ₹5,499 | 31,305 | ₹53,164 | 13,846 |
| 22-30 | ₹5,094 | 40,441 | ₹53,152 | 17,982 |
| 31-45 | ₹4,755 | 67,328 | ₹52,715 | 29,872 |
| 46-60 | ₹4,499 | 16,994 | ₹53,152 | 7,467 |

Economy shows a much larger descriptive drop (₹13,182 → ₹4,499 median) than Business
(₹59,306 → ₹53,152). This still does **not** establish that waiting lowers a fare for a specific
itinerary: these are different recorded flights, not one itinerary tracked over time.

## Airline view

Each airline's curve is computed and stored (`by_airline`), so the dashboard can show airline-specific
window medians while the airline filter is active. Sample counts travel with every point, and the
Phase 25 minimum of 30 applies before any label is attached.

## Interpretation rules enforced in the product

- The summary text explicitly says the buckets are different groups of recorded flights, not one
  itinerary observed over time.
- No "fares always rise closer to departure" statement is made.
- No causality is inferred from the descriptive difference.
- No waiting recommendation is derived; the Buy/Wait advisor is unchanged (see
  `10_EXISTING_FEATURE_INTEGRATION.md`).
- No calendar date is reconstructed from `days_left`.

## Why this is the strongest supported capability

`days_left` is genuinely present in every row, so window comparisons are a real property of the
recorded data. Nothing about them requires a timestamp — and nothing about them becomes a forecast.

Continue with `05_FORECAST_RESEARCH.md`.
