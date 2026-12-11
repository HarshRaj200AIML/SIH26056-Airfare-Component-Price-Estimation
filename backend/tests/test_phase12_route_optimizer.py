"""Phase 12 — route and budget optimizer.

The optimiser must price real routes with the existing model, rank transparently, and never invent a
connecting itinerary. These tests exercise the API surface, not helper functions in isolation.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

BASE = {
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "cabin": "Economy",
    "days_left": 15,
}


def _optimize(client: TestClient, **overrides):
    return client.post("/api/v1/routes/optimize", json={**BASE, **overrides})


def test_supported_route_returns_ranked_candidates(client: TestClient) -> None:
    response = _optimize(client, airlines=["IndiGo"])
    assert response.status_code == 200
    body = response.json()
    assert body["supported"] is True
    assert body["direct_supported"] is True
    assert body["candidates"], "a supported route must produce candidates"
    ranks = [candidate["rank"] for candidate in body["candidates"]]
    assert ranks == list(range(1, len(ranks) + 1))
    assert body["recommended_candidate_id"] == body["candidates"][0]["candidate_id"]
    assert body["model"]["version"] == "phase3-v1.0.0"


def test_direct_candidate_matches_predict_for_the_same_inputs(client: TestClient) -> None:
    body = _optimize(client, airlines=["IndiGo"]).json()
    direct = next(item for item in body["candidates"] if item["kind"] == "direct")
    prediction = client.post(
        "/api/v1/predict",
        json={
            **BASE,
            "airline": "IndiGo",
            "duration": direct["duration_hours"],
            "stops": "zero",
        },
    ).json()
    assert direct["estimated_fare"] == round(prediction["prediction"]["estimated_fare"], 2)
    assert direct["lower_bound"] == round(prediction["prediction"]["lower_bound"], 2)


def test_connecting_candidates_are_labelled_and_never_bookable(client: TestClient) -> None:
    body = _optimize(client, airlines=["IndiGo"]).json()
    connecting = [item for item in body["candidates"] if item["kind"] == "theoretical_connecting"]
    assert connecting, "a hub city exists, so theoretical candidates are expected"
    for candidate in connecting:
        assert candidate["bookable"] is False
        assert candidate["duration_excludes_layover"] is True
        assert candidate["warnings"]
        assert len(candidate["legs"]) == 2


def test_uncertainty_is_propagated_per_candidate(client: TestClient) -> None:
    body = _optimize(client).json()
    for candidate in body["candidates"]:
        assert candidate["interval_width_inr"] == round(
            candidate["upper_bound"] - candidate["lower_bound"], 2
        )
        assert candidate["relative_half_width_pct"] is not None


def test_unknown_city_is_unsupported_not_fabricated(client: TestClient) -> None:
    response = client.post(
        "/api/v1/routes/optimize",
        json={
            "source_city": "Atlantis",
            "destination_city": "Mumbai",
            "cabin": "Economy",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["supported"] is False
    assert body["candidates"] == []
    assert "Atlantis" in body["unsupported_reason"]
    assert body["model"] is None


def test_unknown_airline_is_reported(client: TestClient) -> None:
    body = _optimize(client, airlines=["Air Atlantis"]).json()
    assert body["supported"] is False
    assert "catalog" in body["unsupported_reason"]


def test_same_origin_and_destination_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/routes/optimize",
        json={"source_city": "Delhi", "destination_city": "Delhi", "cabin": "Economy"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_invalid_budget_is_rejected(client: TestClient) -> None:
    assert _optimize(client, budget=-1).status_code == 422
    assert _optimize(client, budget="a lot").status_code == 422


def test_missing_required_field_is_rejected(client: TestClient) -> None:
    response = client.post("/api/v1/routes/optimize", json={"cabin": "Economy"})
    assert response.status_code == 422


def test_budget_exceeded_is_infeasible_and_says_so(client: TestClient) -> None:
    body = _optimize(client, budget=100).json()
    assert body["feasibility"] == "infeasible"
    assert "does not fit" in body["recommendation"] or "fits" in body["recommendation"]
    assert all(item["budget_status"] == "over" for item in body["candidates"])


def test_budget_within_reach_is_feasible(client: TestClient) -> None:
    body = _optimize(client, budget=100_000).json()
    assert body["feasibility"] == "feasible"
    assert all(item["budget_status"] == "within" for item in body["candidates"])
    assert body["candidates"][0]["headroom_inr"] > 0


def test_duration_constraint_penalises_candidates(client: TestClient) -> None:
    body = _optimize(client, max_duration_hours=0.9).json()
    assert body["candidates"]
    violated = [item for item in body["candidates"] if item["within_duration_limit"] is False]
    assert violated, "0.9 h must be exceeded by a real route"
    assert body["candidates"][-1]["within_duration_limit"] is False


def test_airline_preference_is_applied(client: TestClient) -> None:
    body = _optimize(client, airlines=["Vistara"]).json()
    assert {item["airline"] for item in body["candidates"]} == {"Vistara"}
    assert all(item["preferred_airline"] is True for item in body["candidates"])


def test_ranking_components_are_exposed(client: TestClient) -> None:
    body = _optimize(client, budget=5000).json()
    top = body["candidates"][0]
    names = {component["name"] for component in top["ranking_components"]}
    assert {"fare", "uncertainty", "budget", "airline_preference", "duration_constraint"} <= names
    assert abs(sum(component["value"] for component in top["ranking_components"]) - top["score"]) < 0.01
    assert body["ranking_method"]


def test_optimize_persists_the_plan(client: TestClient) -> None:
    body = _optimize(client, airlines=["IndiGo"]).json()
    assert body["persisted"] is True
    assert body["persistence_note"] is None


def test_alternatives_endpoint_is_read_only(client: TestClient) -> None:
    response = client.get(
        "/api/v1/routes/alternatives",
        params={"source_city": "Delhi", "destination_city": "Mumbai", "cabin": "Economy"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["supported"] is True
    assert body["candidates"]
    assert all(item["budget_status"] == "unknown" for item in body["candidates"])


def test_limitations_disclose_connecting_semantics(client: TestClient) -> None:
    body = _optimize(client).json()
    joined = " ".join(body["limitations"]).lower()
    assert "through-ticket" in joined
    assert "layover" in joined
