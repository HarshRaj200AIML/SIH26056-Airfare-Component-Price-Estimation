# 05 — Dataset Feasibility Study (Task 5)

**This document contains no fare observations of its own.** It describes what sources exist, what
they actually contain (with sources), what is missing, and what that means for feasibility.

---

## 5.1 Evaluation of data sources

### 5.1.1 Kaggle "Flight Price Prediction" (Shubham Bathwal) — primary candidate

| Aspect | Detail |
|---|---|
| Availability | Public Kaggle dataset page; downloadable after Kaggle sign-in. Widely mirrored (mirrors often report CC0/MIT, **the canonical page's licence must be recorded at acquisition** — do not assume a permissive licence from a mirror). |
| Provenance | As documented by the uploader: collected with the Octoparse scraping tool from EaseMyTrip, in two parts (economy and business), **50 days: 11 Feb – 31 Mar 2022**, "300,261 distinct flight booking options". |
| Fields | `airline` (6 carriers), `flight` (flight code), `source_city`/`destination_city` (6 metros), `departure_time`/`arrival_time` (**binned into 6 slots**), `stops` (`zero`/`one`/`two_or_more`), `class` (Economy/Business), `duration` (hours), **`days_left`**, `price` (INR). |
| Historical vs live | Historical snapshot only. Static; no updates, no live query. |
| Access requirements | Kaggle account + CLI token. No fee. |
| Licensing / usage | Research/education use; **scraped data with unclear original ToS** → an ethical/legal caveat that must be stated, not hidden. Do not redistribute the raw file if the licence forbids it. |
| Booking timestamp | **Absent.** `days_left` exists, therefore the capture date is *inferable* as `departure_date − days_left`, but no absolute booking timestamp is provided. |
| Suitability | **High for Phase 2 modelling**, medium for a 2026 demo. It is the only readily available corpus that contains a genuine booking-window feature (`days_left`), which the problem statement explicitly requires. Its limits: single market, 50-day capture window, 6 metros, binned times, no airports/return legs, no ancillaries. |

### 5.1.2 Kaggle "Flight Fare" / "Flight Price" (10683-row) family

| Aspect | Detail |
|---|---|
| Fields | `Airline`, `Date_of_Journey`, `Source`, `Destination`, `Route`, `Dep_Time`, `Arrival_Time`, `Duration` (e.g. "2h 50m"), `Total_Stops`, `Additional_Info`, `Price`. |
| Historical vs live | Static snapshot, ~2019 (journey dates present in the data). |
| Booking window | **Absent, and not inferable** — no capture date, no `days_left`. Only journey dates. |
| Suitability | Useful as a **secondary/generalisation corpus** and for route/stop/duration effects; unusable for booking-window modelling. Good for an ablation: "model without booking window" vs "with". |

### 5.1.3 Amadeus for Developers (Self-Service)

| Aspect | Detail |
|---|---|
| What it provides | Current flight offers: Flight Offers Search (400+ airlines), Flight Offers Price (price confirmation), Flight Price Analysis (`/v1/analytics/itinerary-price-metrics`) returning price metrics for an itinerary, plus ancillary/seat/branded-fare APIs. |
| Historical fares | **No bulk historical fare archive is offered** by the Self-Service catalog. Continuous price history would have to be *built by polling* and stored by us. |
| Known exclusions | Flight Offers Search does not return low-cost carriers, nor American Airlines, Delta or British Airways (per Amadeus docs/FAQ). For India this is significant: IndiGo/SpiceJet-type LCC coverage is a real gap. |
| Access | Free signup, API key + secret, OAuth2 token. Test environment uses **limited cached data**, 10 TPS, free monthly quota (Flight Offers Search: **2,000** test calls/month). Production: pay-as-you-go, 40 TPS, real-time data. |
| Licensing | Per-call commercial terms; the free quota is for building/testing. Quota-constrained ⇒ cannot collect a large training corpus for free. |
| Suitability | **Good for a live-augmentation demo and a small own-collected observation set** (e.g. daily polls of 5 routes × 30 days), not for the primary training corpus. Also a strong "production data path" story in the architecture. |

### 5.1.4 Duffel

| Aspect | Detail |
|---|---|
| What it provides | Flight search → offer → order flow across airline content; ancillaries; changes/cancellations. Test mode sandboxed with airline sandboxes. |
| Historical fares | **None.** It is a booking API, not a fare-history product. |
| Access | Self-serve signup; test tokens (`duffel_test_`) immediately; **live mode requires account verification/KYC** ("tell us your type of business", verify details). |
| Cost (published) | $3.00 per confirmed order, $2.00 per paid ancillary, 1% of order value for managed content, $0.005 per search beyond a 1,500:1 search-to-book ratio, 2% currency conversion. |
| Suitability | Not a training-data source. Useful to show a **realistic production integration path** and to acknowledge that live inventory requires commercial onboarding. |

### 5.1.5 US DOT BTS Origin & Destination Survey (DB1B / DB1C)

| Aspect | Detail |
|---|---|
| Contents | Ticket-level microdata: dollar value paid per passenger, reporting/operating carrier, origin/destination, itinerary path, coupons, miles. Three tables (Ticket/Market/Coupon). |
| Sampling | DB1B: **10% sample, quarterly**, collection ended **July 2025**. DB1C: **monthly, 40% sample** effective July 2025. |
| Booking date | **Absent.** Records are quarterly/monthly aggregates of tickets flown, not price quotes over time. |
| Coverage | US domestic points only (international reporting restricted). |
| Access/licence | Public US government data, free download (TranStats / BTS product files); attribution expected. |
| Suitability | Excellent for *fare-structure* research (distance, carrier, routing effects) and a robustness check; **unusable for booking-window modelling** and out of geographic scope for an India demo. |

### 5.1.6 Travelpayouts / Aviasales Data API

| Aspect | Detail |
|---|---|
| Contents | Cached prices from users' searches: cheapest tickets for dates, grouped/calendar prices, monthly averages for a route. |
| Retention | Data comes from a cache; retention is on the order of **48 hours to 7 days** depending on endpoint (vendor states 2–7 days; "last 48 hours" for the dated-prices endpoint). |
| Historical archive | **No.** No long-range historical fare series. |
| Access | Free affiliate token from the Travelpayouts profile; rate limits documented; affiliate-attribution terms. |
| Suitability | A cheap way to **build a small self-collected observation set** (poll routes daily, store snapshots) and to demo trend charts. Not a training corpus. |

### 5.1.7 Reference data (not fares)

`OpenFlights` / `OurAirports` / national registry datasets provide airports (IATA/ICAO, lat/lon,
timezone, city, country) and airlines (IATA/ICAO, name, country). Needed to populate `airports` and
`airlines`, resolve city↔airport, and compute great-circle distance as a feature. Licences differ
(ODbL for OpenFlights-derived data in common distributions); **record the exact licence at
acquisition**. Fares are not included.

## 5.2 Comparison summary

| Source | Fare data | Booking window | History depth | Free? | Suitable as |
|---|---|---|---|---|---|
| Kaggle 300k (EaseMyTrip) | Yes | **Yes (`days_left`)** | 50-day capture, 2022 | Yes (licence to record) | **Primary training corpus** |
| Kaggle 10.7k | Yes | No | ~2019 snapshot | Yes | Secondary / ablation |
| Amadeus Self-Service | Live offers | We would create it | None (quota-limited polling) | Test quota only | Live augmentation |
| Duffel | Live offers | We would create it | None | Test mode | Production-path illustration |
| BTS DB1B/DB1C | Yes (ticket-level) | **No** | 1993–2025, quarterly/monthly | Yes | Fare-structure research |
| Travelpayouts | Cached recent | Implicit only | 2–7 days | Free token | Small self-collected set |
| OpenFlights/OurAirports | No | — | — | Yes | Dimension tables |

**Conclusion.** The project is feasible *because* one public corpus contains a real booking-window
feature. No free source provides a long, bookable, live fare history; anything claiming otherwise is a
misreading of a search API as an archive.

## 5.3 Proposed dataset schema (canonical, storage-agnostic)

| Column | Type | Required | Description / derivation |
|---|---|---|---|
| `record_id` | UUID / string | yes | Stable row identity (hash of natural key + capture) |
| `source_city` | string (city code) | yes | Origin city, canonicalised |
| `destination_city` | string (city code) | yes | Destination city, canonicalised |
| `source_airport` | string(3) IATA | nullable | Not in Kaggle corpus; from reference data when available |
| `destination_airport` | string(3) IATA | nullable | as above |
| `airline` | string | yes | Carrier, canonicalised to `airlines.code` |
| `flight_number` | string | nullable | Not a model feature in v1 (high cardinality); retained for joins |
| `cabin_class` | enum | yes | `economy` / `business` |
| `departure_date` | date | yes | Travel date |
| `departure_time` | time or slot | yes | Raw time if available, else canonical slot enum |
| `arrival_time` | time or slot | yes | as above |
| `duration_minutes` | int | yes | Normalised from "2h 50m" / hours |
| `stops` | smallint | yes | 0/1/2 (2 = "two_or_more") |
| `booking_timestamp` | timestamptz | **nullable** | Present only if the source captured it |
| `booking_date` | date | **derived** | `departure_date − days_left` when `days_left` exists; else null |
| `days_left` | smallint | yes* | Booking window; *source-provided in the Kaggle corpus |
| `fare_price` | numeric(10,2) | yes | Target; single adult, one direction, incl. taxes, INR |
| `currency` | char(3) | yes | `INR` for the reference corpus |
| `captured_at` | timestamptz | nullable | When the row was collected (unknown for scraped corpora) |
| `source_name` | string | yes | Provenance for auditing (`kaggle_easemytrip_2022`) |
| `data_version` | string | yes | DVC/version tag of the snapshot |
| `is_synthetic` | boolean | yes | **Always false for training data**; synthetic rows only for pipeline smoke tests, flagged |

Derived features are computed in the pipeline, not stored raw: `dow`, `month`, `is_weekend`,
`dep_hour_bucket`, `route = source||'-'||destination`, `distance_km` (haversine), `is_holiday`,
`days_to_nearest_holiday`.

## 5.4 Missing-data risks

| Risk | Evidence | Impact | Mitigation |
|---|---|---|---|
| **No booking timestamp** | Kaggle corpus documents `days_left` only; mirrors confirm no timestamp column | Cannot audit the booking-window computation against real booking events; cannot build a true time-series of quotes | Treat `days_left` as authoritative source data; derive `booking_date` for display only and label it derived; never claim real-time capture |
| No airport-level granularity | `source_city`/`destination_city` are cities | Cannot model airport choice (DEL vs. nearby) or terminal effects | City-level model v1; airport enrichment is Phase 4 and requires a source with airports |
| Times binned, not exact | `departure_time` ∈ 6 slots | Loses fine-grained time-of-day pricing | Keep slot as categorical; if a source has exact times, add cyclical hour features |
| No ancillaries / fare brand | No baggage/seat/flexibility fields | Target is a base fare, not total trip cost | Document; add an "effective fare" caveat in UI copy |
| Single market, 50-day capture | Uploader's description | Seasonality and market shift not represented | Chronological holdout; report metrics per month; explicitly limit claims |
| No return-trip / multi-city | Only single-direction rows | Round-trip pricing behaviour unmodelled | Out of scope, stated |
| Class imbalance | Business is a minority | Aggregate metrics hide business-class error | Report per-class metrics; consider class-weighted loss |
| Duplicate/near-duplicate rows | Scraped data often repeats the same option across captures | Row-count inflation and optimistic metrics | Deduplicate on natural key (`route, airline, flight, departure_date, days_left`), report dedup count |
| Currency drift | 2022 INR values | Absolute errors in 2026 INR are not directly comparable | State the period; do not convert without a documented rate |

## 5.5 Data leakage risks

| Leak | Mechanism | Prevention |
|---|---|---|
| **Temporal leakage** | Random split mixes later capture dates into training | Chronological split by `departure_date` (and `booking_date` where known); document the cut dates |
| **Booking-window leak** | Using information only known *after* booking (e.g. the fare at a later `days_left` for the same itinerary) | One row = one decision point; never join multiple capture snapshots of the same itinerary into one feature vector |
| **Target encoding leak** | Mean-fare-per-airline computed on all rows including test | Fit encoders inside each CV fold on training folds only; use out-of-fold encoding |
| **Group leak** | The same itinerary (same flight, same date) appearing in train and test with different `days_left` | Group-aware split: group by `route+airline+flight_number+departure_date`; assert zero group overlap between splits |
| **Duplicate leak** | Exact duplicates split across train/test | Deduplicate before splitting |
| **Post-hoc features** | `duration` derived from actual flown time, or prices from a later crawl | Feature provenance table: every feature declares its source column and its availability time |
| **Target in features** | Any price-derived aggregate left in the feature set | Automated check: no feature may be a function of `fare_price` |
| **Split-induced optimism from hyperparameter tuning** | Tuning on the test set | Three-way chronological split (train / validation / test); test touched once, logged |

## 5.6 What the absence of booking-window data would mean

If a corpus lacks both `booking_timestamp` and `days_left` (e.g. the 10.7k Kaggle set, BTS, a raw
offers API dump without capture times), then:

1. **The headline feature of the problem statement cannot be modelled.** `days_left` is the single
   strongest driver of fare in practice; without it, the model predicts a route/airline/date-average
   fare and will systematically mis-price the same itinerary at 60 vs. 3 days out.
2. **The "when to book" narrative disappears** — the product can compare airlines and dates, but
   cannot answer "is this price good *for this booking window*".
3. **Reported MAE becomes misleadingly good or bad** depending on the mix of booking windows in the
   snapshot: a corpus captured at a single `days_left` value has artificially low variance, so MAE
   looks small without the model having learned anything about timing.
4. **Required honest fallback:** model v0 without booking window, reported as an ablation with an
   explicit limitation, plus a documented requirement to collect our own time-stamped snapshots
   (daily polling of a small route set through a licensed API) before claiming booking-window
   capability.

Therefore: **Phase 2 starts only if a corpus with `days_left` (or a self-collected time-stamped
observation set) is secured.** Otherwise the project scope must be formally reduced to
"route/airline/date fare estimation" and the SIH problem statement's booking-window requirement
declared unmet — not quietly ignored.

## 5.7 Data acquisition and provenance protocol (Phase 2)

1. Download, compute SHA-256, record URL, licence text, retrieval date in `docs/SOURCES.md` and
   `data/PROVENANCE.md`.
2. Store the immutable raw file in `data/raw/` (git-ignored or DVC-tracked), never edited in place.
3. Write a `data/README.md` describing fields, row counts, dedup counts, and the exact transformations
   to the canonical schema.
4. Any synthetic data used for pipeline tests must live in `tests/fixtures/` with `is_synthetic=true`
   and must never enter a training run.
