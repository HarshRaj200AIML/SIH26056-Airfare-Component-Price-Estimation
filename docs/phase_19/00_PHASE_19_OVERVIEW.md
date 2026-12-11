# Phase 19 — Grounded Prediction Explanations

**Status:** complete, with documented pre-existing limitations (see [12_LIMITATIONS.md](12_LIMITATIONS.md)).
**Date:** 2026-11-28
**Model:** unchanged Phase 3 RandomForestRegressor, `phase3-v1.0.0`
**Model SHA-256:** `da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4`

## Objective

Turn the existing SHAP endpoint into a complete, auditable explanation product:

1. one reconciled explanation contract built from the real trained model and the real preprocessing;
2. deterministic, human-readable prose generated from those values;
3. a local, deterministic question-answering layer grounded in the same computed explanation;
4. a frontend `/explain` experience that shows the estimate, interval, baseline, contributions,
   additivity check, prose, assistant and the required disclaimer;
5. bounded batch explanation and on-request explanations for Phase 18 rows;
6. verification, regression, security and performance evidence.

## What was built

| Area | Result |
|---|---|
| Explanation service | `PredictionExplanationService` wraps the existing `ExplanationService` (TreeExplainer) and `ModelService` prediction |
| Reconciliation | `baseline + sum(contributions) + other_contributions_inr` checked at 0.05 INR tolerance |
| Human text | `HumanExplanation` from deterministic templates; no language model |
| Assistant | rule-based intents over a server-recomputed explanation; unsupported questions are refused |
| API | `/api/v1/explanations/predict`, `/batch`, `/ask`, `/features`, `/health` |
| Phase 18 integration | `POST /api/v1/batch-predictions/{job_id}/explanations` on request only |
| Frontend | rewritten `/explain` page plus `ExplanationAssistant` component |
| Tests | 35 backend Phase 19 tests, 72 frontend tests, 18 Playwright journeys, 68 live acceptance checks |

## Canonical benchmark (unchanged)

| Quantity | Value |
|---|---|
| Itinerary | IndiGo, Delhi → Mumbai, 2.17 h, non-stop, 15 days left, Economy |
| Point estimate | ₹3,390.58 |
| Empirical 80% interval | ₹1,519.43 – ₹5,261.73 |
| Baseline | ₹21,047.50 |
| Net feature effect | −₹17,656.92 |
| Positive total | ₹944.20 |
| Negative total | −₹18,601.12 |
| Reconciliation (top_k = 20) | ₹21,047.50 + (−₹17,656.92) + ₹0.00 = ₹3,390.58, difference ₹0.00 |

The served model, feature pipeline, interval calibration and model version are untouched.

## Required disclaimer

The frontend and every Phase 19 response carry this exact sentence:

> These explanations describe how the trained model produced its estimate. They do not establish causal airline pricing decisions and do not represent live ticket prices.

## Explicit non-goals

- No retraining, model replacement, feature-pipeline change or interval recalibration.
- No causal inference, counterfactual pricing advice, weekday/month/season/holiday effect or live fare.
- No external AI/LLM service; the assistant never sends data off the machine.
- No Phase 20 work, presentation, Git command, deployment, cloud resource or paid service.
- No deletion of existing functionality or weakening of existing tests.

## Outcome

Every Phase 19 acceptance check that can run on this computer passed. The single full-backend
failure is the pre-existing `test_model_info_has_no_paths_or_secrets` artifact check, and
`pip-audit` reports upstream advisories that are not on a Phase 19 code path. Both are recorded
with evidence rather than hidden. See [17_EVIDENCE_INDEX.md](17_EVIDENCE_INDEX.md) and
[18_HANDOVER.md](18_HANDOVER.md).
