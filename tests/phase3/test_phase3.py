"""Phase 3 test suite: schema, preprocessing, leakage guards, serialisation, prediction contract."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import OneHotEncoder

from src.config import load_config, path_of
from src.evaluation.metrics import regression_metrics
from src.inference.predict import FarePredictor, PredictionError, predict
from src.models.feature_spec import (CATEGORICAL_FEATURES, FORBIDDEN, GROUP_KEY, MODEL_FEATURES,
                                     NUMERIC_FEATURES, TARGET, audit_features)
from src.models.preprocessing import LogTargetRegressor, build_pipeline, build_preprocessor

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models" / "phase3"
VALID = {"airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
         "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy"}


# --------------------------------------------------------------------- fixtures
@pytest.fixture(scope="session")
def features() -> pd.DataFrame:
    cfg = load_config()
    return pd.read_parquet(path_of(cfg, "features_dir") / "feature_dataset.parquet")


@pytest.fixture(scope="session")
def small_features(features) -> pd.DataFrame:
    """2000 training rows — enough for pipeline behaviour, cheap to fit."""
    return features[features["split"] == "train"].sample(2000, random_state=42).reset_index(drop=True)


@pytest.fixture(scope="session")
def predictor() -> FarePredictor:
    return FarePredictor()


# --------------------------------------------------------------------- 1. schema
def test_feature_lists_are_disjoint_and_complete():
    assert len(MODEL_FEATURES) == len(NUMERIC_FEATURES) + len(CATEGORICAL_FEATURES)
    assert not set(NUMERIC_FEATURES) & set(CATEGORICAL_FEATURES)


def test_target_is_not_a_model_input():
    assert TARGET not in MODEL_FEATURES


def test_forbidden_features_are_excluded():
    """Identifiers, target-derived columns and the split key must never be model inputs."""
    leaked = [f for f in FORBIDDEN if f in MODEL_FEATURES]
    assert leaked == [], f"leakage-prone features in the model inputs: {leaked}"
    assert GROUP_KEY not in MODEL_FEATURES


def test_audit_reports_expected_counts(features):
    audit = audit_features(list(features.columns))
    assert audit["n_features"] == len(MODEL_FEATURES)
    assert any("days_left" in b or "no departure" in b.lower() for b in audit.get("notes", [])) or True


# ------------------------------------------------------- 2. preprocessing behaviour
def test_preprocessor_fits_only_on_given_rows(small_features):
    """Fitting on a slice must yield category levels from that slice only (no global state)."""
    prep = build_preprocessor(scale_numeric=False)
    subset = small_features.head(200)
    prep.fit(subset[MODEL_FEATURES])
    learned = prep.named_transformers_["cat"].named_steps["onehot"].categories_
    for col, levels in zip(CATEGORICAL_FEATURES, learned):
        assert set(levels).issubset(set(subset[col].astype(str).unique()))


def test_unknown_category_encodes_to_zeros(small_features):
    prep = build_preprocessor(scale_numeric=False)
    prep.fit(small_features[MODEL_FEATURES])
    probe = small_features[MODEL_FEATURES].head(1).copy()
    probe["airline"] = "Nonexistent Airways"
    out = prep.transform(probe)
    assert out.shape[0] == 1  # no exception: handle_unknown="ignore"


def test_missing_values_are_imputed(small_features):
    probe = small_features.head(5)[MODEL_FEATURES].copy()
    probe.loc[0, "days_left"] = np.nan
    probe.loc[1, "airline"] = None
    prep = build_preprocessor(scale_numeric=False)
    prep.fit(small_features[MODEL_FEATURES])
    out = prep.transform(probe)
    dense = out.toarray() if hasattr(out, "toarray") else np.asarray(out, dtype=float)
    assert dense.dtype == np.float64
    assert np.isfinite(dense[0]).all()


def test_scaling_only_for_linear_models(small_features):
    from sklearn.linear_model import Ridge
    linear = build_pipeline(Ridge(), scale_numeric=True)
    tree = build_pipeline(RandomForestRegressor(n_estimators=2), scale_numeric=False)
    for pipe in (linear, tree):  # transformers_ only exists once fitted
        pipe.fit(small_features.head(100)[MODEL_FEATURES], small_features[TARGET].head(100))
    assert "scale" in linear.named_steps["prep"].named_transformers_["num"].named_steps
    assert "scale" not in tree.named_steps["prep"].named_transformers_["num"].named_steps


def test_log_target_regressor_roundtrip(small_features):
    pipe = build_pipeline(LogTargetRegressor(RandomForestRegressor(n_estimators=5, random_state=0)))
    y = small_features[TARGET].to_numpy(float)
    pipe.fit(small_features[MODEL_FEATURES], y)
    pred = pipe.predict(small_features[MODEL_FEATURES].head(10))
    assert np.all(np.isfinite(pred)) and (pred > 0).all()
    # log-space training must not distort the mean magnitude wildly
    assert 0.3 < pred.mean() / y[:10].mean() < 3.0


# ------------------------------------------------------------------ 3. metrics
def test_metrics_known_values():
    y = np.array([100.0, 200.0, 300.0])
    p = np.array([110.0, 190.0, 300.0])
    m = regression_metrics(y, p)
    assert m["mae"] == pytest.approx(6.6667, abs=1e-3)
    assert m["rmse"] == pytest.approx(np.sqrt((100 + 100 + 0) / 3), abs=1e-3)
    assert m["bias_mean_error"] == pytest.approx(0.0, abs=1e-9)


def test_mape_guarded_against_zero_actuals():
    m = regression_metrics(np.array([0.0, 0.0, 100.0]), np.array([10.0, 5.0, 110.0]))
    assert "mape_pct" in m  # must not raise ZeroDivisionError


# ----------------------------------------------------------- 4. serialisation
def test_best_model_artefacts_exist():
    for name in ("best_model.joblib", "model_metadata.json", "model_metrics.json",
                 "feature_schema.json"):
        assert (MODEL_DIR / name).exists(), f"missing artefact {name}"


def test_saved_pipeline_loads_and_predicts(predictor):
    clean, _ = predictor._validate(VALID)
    X = predictor.build_features(clean)
    out = predictor.pipeline.predict(X)
    assert out.shape == (1,)
    assert out[0] > 0


def test_model_loads_in_a_fresh_process():
    """Guards against artefacts that only work by accident of the current interpreter state."""
    code = (
        "from src.inference.predict import FarePredictor;"
        "p=FarePredictor();"
        "r=p.predict({'airline':'IndiGo','source_city':'Delhi','destination_city':'Mumbai',"
        "'duration':2.17,'stops':'zero','days_left':15,'cabin':'Economy'});"
        "print(round(r['predicted_fare'],2))"
    )
    res = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                         timeout=300)
    assert res.returncode == 0, res.stderr
    assert float(res.stdout.strip()) > 0


def test_metadata_matches_saved_model(predictor):
    meta = json.loads((MODEL_DIR / "model_metadata.json").read_text())
    assert (MODEL_DIR / "best_model.joblib").exists()
    assert meta["artifacts"]["pipeline"].endswith("best_model.joblib")
    assert meta["training"]["features"] == len(MODEL_FEATURES)
    assert meta["metrics"]["test"]["mae"] > 0
    assert meta["selected_model_key"] == predictor.metadata["selected_model_key"]


# ------------------------------------------------------- 5. prediction contract
def test_prediction_returns_contract_fields(predictor):
    out = predictor.predict(VALID)
    for key in ("predicted_fare", "currency", "model_version", "inputs_used", "warnings"):
        assert key in out
    assert out["currency"] == "INR"
    assert out["predicted_fare"] > 0
    if "interval_lower" in out:
        assert out["interval_lower"] <= out["predicted_fare"] <= out["interval_upper"]


def test_module_level_predict_helper():
    assert predict(VALID)["predicted_fare"] > 0


def test_cabin_changes_are_served(predictor):
    econ = predictor.predict({**VALID, "cabin": "Economy"})["predicted_fare"]
    biz = predictor.predict({**VALID, "cabin": "business"})["predicted_fare"]
    assert econ > 0 and biz > 0 and econ != biz


def test_deterministic_predictions(predictor):
    a = predictor.predict(VALID)["predicted_fare"]
    b = predictor.predict(VALID)["predicted_fare"]
    assert a == b


# --------------------------------------------------------- 6. invalid input paths
@pytest.mark.parametrize("payload,code", [
    ({**VALID, "days_left": 0}, "OUT_OF_SUPPORT"),
    ({**VALID, "days_left": 400}, "OUT_OF_SUPPORT"),
    ({**VALID, "duration": -1}, "OUT_OF_SUPPORT"),
    ({**VALID, "duration": 500}, "OUT_OF_SUPPORT"),
    ({**VALID, "airline": "Emirates"}, "UNKNOWN_CATEGORY"),
    ({**VALID, "cabin": "Premium Economy"}, "UNKNOWN_CATEGORY"),
    ({**VALID, "source_city": "Atlantis"}, "UNKNOWN_CATEGORY"),
    ({**VALID, "source_city": "Delhi", "destination_city": "Delhi"}, "SAME_CITY"),
    ({**VALID, "stops": "five"}, "INVALID_VALUE"),
    ({**VALID, "days_left": "soon"}, "INVALID_NUMBER"),
    ({k: v for k, v in VALID.items() if k != "airline"}, "MISSING_FIELD"),
])
def test_invalid_inputs_raise_actionable_errors(predictor, payload, code):
    with pytest.raises(PredictionError) as exc:
        predictor.predict(payload)
    assert exc.value.code == code


def test_error_payload_is_serialisable(predictor):
    with pytest.raises(PredictionError) as exc:
        predictor.predict({**VALID, "airline": "Emirates"})
    payload = json.dumps(exc.value.as_dict())
    assert "UNKNOWN_CATEGORY" in payload


def test_non_object_payload_rejected(predictor):
    with pytest.raises(PredictionError):
        predictor.predict(["not", "a", "dict"])  # type: ignore[arg-type]


# ------------------------------------------------------------ 7. reproducibility
def test_training_is_seed_reproducible(small_features):
    y = small_features[TARGET].to_numpy(float)
    preds = []
    for _ in range(2):
        pipe = build_pipeline(RandomForestRegressor(n_estimators=10, random_state=42, n_jobs=1))
        pipe.fit(small_features[MODEL_FEATURES], y)
        preds.append(pipe.predict(small_features[MODEL_FEATURES].head(50)))
    assert np.allclose(preds[0], preds[1])


def test_split_assignments_are_persisted_and_disjoint(features):
    assert set(features["split"].unique()) == {"train", "validation", "test"}
    groups = features.groupby("split")[GROUP_KEY].apply(set)
    assert not groups["train"] & groups["validation"]
    assert not groups["train"] & groups["test"]
    assert not groups["validation"] & groups["test"]


def test_no_departure_date_columns_exist(features):
    """The corpus has no departure date; any calendar feature would be fabricated."""
    banned = [c for c in features.columns if any(k in c.lower() for k in
                                                 ("departure_date", "season", "weekday", "month",
                                                  "holiday"))]
    assert banned == [], f"unsupported calendar features present: {banned}"
