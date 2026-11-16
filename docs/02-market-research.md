# 02 — Competitor and Market Research (Task 2)

**Evidence discipline.** Each claim below is tagged:

- **[V]** verified in the vendor's own documentation or help centre (URL in `SOURCES.md`).
- **[A]** assumption or inference by us, not stated by the vendor.

Nothing here should be read as an accuracy benchmark: no vendor publishes a reproducible evaluation
methodology, and we have run no independent test of any of them.

---

## 2.1 Google Flights

**Functionality [V].** Metasearch over offers from "over 300 travel partners, including airlines,
online travel agencies and aggregators"; date grid and price graph for flexible dates; filters;
price tracking with email notifications; emissions estimates.

**Prediction / tracking capability [V].**
- Price history + "price insights": current fare labelled low / typical / high versus past averages
  for the same route.
- "Cheapest time to book" insight shown "for searches with reliable trend data" — i.e. the vendor
  itself gates the feature on data sufficiency.
- Price tracking: notification when prices for a tracked route are likely to rise, **including an
  estimate of how much and the vendor's confidence in that estimate**.
- A "price guarantee" badge exists for some itineraries (refund of the difference if the fare drops).

**Limitations relevant to us.**
- No public, documented developer API for fare history or prediction **[A]** — the product is a
  consumer UI; any third-party "Google Flights API" is unofficial and out of ToS.
- Insight availability is conditional and route-dependent; the underlying method and error
  distribution are not published **[A]**.
- Not a fare *estimator*: it compares to observed history rather than returning a parameterised
  estimate with a per-feature explanation.

**Differentiation opportunity.** Publish the method, the metrics and the error distribution; expose a
documented API; show per-feature attribution (why this price, which driver dominates).

## 2.2 Skyscanner

**Functionality [V].** Metasearch/aggregator; month view, "cheapest month" and whole-year views;
"Everywhere" destination inspiration; nearby-airport search; price alerts on saved flights; Saved
lists.

**Prediction / tracking capability [V].**
- Month/year views display **estimated** prices derived from prices *found by users in the last 8
  days* — the vendor states these are estimates and that prices change constantly.
- Price Alerts notify on fare change for a saved search; no vendor-published forward forecast model.

**Limitations relevant to us.**
- The "price" shown in flexible-date views is a recent-observation estimate, not a model prediction
  conditioned on booking window.
- No public prediction API for third-party use **[A]**.
- Alerts are reactive (change detection), not anticipatory (forecast).

**Differentiation opportunity.** Model-conditioned estimates (route + date + airline + duration +
booking window) rather than recency-based aggregation; explain the estimate and show its interval.

## 2.3 Kayak

**Functionality [V].** Metasearch across airlines/OTAs; Price Forecast (a.k.a. Price Trend) graph;
Price Alerts; "buy now / wait" advice; confidence level displayed with the forecast.

**Prediction / tracking capability [V].**
- Price Forecast analyses search queries to forecast whether the price **for a destination and dates
  is likely to go up or down over the next seven days**.
- The vendor states predictions "can never be perfect", that it therefore shows a confidence level,
  and that it monitors prediction accuracy daily by re-checking tracked flights.
- Advice is directional plus confidence; it explicitly recommends booking a good price rather than
  waiting on the forecast.

**Limitations relevant to us.**
- Horizon is 7 days and direction-only; no fare amount, no per-feature explanation.
- Method and error rates are not published **[A]**.
- No public API for the forecast **[A]**.

**Differentiation opportunity.** Absolute fare estimate + interval, not just direction; longer
horizon framing (booking window as an explicit input); transparent feature importance; open metrics.

## 2.4 Hopper

**Functionality [V].** Mobile-first OTA (flights, hotels, cars) with "Price Prediction" and
"Price Watch": recommends **book now or wait**, predicts how prices will fluctuate before departure,
and keeps monitoring after booking.

**Prediction / tracking capability [V].**
- Vendor states it collects "more than one billion individual, real-time flight prices each day",
  archives a very large historical price corpus, and predicts from past behaviour.
- Vendor states Price Prediction "gets it right 95% of the time" and that 2015 average predictions
  were within $5. **This is a vendor marketing claim**; there is no published test set, label
  definition or error distribution. Treat as unverified.
- Third-party coverage reports a post-2020 change in how much history the model weights.

**Limitations relevant to us.**
- Proprietary, unauditable; the accuracy number cannot be reproduced.
- Directional recommendation, not a fare estimate with an interval and drivers.
- Requires proprietary GDS/OTA data scale — not reproducible for a student project.
- Consumer app only; no public prediction API **[A]**.

**Differentiation opportunity.** Full reproducibility and humility: publish data provenance, split
method, metrics, calibration, and an explicit "where this model is unreliable" section. That is a
defensible SIH story, and it is honest.

## 2.5 Capability matrix

| Capability | Google Flights | Skyscanner | Kayak | Hopper | **This project (target)** |
|---|---|---|---|---|---|
| Fare history visualisation | Yes [V] | Recent-observation estimates [V] | Trend graph [V] | Yes (in-app) [V] | Yes, from stored observations |
| Forward forecast | Insight + tracking estimate [V] | Not published | 7-day direction + confidence [V] | Buy/wait + predicted price [V] | Point estimate + interval for given inputs |
| Fare **amount** prediction | No | No | No | Yes (predicted price) [V] | Yes |
| Per-feature explanation | No | No | No | No | **Yes (SHAP/permutation)** |
| Public documented API | No [A] | No [A] | No [A] | No [A] | **Yes** |
| Published methodology / metrics | No | Partial (8-day estimate) [V] | Partial (confidence) [V] | No | **Yes** |
| Reproducible by a third party | No | No | No | No | **Yes** |
| Booking / ticketing | Yes | Yes | Yes (via partners) | Yes | **No (out of scope)** |

## 2.6 Relevant technologies (not competitors)

| Technology | Role for us | Note |
|---|---|---|
| **Amadeus for Developers (Self-Service)** | Official fare offer source if live augmentation is needed | Test env uses limited **cached** data at 10 TPS with a free monthly quota (Flight Offers Search: 2,000 test calls); production is pay-as-you-go at 40 TPS. Flight Offers Search does **not** return low-cost carriers, nor American Airlines, Delta or British Airways. A separate *Flight Price Analysis* API returns itinerary price metrics. **No bulk historical fare archive is offered.** [V] |
| **Duffel** | Alternative offer source; self-serve signup | Test mode is free and sandboxed (`duffel_test_` tokens); live mode requires account verification/KYC. Published fees: $3.00 per confirmed order, $2.00 per ancillary, 1% managed content, $0.005 per search above a 1,500:1 search-to-book ratio. **No historical fare archive.** [V] |
| **BTS DB1B / DB1C** (US DOT) | Public ticket-level fare microdata, US domestic only | DB1B: quarterly 10% ticket sample, collection ended July 2025; DB1C: monthly 40% sample from July 2025. Ticket-level fare, origin/destination, carrier, itinerary. **No booking date** → no booking-window feature. [V] |
| **Travelpayouts / Aviasales Data API** | Cached recent prices for route/date pages | Data comes from a cache of users' searches, retained roughly 48 hours to 7 days depending on endpoint; monthly-average style endpoints exist. Token required. **Not a historical archive.** [V] |
| **OpenFlights / OurAirports** | Airport, airline, route reference data (IATA/ICAO codes, coordinates, timezones) | Needed for the `airports`/`airlines` tables and city↔airport resolution. Fares are **not** included. Licence must be recorded at acquisition. [A on details] |

## 2.7 Market conclusion

Every major consumer product predicts **direction** or gives **advice**; almost none returns an
auditable **fare amount with an interval and per-feature drivers** through a documented API, and none
publishes a reproducible evaluation. That gap — not raw prediction accuracy — is where a small,
transparent, well-documented system is genuinely differentiated, and it is the honest framing for a
hackathon demo. Competing on accuracy against Hopper's proprietary data scale would be an unprovable
claim; competing on transparency and engineering rigour is a defensible one.
