"""Phase 20 — dataset, candidate and regression integrity tests.

These tests read the isolated Phase 20 artifacts. They do not train, do not modify the active model
and do not change any Phase 18/19 behaviour.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from src.evaluation.metrics import regression_metrics
from src.models.feature_spec import FORBIDDEN, MODEL_FEATURES, TARGET

ROOT = Path(__file__).resolve().parents[2]
PHASE20 = ROOT / "artifacts" / "phase_20"
DATA = PHASE20 / "data" / "feature_dataset.pkl"
AUDIT = PHASE20 / "data" / "dataset_audit.json"
BASELINE = PHASE20 / "baseline" / "baseline.json"
META = PHASE20 / "metadata"
MODELS = PHASE20 / "models"
CANDIDATES = ["rf_tuned", "extra_trees", "gradient_boosting", "hist_gradient_boosting"]
ORIGINAL_HASH = "da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4"
DISCLAIMER = (
    "These explanations describe how the trained model produced its estimate. They do not establish "
    "causal airline pricing decisions and do not represent live ticket prices."
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(df: pd.DataFrame) -> str:
    columns = MODEL_FEATURES + [TARGET]
    hashed = pd.util.hash_pandas_object(df[columns], index=False).to_numpy(dtype=np.uint64)
    return hashlib.sha256("|".join(columns).encode() + hashed.tobytes()).hexdigest()


@pytest.fixture(scope="module")
def audit() -> dict:
    return json.loads(AUDIT.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dataset() -> pd.DataFrame:
    return pd.read_pickle(DATA)


@pytest.fixture(scope="module")
def baseline() -> dict:
    return json.loads(BASELINE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def candidate_meta() -> dict[str, dict]:
    return {
        name: json.loads((META / f"{name}.json").read_text(encoding="utf-8"))
        for name in CANDIDATES
    }


def test_dataset_integrity_and_fingerprint(audit, dataset):
    assert audit["source"]["raw_sha256"] == "c27377aa4451d4427794523f3292dd2c2dc312f29c6d880aef4df1dcf1aaf7a3"
    assert audit["source"]["raw_rows"] == 300153
    assert audit["cleaning"]["cleaned_rows"] == 300153
    assert audit["cleaning"]["missing_cells"] == 0
    assert audit["cleaning"]["removed_rows"] == 0
    assert len(dataset) == 300153
    assert audit["fingerprint"]["sha256"] == fingerprint(dataset)
    assert dataset["split"].value_counts().to_dict() == {
        "train": 210116,
        "validation": 45004,
        "test": 45033,
    }


def test_target_and_forbidden_features_are_absent(audit, dataset):
    assert TARGET not in MODEL_FEATURES
    assert not [column for column in MODEL_FEATURES if column in FORBIDDEN]
    assert audit["leakage"]["target_derived_features_present"] == []
    assert audit["leakage"]["failed"] == []
    assert audit["split"]["group_overlap"] == {
        "train_validation": 0,
        "train_test": 0,
        "validation_test": 0,
    }


def test_feature_schema_and_order_match_phase3(audit, baseline):
    schema = json.loads((ROOT / "models/phase3/feature_schema.json").read_text(encoding="utf-8"))
    assert schema["all_model_features"] == MODEL_FEATURES
    assert audit["features"]["feature_order"] == MODEL_FEATURES
    assert len(MODEL_FEATURES) == 20
    assert audit["features"]["transformed_feature_count"] == 75
    assert baseline["transformed_feature_count"] == 75


def test_preprocessing_is_identical_across_candidates(candidate_meta):
    original = joblib.load(ROOT / "models/phase3/best_model.joblib")
    original_names = list(original.named_steps["prep"].get_feature_names_out())
    for name in CANDIDATES:
        pipeline = joblib.load(MODELS / f"{name}.joblib")
        assert list(pipeline.named_steps) == ["prep", "model"]
        names = list(pipeline.named_steps["prep"].get_feature_names_out())
        assert names == original_names
        assert len(names) == 75


def test_training_configuration_is_recorded(candidate_meta):
    for name, meta in candidate_meta.items():
        assert meta["model_key"] == name
        assert meta["target_transform"] == "identity"
        assert meta["training"]["train_rows"] == 210116
        assert meta["training"]["validation_rows"] == 45004
        assert meta["training"]["features"] == 20
        assert meta["params"]
        assert meta["dataset_fingerprint"]


def test_cross_validation_is_reproducible_and_bounded(candidate_meta):
    baseline_cv = json.loads((META / "cv_baseline.json").read_text(encoding="utf-8"))
    assert baseline_cv["folds"] == 3
    assert baseline_cv["sample_seed"] == 42
    assert baseline_cv["sample_rows"] == 45000
    for meta in candidate_meta.values():
        assert meta["cv"]["folds"] == 3
        assert meta["cv"]["cv_mae_std"] >= 0
        assert meta["search"]["seed"] == 42
        assert meta["search"]["n_iter"] >= 3


def test_test_set_was_not_used_for_training_or_selection(candidate_meta):
    selection = json.loads((META / "selection.json").read_text(encoding="utf-8"))
    assert selection["test_split_used"] is False
    for meta in candidate_meta.values():
        assert meta["training"]["test_rows_used"] == 0


def test_candidate_artifacts_are_isolated_and_hashed(candidate_meta):
    for name, meta in candidate_meta.items():
        path = MODELS / f"{name}.joblib"
        assert path.exists()
        assert meta["artifact"]["path"] == f"artifacts/phase_20/models/{name}.joblib"
        assert meta["artifact"]["bytes"] == path.stat().st_size
        assert meta["artifact"]["sha256"] == sha256(path)
    assert not (ROOT / "models/phase3" / "candidates" / "rf_tuned.joblib").exists()


def test_candidate_models_load_and_predict(candidate_meta):
    from src.inference.predict import FarePredictor

    predictor = FarePredictor()
    payload = {
        "airline": "IndiGo",
        "source_city": "Delhi",
        "destination_city": "Mumbai",
        "duration": 2.17,
        "stops": "zero",
        "days_left": 15,
        "cabin": "Economy",
    }
    clean, _ = predictor.validate_payload(payload)
    X = predictor.build_features(clean)
    for name in CANDIDATES:
        pipeline = joblib.load(MODELS / f"{name}.joblib")
        prediction = float(np.ravel(pipeline.predict(X))[0])
        assert np.isfinite(prediction)
        assert 500 <= prediction <= 200000


def test_metric_calculation_matches_hand_computation():
    actual = np.array([100.0, 200.0, 300.0])
    predicted = np.array([110.0, 180.0, 330.0])
    metrics = regression_metrics(actual, predicted)
    assert metrics["mae"] == pytest.approx(20.0)
    assert metrics["rmse"] == pytest.approx(np.sqrt((100 + 400 + 900) / 3), abs=1e-4)
    assert metrics["bias_mean_error"] == pytest.approx(20 / 3, abs=1e-4)


def test_original_model_integrity_and_canonical_prediction(baseline):
    model = ROOT / "models/phase3/best_model.joblib"
    assert sha256(model) == ORIGINAL_HASH
    assert baseline["model_sha256"] == ORIGINAL_HASH
    assert model.stat().st_size == 8_153_468
    assert baseline["canonical_prediction"]["predicted_fare"] == 3390.58
    assert baseline["canonical_prediction"]["interval_lower"] == 1519.43
    assert baseline["canonical_prediction"]["interval_upper"] == 5261.73


def test_selection_is_validation_only_and_results_exist():
    selection = json.loads((META / "selection.json").read_text(encoding="utf-8"))
    test_results = json.loads((META / "test_results.json").read_text(encoding="utf-8"))
    assert selection["selected"] in ["original_random_forest", *CANDIDATES]
    assert selection["rule"]["primary"] == "lowest validation MAE"
    assert selection["rule"]["minimum_validation_improvement_pct"] == 0.25
    assert len(selection["candidates"]) == len(CANDIDATES)
    assert set(test_results["models"]) == {"original_random_forest", *CANDIDATES}
    assert test_results["test_rows"] == 45033


def test_phase18_batch_regression(client):
    header = "airline,source_city,destination_city,duration,stops,days_left,cabin\n"
    row = "IndiGo,Delhi,Mumbai,2.17,zero,15,Economy\n"
    upload = client.post(
        "/api/v1/batch-predictions/upload",
        files={"file": ("phase20.csv", (header + row).encode(), "text/csv")},
    )
    assert upload.status_code == 201, upload.text
    job_id = upload.json()["job_id"]
    predict = client.post(f"/api/v1/batch-predictions/{job_id}/predict")
    assert predict.status_code == 200, predict.text
    results = client.get(f"/api/v1/batch-predictions/{job_id}/results")
    assert results.status_code == 200
    assert len(results.json()["items"]) == 1


def test_phase19_explanation_regression(client):
    payload = {
        "airline": "IndiGo",
        "source_city": "Delhi",
        "destination_city": "Mumbai",
        "duration": 2.17,
        "stops": "zero",
        "days_left": 15,
        "cabin": "Economy",
        "top_k": 12,
    }
    response = client.post("/api/v1/explanations/predict", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["prediction"]["estimated_fare"] == 3390.58
    assert body["reconciliation"]["within_tolerance"] is True
    assert body["disclaimer"] == DISCLAIMER
    assert body["feature_count_evaluated"] == 20


def test_api_prediction_compatibility(client):
    payload = {
        "airline": "IndiGo",
        "source_city": "Delhi",
        "destination_city": "Mumbai",
        "duration": 2.17,
        "stops": "zero",
        "days_left": 15,
        "cabin": "Economy",
    }
    prediction = client.post("/api/v1/predict", json=payload)
    assert prediction.status_code == 200
    assert prediction.json()["prediction"]["estimated_fare"] == 3390.58
    info = client.get("/api/v1/model-info")
    assert info.status_code == 200
    assert info.json()["version"] == "phase3-v1.0.0"


def test_error_handling_remains_intact(client):
    bad = {
        "airline": "Emirates",
        "source_city": "Delhi",
        "destination_city": "Mumbai",
        "duration": 2.17,
        "stops": "zero",
        "days_left": 15,
        "cabin": "Economy",
    }
    response = client.post("/api/v1/predict", json=bad)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNKNOWN_CATEGORY"
    missing = client.post("/api/v1/predict", json={"airline": "IndiGo"})
    assert missing.status_code == 422


def test_no_path_or_secret_leakage(candidate_meta, client):
    for meta in candidate_meta.values():
        raw = json.dumps(meta).lower()
        for forbidden in ("c:\\\\", "postgresql://", "password", "secret", "api_key"):
            assert forbidden not in raw
    body = client.get("/api/v1/model-info").text.lower()
    for forbidden in ("c:\\\\", "models/phase3", "postgresql://", "password", "secret"):
        assert forbidden not in body
