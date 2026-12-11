# Phase 15 — Eco (emissions) intelligence

Status: **COMPLETE WITH LIMITATIONS**

* Backend: `backend/app/services/eco_service.py`, `backend/app/schemas/eco.py`,
  `backend/app/api/routes/eco.py`.
* Frontend: `frontend/src/pages/EcoPage.tsx` at `/eco`.
* Tests: `backend/tests/test_phase15_eco.py` (14).

## 1. What is computed

```
distance_km   = haversine(city_a, city_b) × 1.08
co2_kg        = distance × passengers × cabin_multiplier × (1 + 0.07 × stops) × 0.15101
co2e_kg       = distance × passengers × cabin_multiplier × (1 + 0.07 × stops) × 0.24587
intensity     = co2e_kg / (distance × passengers) × 1000   [g CO2e per passenger-km]
```

Distance is a great-circle distance between **city reference points** (one lat/lon per trained city),
multiplied by a routing uplift of 1.08 to approximate the flown track rather than the theoretical
shortest path.

Factors are the **UK DESNZ / DEFRA 2024 greenhouse-gas conversion factors for business travel, air,
short-haul**, expressed as kg per passenger-km:

| Quantity | Value | Note |
| --- | --- | --- |
| CO2 | `0.15101 kg/pkm` | economy-class short-haul |
| CO2e | `0.24587 kg/pkm` | includes radiative forcing (non-CO2 effects) |
| Cabin multiplier | Economy `1.0`, Business `2.9` | floor-area / load-factor proxy |
| Per stop | `+7 %` per stop | **project assumption** for the extra climb/cruise cycle |
| Methodology version | `eco-2024-v1` | stamped on every response |

CO2 and CO2e are reported as separate quantities. CO2e is *not* extra CO2; the UI and
`GET /eco/methodology` spell out the difference.

## 2. API

### `POST /api/v1/eco/estimate`

```json
{ "source_city": "Delhi", "destination_city": "Mumbai", "cabin": "Economy", "passengers": 1, "stops": 0 }
```

Verified answer on this machine: `distance_km 1239.9`, `co2_kg_per_passenger 187.24`,
`co2e_kg_per_passenger 304.85`, `grams_co2e_per_passenger_km 245.9`, `cabin_multiplier 1.0`.

The response includes `factor_source`, `factor_version`, `methodology_version`, `data_quality`
(`approximate`), `confidence` (`indicative`), `assumptions[]` and `limitations[]` — the provenance travels
with the number instead of living only in documentation.

### `POST /api/v1/eco/compare`

```json
{
  "routes": [
    { "source_city": "Delhi", "destination_city": "Mumbai" },
    { "source_city": "Delhi", "destination_city": "Chennai", "stops": 1 }
  ],
  "cabin": "Economy",
  "passengers": 1
}
```

Rows are ranked by CO2e per passenger with `difference_vs_lowest_kg` and
`difference_vs_lowest_pct`; `lowest` and `lowest_note` restate which route is lowest and why. No route is
invented: an unknown city is rejected with `422`.

### `GET /api/v1/eco/methodology`

The whole method as data: factors, version, cabin multipliers, distance method and uplift per-stop
uplift, city reference points, formula, assumptions and limitations. The methodology page is generated
from this response, so code and documentation cannot drift silently.

## 3. Persistence

`eco_estimates` rows are written for estimate calls (with the factor version and computed values), so a
past figure can be reproduced. Comparison calls compute and return but do not clutter the table.

## 4. Frontend

`/eco` shows the headline CO2e per passenger, CO2-only, distance, total for the party size, intensity
and provenance; then a comparison table across the same origin and sample destinations, then the
methodology card with assumptions and limitations. The "Not a measured emission" alert is permanent.

## 5. Security and scientific integrity

* Public, rate limited; `/eco/estimate` and `/eco/compare` are in the limited prefix list.
* No external calls, no credentials, no persistence of personal data (passengers is a small integer).
* No emission *measurement* is claimed: the response says `data_quality: approximate` and
  `confidence: indicative`.

## 6. Limitations

1. Great-circle × 1.08 is an approximation of the flown distance; actual tracks, holds and vectoring are
   unknown here.
2. Short-haul factors are applied to every route in the corpus, including the longest ones, where
   long-haul factors (lower per km) would be more appropriate.
3. Business ×2.9 is a coarse proxy; real cabin factors depend on aircraft, configuration and load factor.
4. The +7 % per-stop uplift is a project assumption, not a DEFRA figure, and is labelled as such.
5. No aircraft type, engine, load factor, altitude or contrail modelling is available in this dataset.
6. Figures are not comparable with airline reports, IATA calculators or offset schemes, and must not be
   used for compliance reporting.
7. City reference points are single points per city; multi-airport metros (e.g. Delhi NCR) are
   approximated.
