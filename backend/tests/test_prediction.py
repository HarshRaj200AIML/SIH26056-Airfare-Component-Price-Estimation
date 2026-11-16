"""Happy-path prediction behaviour, interval correctness and persistence."""

from __future__ import annotations


def test_valid_prediction_returns_full_contract(client, payload):
    response = client.post("/api/v1/predict", json=payload)
    assert response.status_code == 200
    body = response.json()

    assert body["success"] is True
    assert body["message"] == "Estimated airfare generated successfully."
    assert body["request_id"]
    assert body["model"]["name"] == "Random Forest"
    assert body["model"]["version"] == "phase3-v1.0.0"
    assert body["disclaimer"].startswith("Model estimate")

    prediction = body["prediction"]
    assert prediction["currency"] == "INR"
    assert prediction["estimated_fare"] > 0
    assert prediction["lower_bound"] <= prediction["estimated_fare"] <= prediction["upper_bound"]
    assert prediction["interval_nominal_coverage"] == 0.8
    assert "not a guaranteed" in prediction["interval_note"]
    assert "airfare range" in prediction["interval_note"]


def test_interval_is_cabin_specific(client, payload):
    economy = client.post("/api/v1/predict", json={**payload, "cabin": "Economy"}).json()
    business = client.post("/api/v1/predict", json={**payload, "cabin": "Business"}).json()

    econ_width = economy["prediction"]["upper_bound"] - economy["prediction"]["lower_bound"]
    biz_width = business["prediction"]["upper_bound"] - business["prediction"]["lower_bound"]
    # Mondrian calibration: Business width is much larger than Economy (±9971.65 vs ±1871.15)
    assert biz_width > econ_width * 2
    assert round(econ_width, 2) == round(2 * 1871.15, 2)
    assert round(biz_width, 2) == round(2 * 9971.65, 2)


def test_business_fare_exceeds_economy(client, payload):
    economy = client.post("/api/v1/predict", json=payload).json()["prediction"]["estimated_fare"]
    business = client.post("/api/v1/predict", json={**payload, "cabin": "Business"}).json()[
        "prediction"
    ]["estimated_fare"]
    assert business > economy


def test_known_value_is_reproducible(client, payload):
    """Same input, same model, same prediction — twice, and across a fresh request."""
    first = client.post("/api/v1/predict", json=payload).json()["prediction"]["estimated_fare"]
    second = client.post("/api/v1/predict", json=payload).json()["prediction"]["estimated_fare"]
    assert first == second
    assert round(first, 2) == 3390.58  # measured Phase 3 value for this exact input


def test_days_left_changes_prediction(client, payload):
    near = client.post("/api/v1/predict", json={**payload, "days_left": 2}).json()
    far = client.post("/api/v1/predict", json={**payload, "days_left": 45}).json()
    assert near["prediction"]["estimated_fare"] != far["prediction"]["estimated_fare"]


def test_defaults_are_reported_as_warnings(client, payload):
    body = client.post("/api/v1/predict", json=payload).json()
    assert body["resolved_inputs"]["departure_slot"] == "Morning"
    assert any("DEPARTURE_SLOT_DEFAULTED" in warning for warning in body["warnings"])


def test_explicit_slots_are_accepted_and_not_defaulted(client, payload):
    body = client.post(
        "/api/v1/predict",
        json={**payload, "departure_slot": "Late_Night", "arrival_slot": "Early_Morning"},
    ).json()
    assert body["resolved_inputs"]["departure_slot"] == "Late_Night"
    assert not any("DEFAULTED" in warning for warning in body["warnings"])


def test_stop_spellings_are_normalised(client, payload):
    for spelling in ("zero", "0", "non-stop", "Non_Stop"):
        response = client.post("/api/v1/predict", json={**payload, "stops": spelling})
        assert response.status_code == 200, response.text
        assert response.json()["resolved_inputs"]["stops"] == 0


def test_cabin_and_airline_are_case_insensitive(client, payload):
    response = client.post(
        "/api/v1/predict", json={**payload, "cabin": "economy", "airline": "indigo"}
    )
    assert response.status_code == 200
    assert response.json()["resolved_inputs"]["airline"] == "IndiGo"
    assert response.json()["resolved_inputs"]["cabin"] == "Economy"


def test_prediction_is_persisted(client):
    from src.inference import predict as _  # noqa: F401 - ensure the model package is importable

    body = client.post(
        "/api/v1/predict",
        json={
            "airline": "Air India",
            "source_city": "Chennai",
            "destination_city": "Kolkata",
            "duration": 3.0,
            "stops": "one",
            "days_left": 21,
            "cabin": "Economy",
        },
    ).json()
    assert body["persisted"] is True

    # history is addressed by integer id; a request-id UUID is not a valid path parameter
    record = client.get(f"/api/v1/predictions/{body['request_id']}")
    assert record.status_code == 422

    listing = client.get("/api/v1/predictions", params={"limit": 200}).json()
    match = [item for item in listing["items"] if item["request_id"] == body["request_id"]]
    assert match, "prediction was not written to history"
    saved = match[0]
    assert saved["predicted_fare"] == body["prediction"]["estimated_fare"]
    assert saved["lower_bound"] == body["prediction"]["lower_bound"]
    assert saved["model_version"] == "phase3-v1.0.0"


def test_response_schema_matches_documented_contract(client, payload):
    body = client.post("/api/v1/predict", json=payload).json()
    schema = client.get("/openapi.json").json()
    predict_schema = schema["components"]["schemas"]["PredictionResponse"]
    for field in predict_schema["properties"]:
        assert field in body, f"{field} missing from response"


def test_latency_is_recorded_in_history(client, payload):
    body = client.post("/api/v1/predict", json=payload).json()
    listing = client.get("/api/v1/predictions", params={"limit": 200}).json()
    saved = next(item for item in listing["items"] if item["request_id"] == body["request_id"])
    assert saved["latency_ms"] is not None and saved["latency_ms"] >= 0
