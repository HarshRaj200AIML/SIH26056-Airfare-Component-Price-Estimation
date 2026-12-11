# Phase 22 — 05 Phase 13–16 Verification

## Phase 13 — Fare anomaly detection

Live check: `POST /api/v1/anomalies/detect` with an observed ₹12,000 on the canonical itinerary
returned a classification, score, method, expected fare and a plain-language reason. The reason text
does not use fraud language.

- Interpretation preserved: an anomaly is a statistical deviation from a context-matched reference
  group, **not fraud** and **not a probability**.
- With no reference dataset configured (`reference_dataset_path=None`) the service answers
  `insufficient_evidence` rather than inventing a baseline; the live response reported its data
  source explicitly.
- Phase 13 suite: **14 passed**, exit 0.

## Phase 14 — Smart price alerts

Live check: created a `predicted_fare_below` alert for Delhi→Mumbai at ₹5,000, listed it, evaluated it
and deleted it (HTTP 200/204).

| Requirement | Result |
|---|---|
| Alert creation | 200, owner-scoped (`owner_key_for`) |
| Threshold validation | enforced by schema (`threshold_fare` required for threshold types) |
| Ownership | list filtered by owner key; delete scoped to owner |
| Alert evaluation | manual `POST /alerts/{id}/evaluate` works |
| Duplicate/repeated observation handling | cooldown + event de-duplication logic present; `observed_fare_*` types stay inactive without a verified observation provider |
| Real-time monitoring claim | **not made** — no external fare feed; model-estimate alerts only |

- Phase 14 suite: **16 passed**, exit 0.
- The alert types are exactly `predicted_fare_below`, `predicted_fare_above`, `estimate_change`,
  `observed_fare_below` (validated from OpenAPI).

## Phase 15 — Eco-friendly intelligence

Live check: `POST /api/v1/eco/estimate` (Delhi→Mumbai, Economy, 2 passengers) returned CO₂/CO₂e
values with units and an assumptions list; `POST /api/v1/eco/compare` compared two routes.

- Emissions are **estimates** from documented short-haul factors, labelled as such in payload and UI.
- Units and rounding are explicit (`kg`, per-passenger and total).
- Phase 15 suite: **14 passed**, exit 0.

## Phase 16 — Integrated modules

Phase 16 integration suite: **8 passed**, exit 0, covering the intelligence modules together with the
prediction core.

Additional Phase 22 integration evidence: the live Journey D run exercised advice, calendar,
optimizer, anomaly, alerts and eco back-to-back against one server process with the same model
instance (`artifacts/phase_22/evidence/journeys.json`, 69/69 assertions including Journey D).

No module duplicated another, and no cross-module contract mismatch was found.
