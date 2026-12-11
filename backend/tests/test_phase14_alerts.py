"""Phase 14 — smart alerts.

Covers the lifecycle (create/update/pause/resume/delete), threshold evaluation, duplicate
suppression, cooldown, expiry, idempotency, provider honesty and ownership. Each test gets its own
database so one alert cannot leak into another assertion.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.tests.conftest import make_settings, run_migrations

BASE_ALERT = {
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "cabin": "Economy",
    "days_left": 15,
    "alert_type": "predicted_fare_below",
    "threshold_fare": 7000,
}


def create(client: TestClient, **overrides) -> dict:
    response = client.post("/api/v1/alerts", json={**BASE_ALERT, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def test_create_and_get(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client, name="Cheap DMM")
    assert alert["status"] == "active"
    assert alert["alert_type"] == "predicted_fare_below"
    fetched = client.get(f"/api/v1/alerts/{alert['alert_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["alert_id"] == alert["alert_id"]


def test_threshold_crossing_triggers_and_notifies(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client, threshold_fare=100_000)  # any estimate is below this
    outcome = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert outcome["status"] == "triggered"
    assert outcome["estimated_fare"] is not None
    assert outcome["notification_status"] == "sent"
    notifications = client.get("/api/v1/notifications").json()
    assert notifications["total"] == 1
    assert notifications["items"][0]["channel"] == "in_app"


def test_no_crossing_is_not_triggered(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client, threshold_fare=1)  # nothing is below ₹1
    outcome = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert outcome["status"] == "not_triggered"
    assert outcome["notification_status"] is None
    assert client.get("/api/v1/notifications").json()["total"] == 0


def test_repeated_evaluation_is_duplicate_suppressed(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client, threshold_fare=100_000)
    first = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    second = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert first["status"] == "triggered"
    assert second["status"] == "duplicate_suppressed"
    assert client.get("/api/v1/notifications").json()["total"] == 1, "no second notification"


def test_cooldown_suppresses_a_different_estimate(isolated_client, monkeypatch) -> None:
    client, _ = isolated_client
    alert = create(client, threshold_fare=100_000)
    service = client.app.state.alert_service
    fares = iter([5_000.0, 4_000.0])

    def fake_estimate(row, duration):  # noqa: ANN001 - matches the service signature
        return next(fares), "IndiGo", 3_000.0, 7_000.0

    monkeypatch.setattr(service, "_estimate_for", fake_estimate)
    first = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    second = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert first["status"] == "triggered"
    assert second["status"] == "cooldown_suppressed"
    assert "cooldown" in second["message"]
    assert client.get("/api/v1/notifications").json()["total"] == 1


def test_pause_resume_and_paused_evaluation(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client)
    paused = client.patch(f"/api/v1/alerts/{alert['alert_id']}", json={"status": "paused"}).json()
    assert paused["status"] == "paused"
    outcome = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert outcome["status"] == "paused"
    resumed = client.patch(f"/api/v1/alerts/{alert['alert_id']}", json={"status": "active"}).json()
    assert resumed["status"] == "active"


def test_expiry(isolated_client) -> None:
    client, _ = isolated_client
    past = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    alert = create(client, expires_at=past)
    outcome = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert outcome["status"] == "expired"
    assert client.get(f"/api/v1/alerts/{alert['alert_id']}").json()["status"] == "expired"


def test_observed_fare_alert_is_inactive(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client, alert_type="observed_fare_below", threshold_fare=4000)
    outcome = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert outcome["status"] == "provider_inactive"
    assert "never substituted" in outcome["message"]
    assert client.get("/api/v1/notifications").json()["total"] == 0


def test_estimate_change_records_a_baseline_first(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client, alert_type="estimate_change", tolerance_pct=5, threshold_fare=None)
    outcome = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert outcome["status"] == "not_triggered"
    assert "baseline" in outcome["message"]
    assert client.get(f"/api/v1/alerts/{alert['alert_id']}/events").json()["total"] == 1


def test_estimate_change_fires_beyond_tolerance(isolated_client, monkeypatch) -> None:
    client, _ = isolated_client
    alert = create(client, alert_type="estimate_change", tolerance_pct=5, threshold_fare=None)
    service = client.app.state.alert_service
    fares = iter([4_000.0, 5_000.0])

    def fake_estimate(row, duration):  # noqa: ANN001
        return next(fares), "IndiGo", 3_000.0, 7_000.0

    monkeypatch.setattr(service, "_estimate_for", fake_estimate)
    client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate")
    second = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert second["status"] == "triggered"
    assert second["change_pct"] == 25.0


def test_email_channel_is_skipped_not_faked(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client, threshold_fare=100_000, channel="email")
    outcome = client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate").json()
    assert outcome["status"] == "triggered"
    assert outcome["notification_status"] == "skipped"
    body = client.get("/api/v1/notifications").json()
    assert body["items"][0]["status"] == "skipped"
    email = next(p for p in body["provider_status"]["providers"] if p["provider"] == "email")
    assert email["available"] is False
    assert body["provider_status"]["live_observation_source"]["available"] is False


def test_bulk_evaluation_is_bounded_and_idempotent(isolated_client) -> None:
    client, _ = isolated_client
    create(client, threshold_fare=100_000)
    create(client, threshold_fare=100_000, name="second")
    first = client.post("/api/v1/alerts/evaluate").json()
    assert first["evaluated"] == 2
    assert first["notifications_sent"] == 2
    second = client.post("/api/v1/alerts/evaluate").json()
    assert second["notifications_sent"] == 0
    assert first["evaluated"] >= second["evaluated"]


def test_delete_removes_alert_and_children(isolated_client) -> None:
    client, _ = isolated_client
    alert = create(client, threshold_fare=100_000)
    client.post(f"/api/v1/alerts/{alert['alert_id']}/evaluate")
    assert client.delete(f"/api/v1/alerts/{alert['alert_id']}").status_code == 204
    assert client.get(f"/api/v1/alerts/{alert['alert_id']}").status_code == 404
    assert client.get("/api/v1/alerts").json()["total"] == 0
    assert client.get("/api/v1/notifications").json()["total"] == 0


def test_validation_requires_a_threshold_for_its_type(isolated_client) -> None:
    client, _ = isolated_client
    response = client.post(
        "/api/v1/alerts",
        json={**BASE_ALERT, "threshold_fare": None},
    )
    assert response.status_code == 422


def test_alerts_require_the_api_key_when_configured(tmp_path) -> None:
    settings = make_settings(tmp_path, api_key="s3cret-key")
    run_migrations(settings.database_url)
    with TestClient(create_app(settings)) as guarded:
        assert guarded.get("/api/v1/alerts").status_code == 401
        created = guarded.post(
            "/api/v1/alerts", json=BASE_ALERT, headers={"X-API-Key": "s3cret-key"}
        )
        assert created.status_code == 201
        assert (
            guarded.get("/api/v1/alerts", headers={"X-API-Key": "wrong"}).status_code == 401
        )
        assert (
            guarded.get("/api/v1/alerts", headers={"X-API-Key": "s3cret-key"}).json()["total"]
            == 1
        )


def test_alert_hides_another_owners_records(tmp_path) -> None:
    """Ownership is a key scope: a second key must not see the first key's alert."""
    settings = make_settings(tmp_path, api_key="key-one")
    run_migrations(settings.database_url)
    with TestClient(create_app(settings)) as client_one:
        alert = client_one.post(
            "/api/v1/alerts", json=BASE_ALERT, headers={"X-API-Key": "key-one"}
        ).json()
    other = Settings(**{**settings.model_dump(), "api_key": "key-two"})
    with TestClient(create_app(other)) as client_two:
        assert (
            client_two.get("/api/v1/alerts", headers={"X-API-Key": "key-two"}).json()["total"]
            == 0
        )
        assert (
            client_two.get(
                f"/api/v1/alerts/{alert['alert_id']}", headers={"X-API-Key": "key-two"}
            ).status_code
            == 404
        )
