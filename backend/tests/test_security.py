"""Security behaviours: rate limiting, body-size cap, API key, CORS, error hygiene."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.tests.conftest import make_settings, run_migrations

PAYLOAD = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
}


def test_rate_limit_returns_429(rate_limited_client):
    assert rate_limited_client.post("/api/v1/predict", json=PAYLOAD).status_code == 200
    assert rate_limited_client.post("/api/v1/predict", json=PAYLOAD).status_code == 200
    third = rate_limited_client.post("/api/v1/predict", json=PAYLOAD)
    assert third.status_code == 429
    assert third.json()["error"]["code"] == "RATE_LIMITED"
    assert "Retry-After" in third.headers


def test_rate_limit_does_not_apply_to_health(rate_limited_client):
    for _ in range(5):
        assert rate_limited_client.get("/health").status_code == 200


def test_oversized_body_is_rejected(isolated_client):
    client, settings = isolated_client
    huge = {**PAYLOAD, "airline": "IndiGo" + "x" * settings.max_request_bytes}
    response = client.post("/api/v1/predict", json=huge)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_api_key_is_enforced_when_configured(tmp_path):
    settings = make_settings(tmp_path, api_key="test-key-value")
    run_migrations(settings.database_url)  # history must be readable to prove the key was accepted
    with TestClient(create_app(settings)) as client:
        unauthorised = client.get("/api/v1/predictions")
        assert unauthorised.status_code == 401
        assert unauthorised.json()["error"]["code"] == "UNAUTHORIZED"

        wrong = client.get("/api/v1/predictions", headers={"X-API-Key": "nope"})
        assert wrong.status_code == 401

        authorised = client.get("/api/v1/predictions", headers={"X-API-Key": "test-key-value"})
        assert authorised.status_code == 200


def test_open_history_when_no_key_configured(client):
    assert client.get("/api/v1/predictions").status_code == 200


def test_api_key_never_echoed_in_errors(tmp_path):
    settings = make_settings(tmp_path, api_key="super-secret-key")
    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/predictions")
        assert "super-secret-key" not in response.text


def test_cors_allows_configured_origin(client):
    response = client.options(
        "/api/v1/predict",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code in {200, 204}
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_cors_rejects_unknown_origin(client):
    response = client.options(
        "/api/v1/predict",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.headers.get("access-control-allow-origin") not in {"http://evil.example", "*"}


def test_500_errors_do_not_leak_tracebacks(client, monkeypatch):
    """Force an unexpected failure inside the prediction path and check the response body."""
    service = client.app.state.model_service
    monkeypatch.setattr(
        service,
        "predict",
        lambda payload: (_ for _ in ()).throw(RuntimeError("internal detail that must not leak")),
    )
    response = client.post("/api/v1/predict", json=PAYLOAD)
    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert "internal detail" not in response.text
    assert "Traceback" not in response.text


def test_sql_injection_attempt_is_a_validation_error(client):
    response = client.post(
        "/api/v1/predict", json={**PAYLOAD, "airline": "IndiGo'; DROP TABLE prediction_history; --"}
    )
    assert response.status_code == 422
    # table still exists and is queryable
    assert client.get("/api/v1/predictions").status_code == 200


def test_security_headers_present_on_errors(client):
    response = client.get("/api/v1/predictions/99999999")
    assert response.status_code == 404
    assert response.headers.get("X-Request-ID")
