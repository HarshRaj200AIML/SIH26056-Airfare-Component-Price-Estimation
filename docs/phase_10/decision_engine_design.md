# Phase 10 — Buy Now vs Wait: decision engine design

## 1. What the advisor is allowed to conclude

The Phase 3 model (`phase3-v1.0.0`) maps one itinerary — airline, cabin, route, duration, stops,
`days_left` — to a fare estimate with a split-conformal interval. It was trained on a corpus that
contains **no departure date and no booking timestamp**, so it cannot know seasonality, weekday,
holiday or remaining inventory, and it has never been fitted to predict a later price. There is
therefore no forecasting model to expose and none is implied.

The advisor answers one narrower, answerable question:

> Given what this model expects for this itinerary and how wrong it is known to be, is the fare I was
> quoted cheap, expensive or indistinguishable from that expectation?

That question is answered by a **deterministic rule set over evidence** (`backend/app/services/
decision_engine.py`), not by a model of future prices.

### Hard prohibitions encoded in the implementation

| Prohibited | Why | Where enforced |
| --- | --- | --- |
| Predicting that the fare will rise or fall | No departure date / booking time in the corpus; no forecasting model exists | `decision_engine` docstring, all rationales, `limitations`, `provenance.observed = false` |
| Fabricating a probability of a drop | Nothing is calibrated on future prices | Rationales carry no probability; tests assert the word never appears |
| Saying WAIT means "the price will fall" | WAIT is a value judgement against the model's band | Rule 6 rationale states "not a forecast that the fare will fall" |
| Answering when the evidence cannot separate the quote | Inside the interval the model's own error dominates | Rule 7 → `insufficient_evidence` |
| Promising savings | The band is model error, not a market range | `SavingsRange.note`; savings are a range against the band only |

## 2. Inputs

| Input | Source | Required | Role |
| --- | --- | --- | --- |
| itinerary (`airline`, `source_city`, `destination_city`, `duration`, `stops`, `days_left`, `cabin`, optional slots) | `AdviceRequest` (extends `PredictionRequest`) | yes | fed unchanged to `ModelService.predict` |
| `quoted_fare` | caller | no | the offer being judged; absent ⇒ rule 1 |
| `max_budget` | caller | no | hard affordability constraint |
| `risk_preference` (`low`/`medium`/`high`) | caller, default `medium` | no | scales the tolerance band only |

Validation is inherited, not re-implemented: the advisor accepts exactly the itineraries `/predict`
accepts, and predictor-side rejections (`UNKNOWN_CATEGORY`, `OUT_OF_SUPPORT`, schema errors) surface
unchanged. There is a single prediction path (`ModelService`), so the advisor can never drift from the
estimate shown on the Results page — a test asserts the point estimate and both bounds are identical.

## 3. Evidence

* **Estimate** `E` — the model's point prediction.
* **Interval** `[L, U]` — split-conformal, Mondrian-calibrated by cabin, 80 % nominal and 81.92 %
  measured coverage on the Phase 3 test split.
* **Tolerance band** `[L*, U*]` — the interval scaled around `E` by a risk factor `k`:
  `L* = E − (E − L)·k`, `U* = E + (U − E)·k`, with `k = 1.15 / 1.00 / 0.85` for low/medium/high risk.
  A cautious traveller needs a larger deviation before acting; an aggressive one acts sooner. The
  model's interval itself is never altered by `k`.
* **Relative band width** `w = (U − L) / E`.
* **Confidence** — from relative half-width `(U−L)/(2E)`: `≤ 0.15` high, `≤ 0.30` medium, else low;
  `unknown` whenever the decision is `insufficient_evidence`. Confidence is independent of risk so a
  preference cannot be mistaken for evidence.

## 4. Rules (first match wins)

| # | Condition | Decision | `reason_code` | Confidence |
| --- | --- | --- | --- | --- |
| 1 | no `quoted_fare` | `insufficient_evidence` | `no_quote` | unknown |
| 2 | `w > 1.50` | `insufficient_evidence` | `interval_too_wide` | low |
| 3 | quote > budget **and** `E > budget` | `insufficient_evidence` | `budget_below_estimate` | unknown |
| 4 | quote > budget (and `E ≤ budget`) | `wait` | `over_budget` | from band |
| 5 | quote < `L*` | `book` | `quote_below_band` | from band |
| 6 | quote > `U*` | `wait` | `quote_above_band` | from band |
| 7 | otherwise | `insufficient_evidence` | `quote_within_band` | from band |
| — | interval missing entirely | `insufficient_evidence` | `interval_unavailable` | unknown |

Notes on the ordering:

* Budget precedes the band rules: a quote the user cannot afford is not a "book" even if it looks
  cheap, and rule 3 refuses to recommend waiting when even the model's expectation busts the budget —
  no recommendation can satisfy that constraint.
* Rule 2 protects against a degenerate band: if the model's own error is wider than one and a half
  times its estimate, any comparison is noise.
* Rule 6's savings range is `[quote − U, quote − E]` — the possible overpayment against the model's
  band, with the model's own error as the lower edge. It is not a price-drop estimate.
* Rule 7 is the scientifically important one: inside the interval the model cannot tell a good fare
  from a bad one, so the honest output is `insufficient_evidence`, not a coin flip.

### Why the width limit is 1.50 and not 0.80

The first implementation refused at `w > 0.80`. The real artefact's 80 % conformal bands are about
±55 % of the estimate, i.e. `w ≈ 1.10` for a typical economy itinerary (Delhi→Mumbai: 3,390.58
[1,519.43, 5,261.73] ⇒ `w = 1.104`), so *every* real itinerary would have returned
`interval_too_wide` and the feature could never answer. Raising the limit to 1.50 keeps ordinary
itineraries actionable while flagging them `low` confidence — the width of the band is propagated as
confidence rather than hidden as a veto. The threshold is a documented policy choice, not a model
parameter, and is covered by a test with a synthetic 170 %-wide band.

## 5. Worked examples (live API, PostgreSQL, phase3-v1.0.0)

Itinerary: IndiGo, Economy, Delhi→Mumbai, 2.17 h, non-stop, 15 days left.
`E = 3,390.58`, interval `[1,519.43, 5,261.73]`, `w = 1.104`, confidence `low`.

| Quoted | Budget | Rule | Decision | Output |
| --- | --- | --- | --- | --- |
| 1,200 | — | 5 (`1,200 < 1,519.43`) | `book` | "cheaper than the model expects … cannot promise the price will not fall further" |
| 4,000 | — | 7 (inside interval) | `insufficient_evidence` | "cannot be separated from the model's own error" |
| 6,500 | — | 6 (`6,500 > 5,261.73`) | `wait` | overpayment range 1,238.27 – 3,109.42 INR |
| 6,500 | 5,000 | 4 | `wait` (`over_budget`) | quote exceeds budget; estimate fits it |
| 6,500 | 2,000 | 3 | `insufficient_evidence` | neither quote nor estimate fits the budget |
| — | — | 1 | `insufficient_evidence` (`no_quote`) | estimate and interval still returned |

## 6. Persistence

A successful comparison writes one `fare_scenarios` row (the inputs, `origin_kind='api'`) and one
`fare_recommendations` row (decision, confidence, `evidence`, estimate/bounds/quoted/savings,
`risk_preference`, rationale, model version) in a single transaction, with the scenario flushed first
because the recommendation references it by foreign key. `evidence` is `quoted_fare` when a quote was
compared and `model_estimate` otherwise — the schema never lets an estimate masquerade as an observed
price. A database outage sets `persisted: false` and leaves the recommendation intact, matching the
Phase 4 prediction path.

## 7. Testability

The rules are a pure function (`decide(DecisionInput) -> DecisionOutcome`) with no I/O, so each row of
the table above is a unit test against a hand-built band; the endpoint is then tested against the real
artefact, real migrations and a real database. This split is why the rule table can be reviewed as a
specification rather than reverse-engineered from behaviour.
