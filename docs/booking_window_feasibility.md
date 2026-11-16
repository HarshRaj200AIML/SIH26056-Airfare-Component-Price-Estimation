# Booking-Window Feasibility Report

_Generated 2026-11-15T08:47:04Z. This is the decision-critical analysis for Phase 3._

## 1. Coverage

| Metric | Value |
|---|---|
| `days_left` present | True |
| Non-null | 300,153 (100.0%) |
| Range | 1 … 49 |
| Distinct values | 49 |
| Median lead time | 26.0 days |
| `booking_timestamp` present | **False** |
| `departure_date` present | **False** |
| Derived booking date constructible | **False** |

## 2. Signal strength (descriptive, no model trained)

Share of log-fare variance explained by cell means:

| Grouping | R² |
|---|---|
| Global mean | 0.0 |
| route × cabin × airline | 0.871737 |
| + duration band | 0.899726 |
| + `days_left` | 0.938989 |
| + both | 0.970689 |

**Incremental R² attributable to `days_left`: `0.070963`
(7.31% of what is explainable at this granularity).**

Rank correlation: overall ρ = `-0.267`; within-group median ρ =
`-0.5507` across `235` itinerary groups
(`11` positive, `224` negative).

## 3. Booking-window distribution

|   days_left |    n |   median |    mean |      p25 |     p75 |   share_pct |
|------------:|-----:|---------:|--------:|---------:|--------:|------------:|
|           1 | 1927 |  15163   | 21591.9 | 11524.5  | 20681   |       0.642 |
|           2 | 4026 |  18017.5 | 30211.3 | 12054    | 54306   |       1.341 |
|           3 | 4248 |  16333   | 28976.1 | 11255    | 51376   |       1.415 |
|           4 | 5077 |  13054   | 25730.9 |  9534    | 45883   |       1.691 |
|           5 | 5392 |  13054   | 26679.8 |  9281.5  | 49157.5 |       1.796 |
|           6 | 5740 |  12417.5 | 24856.5 |  9146    | 45618   |       1.912 |
|           7 | 5703 |  12990   | 25588.4 |  9201    | 47362   |       1.9   |
|           8 | 5767 |  12658   | 24895.9 |  9178    | 45883   |       1.921 |
|           9 | 5665 |  13947   | 25726.2 |  9879    | 45883   |       1.887 |
|          10 | 5822 |  13303   | 25572.8 |  9840    | 45257   |       1.94  |
|          11 | 6417 |  11520   | 22990.7 |  7803    | 43910   |       2.138 |
|          12 | 6381 |  11346   | 22505.8 |  7487    | 42312   |       2.126 |
|          13 | 6404 |  11323   | 22498.9 |  7488    | 42237   |       2.134 |
|          14 | 6349 |  11389   | 22678   |  7488    | 42457   |       2.115 |
|          15 | 6340 |  10560.5 | 21952.5 |  6488    | 42521   |       2.112 |
|          16 | 6272 |   7205   | 20503.5 |  4979    | 42457   |       2.09  |
|          17 | 6419 |   6874   | 20386.3 |  4914.5  | 41281   |       2.139 |
|          18 | 6602 |   6271   | 19987.5 |  4501    | 42457   |       2.2   |
|          19 | 6537 |   6170   | 19507.7 |  4491    | 41113   |       2.178 |
|          20 | 6502 |   6132   | 19700   |  4436.75 | 41281   |       2.166 |
|          21 | 6479 |   6111   | 19430.5 |  4417    | 41275   |       2.159 |
|          22 | 6494 |   6188.5 | 19590.7 |  4491    | 41314   |       2.164 |
|          23 | 6401 |   6450   | 19840.9 |  4612    | 41314   |       2.133 |
|          24 | 6542 |   6332.5 | 19803.9 |  4566    | 41281   |       2.18  |
|          25 | 6633 |   6055   | 19571.6 |  4363    | 42312   |       2.21  |
|          26 | 6573 |   5955   | 19238.3 |  4297    | 41269   |       2.19  |
|          27 | 6360 |   6065.5 | 19950.9 |  4348    | 42768   |       2.119 |
|          28 | 6522 |   6032   | 19535   |  4363    | 41314   |       2.173 |
|          29 | 6397 |   6158   | 19744.7 |  4421    | 42521   |       2.131 |
|          30 | 6501 |   6275   | 19567.6 |  4452    | 41281   |       2.166 |
|          31 | 6534 |   6067   | 19392.7 |  4229    | 41281   |       2.177 |
|          32 | 6585 |   5949   | 19258.1 |  4071    | 41325   |       2.194 |
|          33 | 6532 |   5960   | 19306.3 |  4028    | 41314   |       2.176 |
|          34 | 6412 |   6082   | 19562   |  4169    | 42457   |       2.136 |
|          35 | 6291 |   6158   | 19255.7 |  4415    | 41269   |       2.096 |
|          36 | 6490 |   6109   | 19517.7 |  4361.25 | 42448.8 |       2.162 |
|          37 | 6476 |   6171   | 19506.3 |  4395.5  | 41281   |       2.158 |
|          38 | 6512 |   6389   | 19734.9 |  4670    | 41272   |       2.17  |
|          39 | 6593 |   5960   | 19262.1 |  4111    | 41314   |       2.197 |
|          40 | 6531 |   5894   | 19145   |  4007    | 41281   |       2.176 |
|          41 | 6525 |   5937   | 19347.4 |  4020    | 41314   |       2.174 |
|          42 | 6497 |   5934   | 19154.3 |  4036    | 41314   |       2.165 |
|          43 | 6472 |   5949   | 19340.5 |  4079    | 42457   |       2.156 |
|          44 | 6436 |   5978   | 19049.1 |  4093    | 41113   |       2.144 |
|          45 | 6314 |   6006   | 19199.9 |  4111    | 41064   |       2.104 |
|          46 | 6160 |   5949   | 19305.3 |  3999    | 41269   |       2.052 |
|          47 | 6069 |   5806   | 18553.3 |  3971    | 39321   |       2.022 |
|          48 | 6078 |   5910   | 18998.1 |  3998    | 40593   |       2.025 |
|          49 | 6154 |   5949   | 18993   |  4000    | 41113   |       2.05  |


## 4. Route-wise variation

| route               |     n |   days_left_min |   days_left_max |   days_left_distinct |   median_fare_le7d |   median_fare_ge21d |   short_vs_long_ratio |
|:--------------------|------:|----------------:|----------------:|---------------------:|-------------------:|--------------------:|----------------------:|
| Delhi-Mumbai        | 15289 |               1 |              49 |                   49 |            14408.5 |                5857 |                2.46   |
| Mumbai-Delhi        | 14809 |               1 |              49 |                   49 |            14199   |                5915 |                2.4005 |
| Delhi-Bangalore     | 14012 |               1 |              49 |                   49 |            11940   |                4500 |                2.6533 |
| Bangalore-Delhi     | 13756 |               1 |              49 |                   49 |            12319   |                4500 |                2.7376 |
| Bangalore-Mumbai    | 12939 |               1 |              49 |                   49 |            12397   |                6568 |                1.8875 |
| Mumbai-Bangalore    | 12885 |               1 |              49 |                   49 |            13182   |                6450 |                2.0437 |
| Mumbai-Kolkata      | 12602 |               1 |              49 |                   49 |            13293   |                5949 |                2.2345 |
| Delhi-Kolkata       | 11934 |               1 |              49 |                   49 |            14215   |                6454 |                2.2025 |
| Kolkata-Mumbai      | 11467 |               1 |              49 |                   49 |            13878   |                6067 |                2.2875 |
| Delhi-Chennai       | 10780 |               1 |              49 |                   49 |            13822   |                4979 |                2.7761 |
| Kolkata-Delhi       | 10506 |               1 |              49 |                   49 |            14789   |                6354 |                2.3275 |
| Mumbai-Hyderabad    | 10470 |               1 |              49 |                   49 |            11664   |                4689 |                2.4875 |
| Mumbai-Chennai      | 10130 |               1 |              49 |                   49 |            14074   |                4877 |                2.8858 |
| Hyderabad-Mumbai    | 10064 |               1 |              49 |                   49 |            13589   |                4783 |                2.8411 |
| Bangalore-Kolkata   | 10028 |               1 |              49 |                   49 |            15127.5 |                7004 |                2.1598 |
| Kolkata-Bangalore   |  9824 |               1 |              49 |                   49 |            14620   |                7053 |                2.0729 |
| Chennai-Delhi       |  9783 |               1 |              49 |                   49 |            13443   |                5206 |                2.5822 |
| Chennai-Mumbai      |  9338 |               1 |              49 |                   49 |            16488   |                5037 |                3.2734 |
| Delhi-Hyderabad     |  9328 |               1 |              49 |                   49 |            11310   |                5772 |                1.9595 |
| Bangalore-Hyderabad |  8928 |               1 |              49 |                   49 |            13187   |                6262 |                2.1059 |


## 5. Airline-wise variation

| airline   |      n |   median_fare_le7d |   median_fare_ge21d |   short_vs_long_ratio |   days_left_distinct |
|:----------|-------:|-------------------:|--------------------:|----------------------:|---------------------:|
| Vistara   | 127859 |              19383 |                9734 |                1.9913 |                   49 |
| Air India |  80892 |              16593 |                6578 |                2.5225 |                   49 |
| IndiGo    |  43120 |               8947 |                3772 |                2.372  |                   49 |
| Go First  |  23173 |               7412 |                5087 |                1.457  |                   49 |
| AirAsia   |  16098 |               7423 |                2767 |                2.6827 |                   49 |
| SpiceJet  |   9011 |               7425 |                4942 |                1.5024 |                   49 |


## 6. Ablation feasibility

| variant                                                         | constructible   | what_can_be_inferred                                                                                                                                        | what_cannot_be_inferred                                                                                                                                                | evidence                                                                                                       |
|:----------------------------------------------------------------|:----------------|:------------------------------------------------------------------------------------------------------------------------------------------------------------|:-----------------------------------------------------------------------------------------------------------------------------------------------------------------------|:---------------------------------------------------------------------------------------------------------------|
| A. With days_left (as published)                                | yes             | booking-window effects are learnable; the model can price the same itinerary at different lead times, which is the SIH problem statement's core requirement | the mechanism (demand vs revenue-management) and any causal claim; the capture date of each observation is unknown, so 'days before departure' is trusted as published | days_left adds 0.0710 R² (7.31% of explainable log-fare variance) over route/cabin/airline/duration cell means |
| B. Without days_left (booking window dropped)                   | yes             | route, carrier, cabin, duration and stop effects; a fare level per itinerary family                                                                         | any 'book now vs wait' statement; the same itinerary is mis-priced across lead times, and MAE will be dominated by booking-window variation the model cannot see       | cell-mean R² falls from 0.9707 to 0.8997 when days_left is removed                                             |
| C. With reconstructed booking_date (departure_date - days_left) | no              | nothing extra: the derived date is algebraically determined by two columns already present, so it adds no information and no independent observation        | genuine capture chronology. Because this corpus has no departure_date, the derived date cannot even be computed; manufacturing one would be fabrication                | not available in this corpus: 'departure_date' column absent                                                   |


## 7. Verdict

`days_left` is present for 100.0% of rows with 49 distinct
values spanning 1–49 days. The booking-window signal is **sufficiently
represented to be modelled** and adds measurable explanatory power
(`0.070963` R² over route/cabin/airline/duration cell means).

What is **not** available: an independent booking timestamp, a travel date, or any evidence of the
actual capture chronology. `days_left` is trusted exactly as the publisher derived it. No booking
timestamp and no travel date were synthesised anywhere in this pipeline.
