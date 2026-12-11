# Phase 22 — 08 Phase 19 Verification (AI Prediction Explanation)

## Automated evidence

`backend/tests/test_phase19_explanations.py`: **35 passed**, exit 0.
Frontend explanation page tests are inside the 82 passing Vitest tests; E2E covers Explainable AI.

## Live verification (Journey B, real API)

| Check | Result |
|---|---|
| `POST /explanations/predict` | 200; prediction, baseline fare, ranked rupee contributions |
| Baseline present | numeric `baseline_fare` returned |
| Contributions | non-empty, ranked, aggregated back to source inputs |
| Additivity reconciliation | `within_tolerance: true`, status `reconciled`/`rounding_difference` |
| Prose | `human.generated_by == "deterministic_template"` (not a language model) |
| Causal disclaimer | caveat/disclaimer state the effects are not causal |
| `POST /explanations/ask` | 200, `grounded: true`, answer cites computed facts |
| `GET /explanations/features` | feature catalog with derived/input labels, ≥20 features |
| `GET /explanations/health` | `explainer_ready: true`, SHAP available |

## Boundaries confirmed

- The question endpoint **recomputes** the explanation server-side; a client cannot inject
  contributions, a baseline or a conclusion.
- Batch explanation is bounded by configuration (`explanation_max_batch_rows=10`,
  `explanation_max_batch_seconds=30`) and reports limits via `/explanations/health`.
- Batch-row explanation attaches to an existing Phase 18 job and is row-bounded.
- Attribution is presented as **model behaviour**, never as a causal airline-pricing effect. The
  report wording and the UI carry this caveat.
- No external AI service is called; the assistant is a deterministic grounded rule set.

SHAP compatibility with the served Random Forest was already proven in Phase 20
(`05_shap_compatibility.py`); the live explanation succeeded on the same artifact whose SHA-256 is
unchanged.
