"""Phase 16 — integration, migration portability and regression of Phases 4–11.

Two things are checked here that the per-phase suites cannot:

1. the new migration upgrades, downgrades and re-upgrades on a scratch database without touching
   ``prediction_history``;
2. every earlier capability still answers with its documented benchmark values.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"


def _config(url: str) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def _tables(db_path: Path) -> set[str]:
    with sqlite3.connect(db_path) as connection:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {row[0] for row in rows}


def _columns(db_path: Path, table: str) -> set[str]:
    with sqlite3.connect(db_path) as connection:
        rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return {row[1] for row in rows}


def test_migration_upgrade_downgrade_upgrade(tmp_path) -> None:
    db = tmp_path / "migration.db"
    url = f"sqlite:///{db}"
    os.environ["ALEMBIC_DATABASE_URL"] = url
    try:
        command.upgrade(_config(url), "head")
        tables = _tables(db)
        assert {"prediction_history", "fare_alert_notifications"} <= tables
        columns = _columns(db, "fare_alerts")
        assert {"alert_type", "threshold_fare", "cooldown_minutes", "days_left"} <= columns

        command.downgrade(_config(url), "0002_create_intelligence_tables")
        after = _tables(db)
        assert "fare_alert_notifications" not in after
        assert "prediction_history" in after, "downgrade must not drop earlier tables"
        assert "alert_type" not in _columns(db, "fare_alerts")

        command.upgrade(_config(url), "head")
        assert "fare_alert_notifications" in _tables(db)
        assert {"status", "alert_type", "days_left", "channel"} <= _columns(db, "fare_alerts")
        with sqlite3.connect(db) as connection:
            assert connection.execute("SELECT COUNT(*) FROM prediction_history").fetchone()[0] == 0
        assert {
            "fare_scenarios",
            "fare_recommendations",
            "route_alternatives",
            "budget_plans",
            "fare_anomaly_events",
            "eco_estimates",
        } <= _tables(db), "earlier intelligence tables must survive the round trip"
    finally:
        os.environ.pop("ALEMBIC_DATABASE_URL", None)


def test_openapi_documents_the_new_endpoints(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    for path in (
        "/api/v1/routes/optimize",
        "/api/v1/routes/alternatives",
        "/api/v1/anomalies/detect",
        "/api/v1/anomalies/history",
        "/api/v1/anomalies/summary",
        "/api/v1/alerts",
        "/api/v1/alerts/{alert_id}",
        "/api/v1/notifications",
        "/api/v1/eco/estimate",
        "/api/v1/eco/compare",
        "/api/v1/eco/methodology",
    ):
        assert path in paths, f"{path} is missing from the OpenAPI document"


def test_benchmark_prediction_is_unchanged(client: TestClient) -> None:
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
    body = response.json()
    assert response.status_code == 200
    assert body["prediction"]["estimated_fare"] == 3_390.58
    assert body["prediction"]["lower_bound"] == 1_519.43
    assert body["prediction"]["upper_bound"] == 5_261.73
    assert body["model"]["version"] == "phase3-v1.0.0"


def test_model_metrics_are_unchanged(client: TestClient) -> None:
    body = client.get("/api/v1/model-info").json()
    test = body["metrics"]["test"]
    assert round(test["mae"], 4) == 2613.2787
    assert round(test["r2"], 6) == 0.953121
    assert round(test["mdape_pct"], 4) == 11.7669


def test_earlier_capabilities_still_answer(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200

    advice = client.post(
        "/api/v1/advice",
        json={
            "airline": "IndiGo",
            "source_city": "Delhi",
            "destination_city": "Mumbai",
            "duration": 2.17,
            "stops": "zero",
            "days_left": 15,
            "cabin": "Economy",
            "quoted_fare": 5900,
            "max_budget": 5000,
        },
    )
    assert advice.status_code == 200
    assert advice.json()["decision"] == "wait"

    calendar = client.post(
        "/api/v1/fare-calendar",
        json={
            "airline": "IndiGo",
            "source_city": "Delhi",
            "destination_city": "Mumbai",
            "duration": 2.17,
            "stops": "zero",
            "cabin": "Economy",
        },
    ).json()
    assert calendar["axis"] == "days_left"
    assert calendar["date_effects_available"] is False
    assert len(calendar["windows"]) == 8

    explanation = client.post(
        "/api/v1/predict/explain",
        json={
            "airline": "IndiGo",
            "source_city": "Delhi",
            "destination_city": "Mumbai",
            "duration": 2.17,
            "stops": "zero",
            "days_left": 15,
            "cabin": "Economy",
        },
    ).json()
    assert explanation["contributions"]
    assert abs(
        explanation["baseline_fare"]
        + explanation["positive_total_inr"]
        + explanation["negative_total_inr"]
        - explanation["prediction"]["estimated_fare"]
    ) < 1.0

    history = client.get("/api/v1/predictions").json()
    assert history["total"] >= 1
    assert client.get("/api/v1/airlines").status_code == 200
    assert client.get("/api/v1/routes").status_code == 200
    assert client.get("/api/v1/cabins").status_code == 200
    assert client.get("/api/v1/stops").status_code == 200


def test_new_endpoints_share_the_error_envelope(client: TestClient) -> None:
    bad = client.post("/api/v1/eco/estimate", json={"source_city": "Delhi"})
    assert bad.status_code == 422
    body = bad.json()
    assert body["success"] is False
    assert body["error"]["code"]
    assert body["request_id"]


def test_request_id_propagates_to_new_endpoints(client: TestClient) -> None:
    response = client.get("/api/v1/eco/methodology", headers={"X-Request-ID": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"


def test_rate_limit_protects_the_new_post_endpoints(tmp_path) -> None:
    from backend.tests.conftest import make_settings, run_migrations

    settings = make_settings(tmp_path, rate_limit_per_minute=1)
    run_migrations(settings.database_url)
    from backend.app.main import create_app

    with TestClient(create_app(settings)) as limited:
        first = limited.post(
            "/api/v1/eco/estimate",
            json={"source_city": "Delhi", "destination_city": "Mumbai"},
        )
        second = limited.post(
            "/api/v1/eco/estimate",
            json={"source_city": "Delhi", "destination_city": "Mumbai"},
        )
    assert first.status_code == 200
    assert second.status_code == 429
    assert "Retry-After" in second.headers
