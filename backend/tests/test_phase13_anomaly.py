"""Phase 13 — fare anomaly detection.

The detector must be evidence-based, cabin-aware, and must never call an anomaly fraud. The
false-positive cases (Business vs Economy, an ordinary mid-range fare) matter as much as the hits.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app

ITINERARY = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
}


def detect(client: TestClient, fare: float, **overrides):
    return client.post(
        "/api/v1/anomalies/detect", json={**ITINERARY, "observed_fare": fare, **overrides}
    )


def test_a_typical_fare_is_normal(client: TestClient) -> None:
    body = detect(client, 3_400).json()
    assert body["status"] == "scored"
    assert body["classification"] == "normal"
    assert body["severity"] == "none"
    assert body["baseline"]["sample_size"] >= 30
    assert body["observed_fare"] == 3_400


def test_a_high_fare_scores_positive(client: TestClient) -> None:
    body = detect(client, 40_000).json()
    assert body["status"] == "scored"
    assert body["score"] > 0
    assert body["direction"] == "high"
    assert body["classification"] in {"unusual", "highly_unusual"}


def test_a_low_fare_scores_negative(client: TestClient) -> None:
    body = detect(client, 250).json()
    assert body["status"] == "scored"
    assert body["score"] < 0
    assert body["direction"] == "low"


def test_business_fares_are_not_flagged_against_economy(client: TestClient) -> None:
    response = client.post(
        "/api/v1/anomalies/detect",
        json={
            "airline": "AirAsia",
            "source_city": "Delhi",
            "destination_city": "Bangalore",
            "duration": 2.5,
            "stops": "two_or_more",
            "days_left": 16,
            "cabin": "Business",
            "observed_fare": 42_025,
        },
    )
    body = response.json()
    assert response.status_code == 200
    assert body["classification"] == "normal", "a normally priced Business fare is not an anomaly"
    assert body["baseline"]["reference_group"].endswith("Business")


def test_score_is_a_distance_not_a_probability(client: TestClient) -> None:
    body = detect(client, 9_500).json()
    assert body["score"] is not None
    assert 0 <= body["score"] <= 100
    assert "probability" not in body["reason"].lower()
    assert "fraud" not in (body["classification"] or "")


def test_response_documents_that_anomaly_is_not_fraud(client: TestClient) -> None:
    body = detect(client, 9_500).json()
    assert any("not fraud detection" in item.lower() for item in body["limitations"])


def test_persistence_and_history(client: TestClient) -> None:
    before = client.get("/api/v1/anomalies/history").json()["total"]
    detect(client, 12_000)
    after = client.get("/api/v1/anomalies/history").json()
    assert after["total"] == before + 1
    assert after["items"][0]["method"] == "robust_z"


def test_history_filters(client: TestClient) -> None:
    detect(client, 3_400)
    filtered = client.get(
        "/api/v1/anomalies/history",
        params={"airline": "IndiGo", "source_city": "Delhi", "cabin": "Economy"},
    ).json()
    assert filtered["total"] >= 1
    assert all(item["airline"] == "IndiGo" for item in filtered["items"])
    empty = client.get("/api/v1/anomalies/history", params={"airline": "Vistara Airlines"}).json()
    assert empty["total"] == 0


def test_summary_aggregates_stored_detections(client: TestClient) -> None:
    detect(client, 3_400)
    body = client.get("/api/v1/anomalies/summary").json()
    assert body["total_events"] >= 1
    assert sum(body["by_classification"].values()) == body["total_events"]


def test_missing_or_invalid_fare_is_rejected(client: TestClient) -> None:
    assert client.post("/api/v1/anomalies/detect", json=ITINERARY).status_code == 422
    assert detect(client, 0).status_code == 422
    assert detect(client, -50).status_code == 422


def test_unknown_airline_is_rejected_by_the_predictor(client: TestClient) -> None:
    assert detect(client, 3_400, airline="Air Atlantis").status_code == 422


def test_insufficient_evidence_when_the_corpus_is_missing(tmp_path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'anomaly.db'}",
        persistence_enabled=False,
        rate_limit_per_minute=0,
        log_level="WARNING",
        reference_dataset_path=tmp_path / "no-such-corpus.csv",
    )
    with TestClient(create_app(settings)) as isolated:
        body = detect(isolated, 9_500).json()
    assert body["status"] == "insufficient_evidence"
    assert body["classification"] is None
    assert body["persisted"] is False
    assert body["model_estimate"] is not None


@pytest.mark.parametrize("cabin", ["Economy", "Business"])
def test_reference_groups_are_cabin_specific(client: TestClient, cabin: str) -> None:
    response = detect(
        client,
        6_000,
        cabin=cabin,
        airline="IndiGo",
        stops="zero",
        duration=2.17,
    )
    assert response.status_code == 200
    baseline = response.json().get("baseline")
    if baseline is not None:
        assert cabin in baseline["reference_group"]
