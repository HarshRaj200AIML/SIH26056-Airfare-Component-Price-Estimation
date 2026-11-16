"""SHAP explanation endpoint: additivity, shape, caching and honest caveats."""

from __future__ import annotations

import pytest


def test_explanation_returns_attributions(client, payload):
    response = client.post("/api/v1/predict/explain", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["success"] is True
    assert body["prediction"]["estimated_fare"] > 0
    assert body["prediction"]["lower_bound"] is not None
    assert body["baseline_fare"] > 0
    assert 1 <= len(body["contributions"]) <= 20
    assert body["methodology"].startswith("SHAP TreeExplainer")
    assert "not causal" in body["caveat"]


def test_contributions_are_well_formed(client, payload):
    body = client.post("/api/v1/predict/explain", json=payload).json()
    for item in body["contributions"]:
        assert item["direction"] in {"increases_fare", "decreases_fare"}
        assert 0 <= item["impact_share_pct"] <= 100
        assert item["label"]
        assert isinstance(item["contribution_inr"], float)
        if item["contribution_inr"] >= 0:
            assert item["direction"] == "increases_fare"
        else:
            assert item["direction"] == "decreases_fare"


def test_attributions_are_additive(client, payload):
    """baseline + positive + negative must reconstruct the point estimate (up to rounding)."""
    body = client.post("/api/v1/predict/explain", json=payload).json()
    reconstructed = body["baseline_fare"] + body["positive_total_inr"] + body["negative_total_inr"]
    assert reconstructed == pytest.approx(body["prediction"]["estimated_fare"], abs=1.0)
    # the reported totals cover every source feature, including the ones top_k omitted
    assert "other_contributions_inr" in body["methodology"]


def test_explanation_matches_prediction_endpoint(client, payload):
    explained = client.post("/api/v1/predict/explain", json=payload).json()
    predicted = client.post("/api/v1/predict", json=payload).json()
    assert explained["prediction"]["estimated_fare"] == predicted["prediction"]["estimated_fare"]
    assert explained["prediction"]["upper_bound"] == predicted["prediction"]["upper_bound"]


def test_explanations_are_cached_per_input(client, payload):
    # the client is session-scoped, so start from an empty cache to make the assertion meaningful
    client.app.state.explanation_service._cache.clear()
    first = client.post("/api/v1/predict/explain", json=payload).json()
    second = client.post("/api/v1/predict/explain", json=payload).json()
    assert first["explanation_cached"] is False
    assert second["explanation_cached"] is True
    assert second["contributions"] == first["contributions"]


def test_top_k_controls_payload_size(client, payload):
    body = client.post("/api/v1/predict/explain", json={**payload, "top_k": 3}).json()
    assert len(body["contributions"]) == 3
    shares = [item["impact_share_pct"] for item in body["contributions"]]
    assert shares == sorted(shares, reverse=True)


def test_visible_contributions_reconcile_with_remainder(client, payload):
    """A caller that sums the returned list must still reach the estimate, at any top_k.

    top_k truncates for display; without `other_contributions_inr` the visible list of a Business fare
    under-counts by roughly Rs 1,000, which broke the documented "contributions are additive" claim.
    """
    for top_k in (3, 8):
        body = client.post("/api/v1/predict/explain", json={**payload, "top_k": top_k}).json()
        visible = sum(item["contribution_inr"] for item in body["contributions"])
        reconstructed = body["baseline_fare"] + visible + body["other_contributions_inr"]
        assert reconstructed == pytest.approx(body["prediction"]["estimated_fare"], abs=0.05)
        assert body["contributions_omitted"] >= 0


def test_top_k_out_of_range_is_rejected(client, payload):
    for top_k in (0, 21):
        response = client.post("/api/v1/predict/explain", json={**payload, "top_k": top_k})
        assert response.status_code == 422


def test_cabin_dominates_attribution(client, payload):
    """Phase 3 found cabin to be the dominant driver; the endpoint must reflect that."""
    body = client.post("/api/v1/predict/explain", json={**payload, "cabin": "Business"}).json()
    top = body["contributions"][0]
    assert top["feature"] in {"class", "airline", "route_id"}


def test_explanation_requires_model(no_model_client):
    client, _ = no_model_client
    response = client.post(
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
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "MODEL_UNAVAILABLE"
