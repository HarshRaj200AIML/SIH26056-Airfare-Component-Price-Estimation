# Phase 19 — API Reference

All paths are under `/api/v1`. Request bodies are validated with `extra="forbid"`; unknown fields are
rejected. The exact disclaimer is present in every Phase 19 response.

## POST `/explanations/predict`

Explain one itinerary.

Request (prediction request + `top_k`):

```json
{
  "airline": "IndiGo",
  "source_city": "Delhi",
  "destination_city": "Mumbai",
  "duration": 2.17,
  "stops": "zero",
  "days_left": 15,
  "cabin": "Economy",
  "top_k": 12
}
```

`top_k` is 1–20, default 8. `departure_slot` and `arrival_slot` are optional and default to Morning
and Afternoon with warnings.

Response highlights:

| Field | Meaning |
|---|---|
| `prediction` | point estimate, empirical bounds, coverage and interval note |
| `model` | name, version, family, algorithm |
| `baseline_fare` | model output before this row's attributions |
| `contributions[]` | `feature`, `label`, `contribution_inr`, `direction`, `impact_share_pct`, `input_value` |
| `other_contributions_inr` | signed sum outside the displayed top list |
| `contributions_omitted` | number of source features outside the displayed list |
| `positive_total_inr` / `negative_total_inr` | totals across all 20 features |
| `net_feature_effect_inr` | estimate − baseline |
| `feature_count_evaluated` | 20 |
| `transformed_feature_count` | 75 |
| `method` / `method_detail` | TreeExplainer and aggregation description |
| `shap_version` | observed SHAP version |
| `reconciliation` | method, reconstructed/final, difference, tolerance, status, within_tolerance, detail |
| `human` | deterministic prose object |
| `methodology`, `caveat`, `warnings`, `disclaimer`, `created_at` | context and disclosure |
| `explanation_cached` | true when the existing explanation cache served the row |

Errors: 422 invalid input/unsupported category, 429 rate limit, 503 model or explainer unavailable.
The 503 body exposes an error code and a sanitized message (exception type only); full detail stays in
server logs.

## POST `/explanations/ask`

Request: prediction request + `question` (2–400 characters) + `top_k` (1–20, default 8).

Response: `intent`, `grounded`, `answer`, `facts_used`, `limitations`, `method`, `assistant`,
`disclaimer`, `created_at`. The explanation is recomputed server-side; no facts are accepted from
the client.

## POST `/explanations/batch`

Request: `items` (prediction requests) + `top_k` (1–20, default 6). Bounded by
`EXPLANATION_MAX_BATCH_ROWS=10` and `EXPLANATION_MAX_BATCH_SECONDS=30`.

Response: `count`, `limit`, `items[]` (`index`, `success`, `explanation` or `error`), `duration_ms`,
`disclaimer`. Order is preserved; a bad row produces an item-level error instead of discarding good
rows. This route also accepts the optional API key dependency.

## GET `/explanations/features`

Returns all 20 source features with labels, kind (`input`/`derived`), dtype, input field, supported
values where applicable, descriptions, the 75 transformed count, methods and limitations.

## GET `/explanations/health`

Returns availability flags, method, SHAP version, cache size, batch limits and tolerance. It never
returns a model path, environment value or infrastructure detail.

## POST `/batch-predictions/{job_id}/explanations`

Phase 18 integration. Request: `row_numbers[]` + `top_k` (default 6). Explains selected stored rows
of an existing batch job, in the requested order. A missing or unpredicted row returns an item-level
error. The same row limit applies. Normal batch prediction does **not** compute SHAP.

## Compatibility

`POST /predict/explain` remains available and unchanged for existing clients and tests. The Phase 19
page uses `/explanations/predict`.
