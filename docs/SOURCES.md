# SOURCES — external claims and where they come from

Every non-obvious external statement in `docs/` is traceable here. Vendor self-descriptions are marked
**[vendor claim]** and are not treated as verified independent fact.

## Competitors

| Claim | Source |
|---|---|
| Hopper "analyzes trillions of data points" to advise book-now-or-wait; Price Prediction is in-app | https://hopper.com/product/price-prediction |
| Hopper collects "more than one billion individual, real-time flight prices each day" and predicts from past price behaviour; powers buy/wait notifications | https://help.hopper.com/en_us/about-our-price-predictions-Hy7cLt_Fv |
| Hopper states it monitors fares from several GDSs via search "shadow traffic", has an archive of ~1 trillion priced itineraries, and that price prediction "gets it right 95% of the time" and 2015 predictions averaged within $5 — **[vendor claim, unverified; no published test set or method]** | https://media.hopper.com/articles/why-we-do-what-we-do-at-hopper |
| Hopper analyses "over 30 billion price points" daily — **[vendor claim]** | http://hopper.com/about |
| WIRED reporting on Hopper's post-2020 model weighting and a 95% accuracy claim attributed to the company — **[secondary reporting of a vendor claim]** | https://www.wired.com/story/airfare-prediction-tools |
| Google Flights compares offers from "over 300 travel partners"; price graph/date grid; price insights (low/typical/high); price tracking | https://support.google.com/travel/answer/7664728 |
| Google Flights upgraded insights show when prices have typically been lowest "for searches with reliable trend data"; price tracking notifies on likely increases | https://blog.google/products-and-platforms/products/travel/google-flights-find-deals/ |
| Google Flights tracking emails include an estimate of how much prices may rise and confidence in each estimate | https://support.google.com/travel/answer/6235879 |
| Google Flights price history/insights and tracking described on the product page; price guarantee badge referenced in Google's 2023 announcement | https://www.google.com/travel/flights · https://blog.google/products-and-platforms/products/travel/google-flights-find-deals/ |
| KAYAK Price Forecast estimates whether price for a destination/dates will go up or down **over the next seven days**, displays a confidence level, states predictions "can never be perfect", and measures daily accuracy by re-checking tracked flights | https://www.kayak.com/c/help/pricing · https://www.kayak.com/help/lowfares |
| KAYAK analyses "over a billion requests for travel information" annually for forecasts | https://www.kayak.com/price-trend-explanation |
| Skyscanner month/year views show **estimated** prices "found by our users in the last 8 days"; prices change constantly | https://help.skyscanner.net/hc/en-us/articles/201150942-How-do-I-find-the-best-prices |
| Skyscanner Price Alerts and Saved lists track fare changes for saved flights | https://www.skyscanner.com/flights/advice/always-get-best-airfare-available-skyscanner-price-alerts |
| Skyscanner flexible-dates views across a month | https://help.skyscanner.net/hc/en-us/articles/201750142-How-do-I-find-the-cheapest-prices-across-a-month |

## Data sources and APIs

| Claim | Source |
|---|---|
| Amadeus Self-Service: free monthly test quota, 10 TPS test / 40 TPS production, test data limited/cached; production pay-as-you-go | https://developers.amadeus.com/pricing · https://developers.amadeus.com/self-service/apis-docs/guides/test-environment-data-collection-746 |
| Amadeus Flight Offers Search covers 400+ airlines; **does not return low-cost carriers, nor American Airlines, Delta, British Airways**; only published rates | https://developers.amadeus.com/self-service/category/air/api-doc/flight-offers-search · https://developers.amadeus.com/support/faq/about-self-service-apis |
| Amadeus Flight Offers Search test quota 2,000 calls/month; Flight Price Analysis endpoint `/v1/analytics/itinerary-price-metrics` exists | https://developers.amadeus.com/pricing |
| Amadeus Flight Offers Price confirms real-time price/availability (i.e. a pricing, not history, API) | https://developers.amadeus.com/self-service/category/air/api-doc/flight-offers-price |
| Duffel test mode is a free sandbox with `duffel_test_` tokens and airline sandboxes; live mode requires account verification/KYC and business details | https://duffel.com/docs/api/overview/test-mode · https://duffel.com/docs/guides/getting-started-with-the-dashboard · https://duffel.com/services-agreement |
| Duffel fees: $3.00/confirmed order, $2.00/paid ancillary, 1% managed content, $0.005/excess search above 1,500:1 search-to-book | https://duffel.com/pricing |
| BTS O&D DB1B: quarterly **10%** ticket sample, collection ended July 2025; DB1C monthly **40%** sample from July 2025; ticket-level fare, origin/destination, carrier, itinerary | https://www.bts.gov/topics/airlines-and-airports/origin-and-destination-survey-data |
| DB1B public record description: continuous 10% sample of airline tickets, full itinerary and dollar amount paid, US points only | https://www.bts.gov/sites/bts.dot.gov/files/DB1B_Record_Description_Product%20for%20bookstore.pdf |
| DB1B availability 1993–2025, quarterly; Ticket/Market/Coupon tables | http://transtats.bts.gov/DatabaseInfo.asp · https://www.transtats.bts.gov/TableInfo.asp |
| Travelpayouts/Aviasales Data API serves prices from a cache of user searches, retained 2–7 days (dated-prices endpoint: last 48 hours); token required | https://support.travelpayouts.com/hc/en-us/articles/203956163-Aviasales-Data-API · https://support.travelpayouts.com/hc/en-us/articles/203956083-Requirements-for-Aviasales-data-API-access |
| Travelpayouts endpoints include `prices_for_dates` (cheapest found in last 48h), calendar, monthly averages | https://travelpayouts.github.io/slate · https://support.travelpayouts.com/hc/en-us/articles/203956163-Data-Access-API |
| Kaggle "Flight Price Prediction" (Shubham Bathwal): 300,261 rows, 11 features, 6 airlines, 6 metros; scraped with Octoparse from EaseMyTrip; collected 11 Feb – 31 Mar 2022; includes `days_left`; features listed | https://www.kaggle.com/datasets/shubhambathwal/flight-price-prediction |
| That corpus's mirror listings report 301,957/300,257 rows, 11–12 columns, `class` present, `days_left` defined as trip date minus booking date; **licence as displayed varies by mirror (CC0/MIT/unspecified) → record the canonical page's licence at acquisition** | https://www.kaggle.com/datasets/youssefkhaled117/flight-price-cleaned · https://www.kaggle.com/datasets/ranafayezz/flight-price-prediction-df · https://www.kaggle.com/datasets/chidinmaokonta/flight-price-prediction-dataset-freshly-cleaned |
| 10,683-row Kaggle flight-fare corpus: `Airline, Date_of_Journey, Source, Destination, Route, Dep_Time, Arrival_Time, Duration, Total_Stops, Additional_Info, Price`; 11 columns | https://www.kaggle.com/datasets/muhammadbinimran/flight-price-prediction · https://www.kaggle.com/datasets/vivekgediya/flight-dataset |

## Explicitly *not* sourced (our assumptions or standard engineering practice)

- "Google Flights, Skyscanner, KAYAK and Hopper publish no public prediction/fare-history API" — we found
  no such documented public API; this is an absence-of-evidence statement, marked **[A]** in doc 02.
- Any statement about a competitor's accuracy, architecture, or data volume **not** quoted above.
- All NFR targets, latency budgets and coverage expectations in doc 04 — these are our engineering
  targets, not measurements.
- Hosting, licensing and pricing of any service not listed here.

## Research date

All sources accessed during Phase 1 preparation, November 2026. Re-verify competitor and API terms before
relying on them at submission time — vendor pages change.
