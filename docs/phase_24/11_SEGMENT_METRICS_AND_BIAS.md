# Phase 24 — Segment metrics and bias analysis

All figures are the frozen candidate's **test** predictions (45,033 rows), with the baseline re-fit shown
side by side in `artifacts/phase_24/bias_stability.csv`. Segments below 50 rows are flagged
`sufficient_sample=false`, never dropped.

## 1. Cabin

| Cabin | n | MAE | Bias | Baseline MAE | Δ MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Business | 13,426 | 5,898.08 | +1,068.26 | 5,931.71 | −33.63 |
| Economy | 31,607 | 1,205.94 | +21.65 | 1,203.68 | +2.26 |

Business error is ~4.9× Economy error. The candidate improves Business MAE slightly but **increases**
Business bias by +111.42 INR. Premium fares remain systematically over-predicted.

## 2. Airline

| Airline | n | MAE | Bias |
| --- | ---: | ---: | ---: |
| Vistara | 17,286 | 3,852.60 | +623.22 |
| Air India | 12,436 | 2,596.16 | +287.23 |
| SpiceJet | 1,381 | 1,334.22 | −67.61 |
| Go First | 3,314 | 1,250.33 | +194.14 |
| IndiGo | 7,696 | 1,203.94 | −70.56 |
| AirAsia | 2,920 | 1,085.64 | +231.06 |

Vistara and Air India carry the error, and both are over-predicted. Low-cost carriers are predicted well
and, for IndiGo/SpiceJet, slightly under-predicted — the model has learned a full-service premium that is
too large for the middle of those distributions.

## 3. Booking window (`days_left`)

| Window | n | MAE | Bias |
| --- | ---: | ---: | ---: |
| 0–3 | 1,569 | 4,427.56 | **−1,542.35** |
| 4–7 | 3,303 | 3,309.65 | −76.36 |
| 8–14 | 6,431 | 3,015.06 | +197.19 |
| 15–30 | 15,548 | 2,472.93 | +316.47 |
| 31–60 | 18,182 | 2,287.21 | +633.06 |
| 60+ | — | — | — |

Last-minute fares are the hardest and are now **under**-predicted by ~1,540 INR on average, while long
booking windows are over-predicted by ~630 INR. That is a systematic slope the tree ensemble does not
capture linearly; it is a known limitation of the fixed feature set, not an artefact of this candidate.

## 4. Price band (actual-price quartiles)

| Band | n | MAE | Bias |
| --- | ---: | ---: | ---: |
| Q1 (cheapest) | 11,307 | 819.78 | +706.31 |
| Q2 | 11,260 | 809.50 | +276.70 |
| Q3 | 11,620 | 3,563.52 | +881.51 |
| Q4 (priciest) | 10,846 | 5,302.53 | −582.55 |

Cheap fares are predicted with ~800 INR error but a +706 INR bias — i.e. cheap fares are consistently
over-estimated. The priciest quartile has the largest absolute error but a *negative* bias, meaning the
model both misses the top of the distribution and, on average, under-shoots within it.

## 5. Duration

| Duration | n | MAE | Bias |
| --- | ---: | ---: | ---: |
| ≤90 m | 732 | 378.75 | +43.18 |
| 91–180 m | 4,929 | 754.08 | −56.22 |
| 181–360 m | 4,235 | 1,801.33 | +273.67 |
| 361–720 m | 15,072 | 2,750.79 | +296.06 |
| >720 m | 20,065 | 3,200.65 | +480.98 |

## 6. The documented weak segment: Hyderabad → Bangalore

Definition: test split, route Hyderabad→Bangalore, **all cabins** — the exact slice Phase 3 published.

| Model | n | MAE | Bias | Median actual |
| --- | ---: | ---: | ---: | ---: |
| Phase 3 published | 1,450 | 10,503.19 | +10,170.18 | 38,099 |
| Phase 24 baseline re-fit | 1,450 | **10,503.1901** | **+10,170.1763** | 38,099 |
| Phase 24 frozen candidate | 1,450 | 10,944.69 | +10,622.14 | 38,099 |

The baseline re-fit reproduces the published numbers to the paisa, which validates the harness. The frozen
candidate is **440 INR worse** on MAE and **452 INR worse** on bias for this segment: the research candidate
does **not** fix the documented weakness, it slightly worsens it.

Business-only slice of the same route (different population, no published Phase 3 figure): n=979, baseline
MAE 15,057.34 / bias +14,906.73; frozen MAE 15,717.79 / bias +15,588.03. 98 % of those rows are
over-predicted.

## 7. Largest absolute biases (test, frozen candidate)

| Dimension | Group | n | MAE | Bias |
| --- | --- | ---: | ---: | ---: |
| route | Hyderabad-Bangalore | 1,450 | 10,944.69 | +10,622.14 |
| source | Hyderabad | 6,343 | 4,124.20 | +2,784.22 |
| route | Chennai-Hyderabad | 485 | 4,061.42 | +1,935.20 |
| destination | Bangalore | 8,800 | 4,089.74 | +1,931.28 |
| route | Bangalore-Chennai | 1,474 | 2,894.82 | −1,653.02 |
| days_left_group | 0–3 | 1,569 | 4,427.57 | −1,542.35 |

Bias concentrates around Hyderabad and Bangalore itineraries plus the last-minute window. That coherence
across dimensions is why this is reported as a structural weakness rather than noise.

## 8. Evidence

`artifacts/phase_24/segments/{airline,cabin,route,source,destination,days_left_group,duration_group,price_band}.csv`,
`artifacts/phase_24/bias_stability.csv`, `reports/phase24/phase24_report.md`.
