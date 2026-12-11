# Phase 25.1 — Model Integrity

Evidence: `artifacts/phase_25_1/model_integrity.json`.

## Verification

| Check | Expected | Measured | Result |
| --- | --- | --- | --- |
| Path | `models/phase3/best_model.joblib` | same | ✅ |
| SHA-256 | `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4` | identical | ✅ |
| Size | 8,153,468 bytes | 8,153,468 | ✅ |
| Loads through `FarePredictor` | yes | predicts | ✅ |
| Canonical fare (IndiGo, Delhi→Mumbai, 2.17 h, non-stop, 15 days, Economy) | ₹3,390.58 | ₹3,390.58 | ✅ |
| Served interval for that itinerary | ₹1,519.43 – ₹5,261.73 | identical | ✅ |
| Served half-width | ₹1,871.15 | ₹1,871.15 | ✅ |

The served half-width (₹1,871.15) is the Phase 3 artifact value
`models/phase3/conformal.json → half_width_by_cabin.Economy`. The Phase 25 study value is
₹1,871.09; the two are compared in
[03_CONFORMAL_CALIBRATION_RECONCILIATION.md](03_CONFORMAL_CALIBRATION_RECONCILIATION.md).

## Active model inventory

| Model | Location | Loaded by serving? |
| --- | --- | --- |
| Random Forest `phase3-v1.0.0` | `models/phase3/best_model.joblib` | **yes — the only active model** |
| `p25_cabin_business` specialist | `models/phase25/experiments/p25_cabin_business/model.joblib` | no (`activated: false`, `status_active_model: experimental_not_active`) |
| Phase 24 candidates | `artifacts/phase_20/...`, Phase 24 experiment dirs | no |

`grep` over the serving path (`backend/app/services`, `backend/app/api`) finds no reference to
`models/phase25` or to any Phase 24 experiment artifact; the Phase 25 service loads only JSON
evidence. The prediction endpoint is unchanged apart from the additive `reliability` field.

## Regression guard

`backend/tests/test_phase25_reliability.py::test_active_model_hash_is_unchanged` recomputes the
SHA-256 and compares it with the approved constant. It passes in this audit run (526-test suite).

## Conclusion

Phase 3 remains the only active prediction model. Nothing in Phase 25 or 25.1 rewrote, retrained or
promoted a model.
