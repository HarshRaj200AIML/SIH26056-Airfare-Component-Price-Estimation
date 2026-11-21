"""History 404 semantics and shared-key scoping.

A missing record must be a real 404 (never a 200 with an empty body), an existing record must be a
200, and a caller without the shared key must be rejected *before* the lookup, so the API cannot be
used to probe which ids exist. The API is single-tenant by design (no user accounts), so the shared
key is the only access boundary — see docs/phase_10/api_contract.md.

Rows are inserted through the repository rather than /predict so these tests do not depend on the
Phase 3 model artefact being present.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.database.repository import PredictionRepository
from backend.app.main import create_app
from backend.tests.conftest import make_settings, run_migrations

INPUTS = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": 0,
    "days_left": 15,
    "cabin": "Economy",
}

PREDICTION = {"estimated_fare": 3390.58, "lower_bound": 1519.43, "upper_bound": 5261.73}


def _seed(app, request_id: str = "seed-1"):
    with app.state.database.session() as session:
        return PredictionRepository(session).create(
            request_id=request_id,
            inputs=INPUTS,
            prediction=PREDICTION,
            model_version="phase3-v1.0.0",
            latency_ms=12.5,
        )


@pytest.fixture
def app_client(tmp_path):
    settings = make_settings(tmp_path)
    run_migrations(settings.database_url)
    app = create_app(settings)
    with TestClient(app) as client:
        yield app, client


@pytest.fixture
def keyed_client(tmp_path):
    settings = make_settings(tmp_path, api_key="test-shared-key-not-a-secret")
    run_migrations(settings.database_url)
    app = create_app(settings)
    with TestClient(app) as client:
        yield app, client


# --------------------------------------------------------------- record semantics
def test_existing_record_returns_200(app_client):
    app, client = app_client
    record = _seed(app)

    response = client.get(f"/api/v1/predictions/{record.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == record.id
    assert body["request_id"] == "seed-1"
    assert body["predicted_fare"] == 3390.58


def test_missing_record_returns_404(app_client):
    app, client = app_client
    _seed(app)

    response = client.get("/api/v1/predictions/999999")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "NOT_FOUND"
    assert "999999" in body["error"]["message"]
    assert body["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.parametrize("record_id", [0, -1, 2**31 - 1])
def test_wrong_id_returns_404(app_client, record_id):
    app, client = app_client
    _seed(app)

    response = client.get(f"/api/v1/predictions/{record_id}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_unknown_endpoint_is_a_structured_404(app_client):
    _, client = app_client

    response = client.get("/api/v1/history/1")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["success"] is False


def test_non_numeric_id_is_a_validation_error_not_a_missing_record(app_client):
    _, client = app_client

    response = client.get("/api/v1/predictions/not-an-id")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_empty_history_returns_an_empty_page(app_client):
    _, client = app_client

    response = client.get("/api/v1/predictions")

    assert response.status_code == 200
    assert response.json() == {"total": 0, "limit": 50, "offset": 0, "items": []}


# ---------------------------------------------------------- access boundary (key)
def test_history_requires_the_shared_key_once_configured(keyed_client):
    app, client = keyed_client
    record = _seed(app)

    assert client.get("/api/v1/predictions").status_code == 401
    assert (
        client.get("/api/v1/predictions", headers={"X-API-Key": "wrong"}).status_code == 401
    )
    allowed = client.get(
        "/api/v1/predictions", headers={"X-API-Key": "test-shared-key-not-a-secret"}
    )
    assert allowed.status_code == 200

    detail = client.get(
        f"/api/v1/predictions/{record.id}", headers={"X-API-Key": "test-shared-key-not-a-secret"}
    )
    assert detail.status_code == 200


def test_missing_key_cannot_probe_which_ids_exist(keyed_client):
    _, client = keyed_client

    unauthorised = client.get("/api/v1/predictions/999999")
    wrong_key = client.get("/api/v1/predictions/999999", headers={"X-API-Key": "wrong"})

    # 401 for both an existing and a missing id: the lookup never runs without a valid key.
    assert unauthorised.status_code == 401
    assert wrong_key.status_code == 401
    assert unauthorised.json()["error"]["code"] == "UNAUTHORIZED"
