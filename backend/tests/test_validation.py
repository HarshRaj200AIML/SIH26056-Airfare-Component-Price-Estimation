"""Input validation: every documented rejection path, with its machine-readable code."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    ("mutation", "expected_codes"),
    [
        # model-driven rejections (feature schema / support ranges)
        ({"airline": "Emirates"}, {"UNKNOWN_CATEGORY"}),
        ({"cabin": "Premium Economy"}, {"UNKNOWN_CATEGORY"}),
        ({"source_city": "Atlantis"}, {"UNKNOWN_CATEGORY"}),
        ({"destination_city": "Paris"}, {"UNKNOWN_CATEGORY"}),
        ({"days_left": 60}, {"OUT_OF_SUPPORT"}),
        ({"duration": 55.0}, {"OUT_OF_SUPPORT"}),
        # schema-driven rejections (Pydantic)
        ({"days_left": 0}, {"VALIDATION_ERROR"}),
        ({"days_left": 400}, {"VALIDATION_ERROR"}),
        ({"duration": -1}, {"VALIDATION_ERROR"}),
        ({"duration": 500}, {"VALIDATION_ERROR"}),
        ({"stops": "five"}, {"VALIDATION_ERROR"}),
        ({"cabin": ""}, {"VALIDATION_ERROR"}),
        ({"airline": ""}, {"VALIDATION_ERROR"}),
        ({"source_city": "Delhi", "destination_city": "Delhi"}, {"VALIDATION_ERROR", "SAME_CITY"}),
        ({"source_city": "delhi", "destination_city": "DELHI"}, {"VALIDATION_ERROR", "SAME_CITY"}),
        ({"days_left": "soon"}, {"VALIDATION_ERROR"}),
        ({"duration": "two hours"}, {"VALIDATION_ERROR"}),
        ({"unexpected_field": 1}, {"VALIDATION_ERROR"}),
        ({"departure_slot": "Mid Morning!!"}, {"VALIDATION_ERROR"}),
    ],
)
def test_invalid_inputs_are_rejected_with_clear_codes(client, payload, mutation, expected_codes):
    response = client.post("/api/v1/predict", json={**payload, **mutation})
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] in expected_codes, body
    assert body["error"]["message"]
    assert body["request_id"]


@pytest.mark.parametrize(
    "field",
    ["airline", "source_city", "destination_city", "duration", "stops", "days_left", "cabin"],
)
def test_missing_required_field_is_rejected(client, payload, field):
    incomplete = {key: value for key, value in payload.items() if key != field}
    response = client.post("/api/v1/predict", json=incomplete)
    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    fields = [item["field"] for item in body["error"]["details"].get("fields", [])]
    assert field in fields


def test_unknown_category_lists_allowed_values(client, payload):
    body = client.post("/api/v1/predict", json={**payload, "airline": "Emirates"}).json()
    details = body["error"]["details"]
    assert details["field"] == "airline"
    assert "IndiGo" in details["allowed"]


def test_out_of_support_reports_trained_range(client, payload):
    body = client.post("/api/v1/predict", json={**payload, "days_left": 60}).json()
    details = body["error"]["details"]
    assert details["field"] == "days_left"
    assert details["min"] == 1
    assert details["max"] == 49


def test_malformed_json_is_rejected(client):
    response = client.post(
        "/api/v1/predict", content=b'{"airline": ', headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["success"] is False


def test_wrong_content_type_is_rejected(client, payload):
    response = client.post(
        "/api/v1/predict", content="airline=IndiGo", headers={"Content-Type": "text/plain"}
    )
    assert response.status_code in {400, 422}
    assert response.json()["success"] is False


def test_validation_errors_do_not_leak_internals(client, payload):
    response = client.post("/api/v1/predict", json={**payload, "airline": "Emirates"})
    raw = response.text.lower()
    for leak in ("traceback", "/workspace", "site-packages", "sklearn"):
        assert leak not in raw


def test_explanation_endpoint_validates_too(client, payload):
    response = client.post("/api/v1/predict/explain", json={**payload, "days_left": 90})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "OUT_OF_SUPPORT"
