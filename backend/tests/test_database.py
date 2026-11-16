"""Migration execution, persistence and graceful degradation when the database is unavailable."""

from __future__ import annotations

from sqlalchemy import inspect, text

PAYLOAD = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
}


def test_migration_created_the_table(client):
    engine = client.app.state.database.engine
    inspector = inspect(engine)
    assert "prediction_history" in inspector.get_table_names()
    columns = {col["name"] for col in inspector.get_columns("prediction_history")}
    assert {
        "id",
        "request_id",
        "airline",
        "source_city",
        "destination_city",
        "duration_hours",
        "stops",
        "days_left",
        "cabin",
        "predicted_fare",
        "lower_bound",
        "upper_bound",
        "model_version",
        "created_at",
    } <= columns


def test_migration_version_is_recorded(client):
    with client.app.state.database.engine.connect() as conn:
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == "0001_create_prediction_history"


def test_prediction_is_inserted(client):
    body = client.post("/api/v1/predict", json=PAYLOAD).json()
    assert body["persisted"] is True

    listing = client.get("/api/v1/predictions", params={"limit": 200}).json()
    match = [row for row in listing["items"] if row["request_id"] == body["request_id"]]
    assert len(match) == 1
    row = match[0]
    assert row["airline"] == "IndiGo"
    assert row["source_city"] == "Delhi"
    assert row["destination_city"] == "Mumbai"
    assert row["cabin"] == "Economy"
    assert row["days_left"] == 15
    assert row["stops"] == 0
    assert row["duration_hours"] == 2.17
    assert row["predicted_fare"] == body["prediction"]["estimated_fare"]
    assert row["id"] > 0


def test_get_single_prediction_by_id(client):
    created = client.post("/api/v1/predict", json=PAYLOAD).json()
    listing = client.get("/api/v1/predictions", params={"limit": 200}).json()
    row = next(item for item in listing["items"] if item["request_id"] == created["request_id"])

    response = client.get(f"/api/v1/predictions/{row['id']}")
    assert response.status_code == 200
    assert response.json()["request_id"] == created["request_id"]


def test_unknown_prediction_id_returns_404(client):
    response = client.get("/api/v1/predictions/99999999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_history_is_paginated_newest_first(client):
    for days in (10, 11, 12):
        client.post("/api/v1/predict", json={**PAYLOAD, "days_left": days})

    first_page = client.get("/api/v1/predictions", params={"limit": 2, "offset": 0}).json()
    second_page = client.get("/api/v1/predictions", params={"limit": 2, "offset": 2}).json()

    assert first_page["limit"] == 2
    assert len(first_page["items"]) <= 2
    assert first_page["total"] >= 3
    assert first_page["offset"] == 0
    assert second_page["offset"] == 2
    ids_first = [row["id"] for row in first_page["items"]]
    ids_second = [row["id"] for row in second_page["items"]]
    assert not set(ids_first) & set(ids_second)
    assert ids_first == sorted(ids_first, reverse=True)


def test_invalid_pagination_is_rejected(client):
    assert client.get("/api/v1/predictions", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/predictions", params={"limit": 1000}).status_code == 422
    assert client.get("/api/v1/predictions", params={"offset": -1}).status_code == 422


def test_prediction_survives_database_outage(no_db_client):
    client, _ = no_db_client
    response = client.post("/api/v1/predict", json=PAYLOAD)
    assert response.status_code == 200
    body = response.json()
    assert body["persisted"] is False
    assert any("PERSISTENCE_UNAVAILABLE" in warning for warning in body["warnings"])


def test_history_reports_outage(no_db_client):
    client, _ = no_db_client
    response = client.get("/api/v1/predictions")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_readiness_fails_without_database(no_db_client):
    client, _ = no_db_client
    response = client.get("/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["ready"] is False
    assert body["checks"]["database"]["status"] == "unavailable"
    assert "database" in body["message"].lower()


def test_health_stays_observable_without_database(no_db_client):
    client, _ = no_db_client
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "degraded"


def test_disabled_persistence_is_documented(tmp_path):
    from fastapi.testclient import TestClient

    from backend.app.main import create_app
    from backend.tests.conftest import make_settings

    settings = make_settings(tmp_path, persistence_enabled=False)
    with TestClient(create_app(settings)) as client:
        body = client.post("/api/v1/predict", json=PAYLOAD).json()
        assert body["persisted"] is False
        assert not any("PERSISTENCE_UNAVAILABLE" in w for w in body["warnings"])
        assert client.get("/api/v1/predictions").status_code == 503
        assert client.get("/ready").status_code == 200
        assert client.get("/health").json()["database"]["status"] == "disabled"
