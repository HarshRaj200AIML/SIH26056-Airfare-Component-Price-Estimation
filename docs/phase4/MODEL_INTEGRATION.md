# Phase 4 — Model Integration

**Served model:** Random Forest, `phase3-v1.0.0` (the Phase 3 validation-MAE winner — *not* replaced by
LightGBM, which is better on test but worse on validation; see §8).

---

## 1. Artefacts consumed

| File | Used for |
|---|---|
| `models/phase3/best_model.joblib` (8.3 MB) | the fitted `Pipeline` (preprocessing + forest) |
| `models/phase3/model_metadata.json` | display name, family, version, metrics, limitations, params |
| `models/phase3/feature_schema.json` | categories, numeric support ranges, defaults, feature lists |
| `models/phase3/conformal.json` | Mondrian per-cabin interval widths and measured coverage |
| `reports/phase3/{bias_by_cabin,error_by_route}.csv` | `known_weaknesses` in `/model-info` (optional) |

Nothing is retrained, refitted or recomputed at runtime. The API is a **consumer** of Phase 3.

## 2. Load sequence (once, in the lifespan)

```
ModelService.load()
  ├─ FarePredictor(model_dir)                 # Phase 3 loader: joblib + 3 JSON files
  ├─ _validate_compatibility(predictor)       # structural checks (below)
  ├─ _optimise_for_serving(predictor)         # n_jobs 2 → 1, measured (§6)
  └─ status = "ready", load_seconds = ~1.13 s
```

Measured startup: **1.13 s** to load the 8.3 MB pipeline plus schema (reported by `/health`
as `model.load_seconds`, and reproducible on every start).

The predictor is stored on `app.state` and reused for the process lifetime; a test
(`test_model_is_loaded_once_and_reused`) asserts the object identity is unchanged after serving requests.

### Compatibility validation

Fatal (model marked unavailable, `/ready` 503):

1. artefacts exist and load (any exception → `status="failed"`, `error="Type: message"`);
2. the artefact is a scikit-learn `Pipeline` with steps `prep` and `model`;
3. `feature_schema.json`'s numeric + categorical features equal `MODEL_FEATURES` from
   `src/models/feature_spec.py` (guards against serving a model with a stale schema);
4. the schema declares categories for `airline`, `source_city`, `destination_city`, `class`.

Non-fatal (recorded, surfaced in `/health` and `/model-info.warnings`):

* `model_version` ≠ `EXPECTED_MODEL_VERSION` → `version_match: false` and a warning;
* conformal artefact missing per-cabin widths → a global width is used and noted.

## 3. Inference path — no duplicated transformation

```
POST /api/v1/predict
  → PredictionService.estimate
    → ModelService.predict(dict)                       # passes the validated payload through
      → FarePredictor.predict(payload)                 # Phase 3, unchanged
          ├─ _validate            → normalises cabin/stops, rejects unknown categories
          ├─ build_features       → route_features + flight_features + booking_window_features
          ├─ pipeline.predict     → ColumnTransformer (fit at training time) + forest
          └─ conformal interval   → per-cabin half-width
```

The API **never** constructs features, never fits a transformer and never touches the preprocessor. The
aligned-by-construction guarantee is enforced by
`test_model_reproducibility_matches_phase3_predictor`, which compares the served fare with a direct
`FarePredictor().predict(...)` call and requires equality.

For explanation, `FarePredictor.validate_payload()` (added in Phase 4 as a public wrapper) returns the
normalised inputs so the explanation service can reuse `build_features` instead of re-implementing it.

## 4. Interval logic

* Source: `conformal.json`, split-conformal on |residual| calibrated on the Phase 3 validation split.
* **Mondrian by cabin**: `Economy ±1,871.15`, `Business ±9,971.65` at nominal 80%.
* Why per-cabin: with one global width (±3,644.04) the measured test coverage was **43.92% for Business
  and 94.40% for Economy** — badly miscalibrated. Per-cabin calibration gives **78.39% / 83.42%**
  (overall 81.92%).
* The API returns `interval_method`, `interval_nominal_coverage`,
  `interval_empirical_coverage_pct` and an `interval_note` that says the bounds describe model error, not
  a guaranteed fare range. `/api/v1/cabins` exposes the same widths to the frontend.

## 5. Explanation service

* `shap.TreeExplainer` on the served forest; built lazily on the first `/explain` call and reused.
* One encoded row is explained; the 75 encoded columns are **aggregated back to the 20 source inputs**
  so the frontend can render meaningful labels.
* Contributions are additive in rupees: measured example `21,047.50 + 944.20 − 18,601.12 = 3,390.58`.
  A test asserts this reconstruction within ₹1.
* Results are cached per `(inputs, top_k)` in a bounded LRU (`EXPLANATION_CACHE_SIZE`, default 256).
  Measured: **275 ms cold → 34 ms cached**.
* The response always carries the caveat that attributions are not causal effects.

## 6. Serving optimisation (measured, not assumed)

The Phase 3 forest was trained with `n_jobs=2`. For a **single-row** request, joblib's thread batching
costs more than it saves:

| Configuration | `FarePredictor.predict` (1 row) | Prediction value |
|---|---:|---|
| `n_jobs=2` (training setting) | 48.75 ms | ₹3,390.58 |
| `n_jobs=1` (set at load) | **32.16 ms** | ₹3,390.58 |

`n_jobs` affects threading only and cannot change a fitted forest's output — confirmed by identical
predictions and by the Phase 3 parity test. `ModelService._optimise_for_serving` applies it in memory;
the artefact on disk is untouched.

Remaining per-request cost is dominated by single-row pandas work, not the model:

| Stage | Mean |
|---|---:|
| `build_features` (route/flight/window builders) | 15.07 ms |
| pipeline `prep.transform` + forest predict (n_jobs=1) | ≈17 ms |
| SQLite insert + commit | 2.64 ms |

## 7. Failure handling

| Situation | Behaviour |
|---|---|
| Model file missing/corrupt | process starts; `status="failed"`; `/health` degraded with the real reason; `/ready` 503; `/predict`, `/explain`, catalog, `/model-info` → 503 `MODEL_UNAVAILABLE` |
| Schema/model mismatch | same: refuses to serve rather than serving wrong features |
| SHAP failure | `/explain` → 503 `EXPLANATION_UNAVAILABLE`; `/predict` unaffected |
| Conformal file absent | prediction still served, interval omitted, note explains why |
| Version mismatch | served with `version_match:false` warning in `/health` and `/model-info` |

## 8. Why Random Forest, not LightGBM

Phase 3 measured LightGBM at test MAE ₹2,596.22 vs Random Forest ₹2,613.28 — but on the **validation**
split (the selection criterion) Random Forest wins: ₹2,773.20 vs ₹2,774.50. Selection was not revisited
using test numbers, per the Phase 3 protocol.

LightGBM remains an attractive deployment artefact (583 KB, 3.2 s to train, 3.2 ms/1k rows). Switching
is a one-line change of `best_model.joblib` plus a re-run of `src.models.select`, and it must be
accompanied by a re-calibration of the conformal widths. That decision is left to Phase 5, with the
measurements in hand rather than assumed.

## 9. Reproducing the integration locally

```bash
# model parity with Phase 3
./.venv/bin/python -m pytest backend/tests/test_model_loading.py -q

# live check
./.venv/bin/python -m uvicorn backend.app.main:app --port 8000
curl -s localhost:8000/api/v1/model-info | python3 -m json.tool | head -30
```
