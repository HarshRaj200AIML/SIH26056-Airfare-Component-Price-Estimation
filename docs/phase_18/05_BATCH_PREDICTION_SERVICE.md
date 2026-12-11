# Batch prediction

## Flow
`POST /{job_id}/predict` (synchronous):

1. If a mapping override was sent, revalidate first.
2. If the job already has results, return them with `already_processed: true` (no double work).
3. Iterate rows **in file order**:
   * `invalid` → skipped, reasons unchanged;
   * otherwise call `FarePredictor.predict(payload)` — the same predictor behind `/predict`;
   * on error → `prediction_failed` with the predictor's code and message;
   * when the wall-clock deadline passes → remaining rows become `prediction_failed` with
     `PROCESSING_TIME_LIMIT`, and `stopped_at_time_limit` is `true`.
4. Optional evaluation: if `include_actual_fare_evaluation` is true and an observed fare column
   exists, fill `actual_fare` and `error_pct = (predicted - actual) / actual * 100`. This is a
   post-hoc comparison, never a feature.
5. Store the result set and summary on the job.

## What each result row contains
`predicted_fare`, `interval_lower`, `interval_upper`, `model_version`, status, issues, warnings and
the inputs used. The interval is the model's empirical split-conformal band for the cabin; it is
never described as a guaranteed range.

## Statistics
Only rows with a real prediction contribute: mean, min, max, mean interval width and an 8-bucket
histogram across the observed range. With zero predictions the histogram is empty — the chart is not
fabricated.

## Ordering and determinism
Feature construction is the predictor's `build_features` (`MODEL_FEATURES` order), so batch and
single prediction produce identical values. The canonical row (IndiGo, Delhi→Mumbai, 2.17 h, zero
stops, 15 days, Economy) returns **₹3,390.58** with **₹1,519.43–₹5,261.73**, exactly as `/predict`.
