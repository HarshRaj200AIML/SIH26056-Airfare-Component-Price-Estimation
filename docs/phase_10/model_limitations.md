# Phase 10 — Model and advisor limitations

Everything below is a statement about what this system **cannot** do. It is the authoritative list the
UI, the API and the report draw on; the API repeats a subset in every response's `limitations` array so
a client cannot show an answer without them.

## 1. No fare forecasting

The Phase 2 corpus has **no departure date and no booking timestamp**. `days_left` is used exactly as
published. Consequences:

* No weekday, month, season, festival or holiday effect is modelled.
* No booking-curve or inventory dynamics are modelled: the model does not know how many seats remain.
* No model was ever fitted to predict a later price for the same itinerary, so no claim about future
  prices — direction or magnitude — is supportable.

Therefore the advisor **never** predicts that a fare will rise or fall, never emits a probability of a
price drop, and `wait` is defined only as "this quote is above the model's expectation for this
itinerary". A WAIT answer is not advice to expect a cheaper fare later.

## 2. The interval is model error, not a market range

Bounds come from split conformal prediction over absolute residuals, Mondrian-calibrated by cabin:
80 % nominal, **81.92 % measured** coverage on the Phase 3 test split (Economy 83.42 %, Business
78.39 %). They describe how wrong this model is on this corpus. They are not a fare range an airline
will honour, not a confidence interval for a future price, and not a price-savings estimate.

Typical widths are large: for Delhi→Mumbai Economy the band is 3,390.58 [1,519.43, 5,261.73] — ±55 %,
relative width ≈ 1.10. Business bands are wider in absolute terms (±9,971.65 INR). Because of that:

* most quotes fall **inside** the band, and the honest answer there is `insufficient_evidence`;
* a `book` classification requires the quote to be below the lower bound, i.e. a large deviation;
* confidence is reported as `low` for the ordinary wide bands and is never upgraded by risk
  preference.

Cabin-specific coverage is not perfect: Business coverage is 78.39 % against an 80 % target, so a
Business band is slightly optimistic.

## 3. Known model weaknesses that propagate to the advice

From the Phase 7 model card (`/api/v1/model-info`):

| Weakness | Magnitude | Effect on advice |
| --- | --- | --- |
| Business cabin bias | +956.84 INR mean over-prediction (n = 13,426) | Business estimates are systematically high, so a Business quote is more likely to look acceptable |
| Hyderabad–Bangalore | test MAE 10,503.19 INR, bias +10,170.18 INR (n = 1,450) | On this route the estimate is unreliable; a "cheap" quote may be normal and a "dear" quote may be typical |
| Chennai–Bangalore | test MAE 5,084.27 INR, bias +870.99 INR (n = 1,135) | Same, weaker |
| Irreducible noise | 305 itineraries with different fares at identical published conditions | Even a perfect model could not resolve these; the band absorbs them |

Group-disjoint but not time-based evaluation: no forward-in-time generalisation is claimed. One market
(six Indian metros) and one 2022 collection window limit external validity.

## 4. The quote is taken at face value

The service cannot verify a quoted fare against an airline, GDS or inventory feed. A mistyped quote, a
quote for a different cabin, or a quote including baggage/seat fees produces a confident-looking answer
about the wrong number. The engine treats the quote as data, not truth, and the response labels its
source as a model estimate (`provenance.observed = false`).

Budget comparison is equally literal: taxes, fees and ancillaries are not separated, because the model
predicts a single all-in fare from the corpus.

## 5. Risk preference is not evidence

`risk_preference` scales the tolerance band (×1.15 / ×1.00 / ×0.85). It changes *when* the engine is
willing to speak, never *what the model knows*: the interval, the estimate and the confidence tier are
identical across preferences. A high-risk user will see `wait` on quotes a low-risk user sees as
`insufficient_evidence`; that is a preference effect, not new information.

## 6. Identity and storage

* `/api/v1/advice` is a public endpoint. The optional shared API key used by the history endpoints is a
  **deployment secret, not a user identity**; advice rows are therefore not attributed to a person.
* Recommendations store the itinerary, the quote, the budget, the decision and the model version. They
  store no credential, token or API key (a test asserts no such column exists), and the rationale is
  truncated to 512 characters.
* Because rows are not user-scoped, the endpoint must not be treated as a private record of anyone's
  travel plans. A per-user version would require real authentication, which Phase 10 does not add.

## 7. What would be needed to make a real forecast

Stated so the limitation is not mistaken for an oversight: a corpus with departure dates *and* repeated
observations of the same itinerary over time (or a live fare feed), time-based validation, and a
separate model whose output is a future price distribution. None of that exists here, so the advisor
deliberately stops at comparing a quote with a historical-pattern estimate.
