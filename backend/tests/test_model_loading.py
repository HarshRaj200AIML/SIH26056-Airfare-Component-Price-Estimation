"""Model loading, compatibility validation and the model-info contract."""

from __future__ import annotations


def test_model_is_loaded_once_and_reused(client):
    app = client.app
    first = app.state.model_service.predictor
    assert first is not None
    assert app.state.model_service.status == "ready"
    assert app.state.model_service.load_seconds > 0
    # repeated requests must not rebuild the predictor
    client.post(
        "/api/v1/predict",
        json={
            "airline": "IndiGo",
            "source_city": "Delhi",
            "destination_city": "Mumbai",
            "duration": 2.17,
            "stops": "zero",
            "days_left": 15,
            "cabin": "Economy",
        },
    )
    assert app.state.model_service.predictor is first


def test_model_artefacts_match_inference_contract(client):
    service = client.app.state.model_service
    predictor = service.predictor
    assert "prep" in predictor.pipeline.named_steps
    assert "model" in predictor.pipeline.named_steps
    assert predictor.conformal["half_width_by_cabin"].keys() == {"Business", "Economy"}
    assert service.version_match is True


def test_model_info_has_no_paths_or_secrets(client):
    response = client.get("/api/v1/model-info")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Random Forest"
    assert body["version"] == "phase3-v1.0.0"
    assert body["metrics"]["test"]["mae"] == 2613.2787
    assert body["metrics"]["test"]["r2"] == 0.953121
    assert body["dataset"]["rows"] == 300153
    assert body["dataset"]["features"] == 20
    assert body["interval"]["half_width_by_cabin"]["Business"] == 9971.65
    assert body["interval"]["method"].startswith("split conformal")
    assert any("Hyderabad" in w for w in body["known_weaknesses"])
    raw = response.text.lower()
    for leak in ("/workspace", "models/phase3", "postgresql://", "password", "secret"):
        assert leak not in raw


def test_model_info_states_data_limitations(client):
    body = client.get("/api/v1/model-info").json()
    joined = " ".join(body["limitations"]).lower()
    assert "departure date" in joined
    assert "booking timestamp" in joined


def test_model_unavailable_app_starts_degraded(no_model_client):
    client, _ = no_model_client
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "degraded"
    assert health.json()["model"]["loaded"] is False
    assert "FileNotFoundError" in health.json()["model"]["error"]


def test_model_unavailable_readiness_fails(no_model_client):
    client, _ = no_model_client
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["ready"] is False
    assert "model" in response.json()["message"].lower()


def test_model_unavailable_prediction_returns_503(no_model_client):
    client, _ = no_model_client
    response = client.post(
        "/api/v1/predict",
        json={
            "airline": "IndiGo",
            "source_city": "Delhi",
            "destination_city": "Mumbai",
            "duration": 2.17,
            "stops": "zero",
            "days_left": 15,
            "cabin": "Economy",
        },
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "MODEL_UNAVAILABLE"


def test_model_unavailable_catalog_returns_503(no_model_client):
    client, _ = no_model_client
    assert client.get("/api/v1/airlines").status_code == 503
    assert client.get("/api/v1/model-info").status_code == 503


def test_model_reproducibility_matches_phase3_predictor(client):
    """The API must return exactly what the Phase 3 inference contract returns."""
    from src.inference.predict import FarePredictor

    payload = {
        "airline": "IndiGo",
        "source_city": "Delhi",
        "destination_city": "Mumbai",
        "duration": 2.17,
        "stops": "zero",
        "days_left": 15,
        "cabin": "Economy",
    }
    expected = FarePredictor().predict(payload)["predicted_fare"]
    served = client.post("/api/v1/predict", json=payload).json()["prediction"]["estimated_fare"]
    assert round(served, 2) == round(expected, 2)
