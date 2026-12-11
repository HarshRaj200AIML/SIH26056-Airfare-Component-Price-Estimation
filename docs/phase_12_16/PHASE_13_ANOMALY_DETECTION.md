# Phase 13 — Fare anomaly detection

Status: **COMPLETE WITH LIMITATIONS**

* Backend: `backend/app/services/anomaly_service.py`, `reference_data.py`,
  `backend/app/schemas/anomaly.py`, `backend/app/api/routes/anomaly.py`.
* Frontend: `frontend/src/pages/AnomalyPage.tsx` at `/anomalies`.
* Tests: `backend/tests/test_phase13_anomaly.py` (14).

## 1. Method: modified z-score against a matched reference group

```
score = 0.6745 · (observed_fare − median) / MAD
```

If MAD is 0 (a degenerate group), the service falls back to an IQR-based scale
(`0.7413 · IQR`); if that is also 0 the fare is scored `0.0`. This is the Iglewicz–Hoaglin estimator:
it uses the median and MAD, so a handful of extreme fares cannot move the baseline the way a mean and
standard deviation would.

Classification (absolute score):

| Range | Classification | Severity |
| --- | --- | --- |
| `< 3.5` | `normal` | `none` |
| `3.5 … < 5.0` | `unusual` | `moderate` |
| `≥ 5.0` | `highly_unusual` | `high` |

`direction` reports whether the fare is above or below the group median. A negative score is a **cheap**
fare and is never called suspicious.

## 2. Reference groups

Distributions come from the training corpus (loaded once, cached), and are used in this cascade, taking
the first group with **at least 30 comparable rows**:

1. route · airline · cabin
2. route · cabin
3. cabin

`insufficient_evidence` is returned when none of them reaches `MIN_REFERENCE_N = 30`; nothing is guessed
and — importantly — the request is **not persisted**, so the history cannot claim precision that does
not exist.

Each scored result returns its `baseline`: group label, `sample_size`, `median_inr`, `mad_inr`,
`p10_inr`, `p90_inr`, `mean_inr` and `minimum_sample`, so the user can see exactly what the fare was
compared with.

## 3. Two expectations, never confused

* `expected_fare` — the robust **reference median** (this is what the score uses).
* `model_estimate` — what the Phase 3 model predicts for the same itinerary.

They are separate fields and the UI labels them separately. Neither is a probability: no likelihood, no
p-value and no confidence is emitted, because the method produces a score, not a probability.

## 4. API

### `POST /api/v1/anomalies/detect`

```json
{
  "airline": "IndiGo",
  "source_city": "Delhi",
  "destination_city": "Mumbai",
  "duration": 2.17,
  "stops": "zero",
  "days_left": 15,
  "cabin": "Economy",
  "observed_fare": 9500
}
```

Verified answer on this machine: score `1.4553` → `normal`, reference median ₹5,284, group
`Delhi→Mumbai · IndiGo · Economy`, `n = 9,982`. Also verified: a route/carrier combination with fewer
than 30 rows returns `status: "insufficient_evidence"` with `classification: null` and no row written.

Response fields: `status`, `classification`, `severity`, `direction`, `score`, `method`,
`observed_fare`, `expected_fare`, `model_estimate`, `residual_pct`, `reason`, `baseline`, `data_source`,
`persisted`, `persistence_note`, `limitations`.

### `GET /api/v1/anomalies/history`

`?limit=&offset=&cabin=&classification=` — newest-first list of persisted `scored` events, with total.

### `GET /api/v1/anomalies/summary`

Counts by classification and cabin, plus `insufficient_evidence_events` (which stays 0 for the reason
above) and a note explaining that counts cover persisted scored fares only.

## 5. Persistence

Table `fare_anomaly_events` (created in migration `0002`, columns reused; the Phase 12–16 migration does not
alter it). One row per scored fare, storing the score, method, reference group, sample size and
sufficiency, so a historical verdict can be audited later.

## 6. Frontend

`/anomalies` scores a fare and renders classification, direction, score, median, model estimate, sample
size and the group; a table lists the ten most recent persisted detections with a cabin filter; the
"Not fraud detection" panel is a permanent part of the page.

## 7. Security

* Public (same policy as `/predict`), rate limited with the shared middleware; `/anomalies/detect` is in
  the limited prefix list.
* All enum fields are validated; unknown values are rejected before the corpus lookup.
* Only aggregate corpus statistics are exposed — no individual training row, and no fare feed.

## 8. Limitations

1. The reference corpus is a 2022 snapshot; a fare is judged against that market, not today's.
2. The corpus has no date dimension (`date_effects_available: false`), so seasonal or
   booking-window-driven price moves look the same as genuinely odd fares.
3. A statistical outlier is **not** evidence of fraud, error or manipulation, and the API says so in
   `reason` and `limitations`.
4. The cascade widens the group when a narrow one is too small; the chosen group is returned, but
   widening changes what "unusual" means.
5. Business fares and thin routes are more likely to fall to `insufficient_evidence`; that is the
   designed behaviour, not a fallback to a guess.
