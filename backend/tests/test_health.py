"""Startup, health, readiness and documentation endpoints."""

from __future__ import annotations


def test_root_banner(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Airfare Component" in response.text
    assert "SIH26056" in response.text
    assert "Historical model — not live pricing" in response.text
    for link in (
        "https://sih26056-airfare-component-frontend.vercel.app/",
        "/docs",
        "/redoc",
        "/health",
        "/ready",
        "/openapi.json",
    ):
        assert f'href="{link}"' in response.text


def test_health_reports_model_and_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ok", "degraded"}
    assert body["model"]["loaded"] is True
    assert body["model"]["status"] == "ready"
    assert body["model"]["version"] == "phase3-v1.0.0"
    assert body["model"]["version_match"] is True
    assert body["database"]["status"] == "ok"
    assert body["uptime_seconds"] >= 0


def test_ready_when_dependencies_are_healthy(client):
    response = client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["ready"] is True
    assert body["checks"]["model"]["loaded"] is True
    assert body["checks"]["database"]["status"] == "ok"


def test_request_id_is_echoed(client):
    response = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"


def test_request_id_generated_when_absent(client):
    response = client.get("/health")
    assert response.headers.get("X-Request-ID")
    assert len(response.headers["X-Request-ID"]) == 32


def test_swagger_and_redoc_available(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    schema = client.get("/openapi.json").json()
    assert schema["info"]["version"]
    for path in (
        "/api/v1/predict",
        "/api/v1/predict/explain",
        "/api/v1/airlines",
        "/api/v1/routes",
        "/api/v1/cabins",
        "/api/v1/stops",
        "/api/v1/predictions",
        "/api/v1/model-info",
        "/health",
        "/ready",
    ):
        assert path in schema["paths"], f"{path} missing from OpenAPI"


def test_openapi_documents_validation_errors(client):
    schema = client.get("/openapi.json").json()
    predict_ops = schema["paths"]["/api/v1/predict"]["post"]
    assert "422" in predict_ops["responses"]
    assert predict_ops["requestBody"]["content"]["application/json"]["schema"]


def test_unknown_route_returns_structured_404(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "NOT_FOUND"
