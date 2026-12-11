# Model integrity

## Hash
```
da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4  models/phase3/best_model.joblib
```
Checked before Phase 18 edits and again after all changes; identical. Raw output:
`artifacts/phase_18/evidence/model_hash.txt`.

## Canonical prediction (real, not fabricated)
Input: `IndiGo`, Delhi → Mumbai, 2.17 h, `zero` stops, 15 days left, `Economy`.

| Output | Value |
| --- | --- |
| `predicted_fare` | **₹3,390.58** |
| `interval_lower` | **₹1,519.43** |
| `interval_upper` | **₹5,261.73** |
| `model_version` | `phase3-v1.0.0` |

The batch smoke (`qa/phase18_smoke.py`) and backend parity test both assert this exact value, and the
E2E journey asserts it in the browser.

## What was not done
No retraining, no re-fitting, no feature changes, no model file rewrite, no artifact substitution. The
batch path calls `FarePredictor.predict` / `validate_payload`, i.e. the same code and feature order as
`POST /api/v1/predict`. New dependencies (openpyxl, python-multipart) are I/O utilities and do not
touch the ML stack.
