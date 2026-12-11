"""Phase 15 — emissions intelligence.

The arithmetic is checked against the documented factors, not against a stored fixture: a factor
change must fail these tests so the methodology version cannot silently drift.
"""

from __future__ import annotations

import math

from fastapi.testclient import TestClient

from backend.app.services.eco_service import (
    CABIN_MULTIPLIERS,
    CO2_FACTOR_KG_PER_PKM,
    CO2E_FACTOR_KG_PER_PKM,
    PER_STOP_UPLIFT,
    haversine_km,
    route_distance_km,
)

DELHI = {"lat": 28.6139, "lon": 77.2090}
MUMBAI = {"lat": 19.0760, "lon": 72.8777}


def estimate(client: TestClient, **overrides):
    return client.post(
        "/api/v1/eco/estimate",
        json={"source_city": "Delhi", "destination_city": "Mumbai", **overrides},
    )


def test_distance_is_great_circle_with_documented_uplift() -> None:
    great_circle = haversine_km(DELHI, MUMBAI)
    assert route_distance_km("Delhi", "Mumbai") == round(great_circle * 1.08, 1)
    assert 1_100 < great_circle < 1_300, "sanity: Delhi–Mumbai is about 1,150 km"


def test_estimate_units_and_arithmetic(client: TestClient) -> None:
    body = estimate(client).json()
    distance = body["distance_km"]
    expected_co2 = round(distance * CO2_FACTOR_KG_PER_PKM, 2)
    expected_co2e = round(distance * CO2E_FACTOR_KG_PER_PKM, 2)
    assert body["co2_kg_per_passenger"] == expected_co2
    assert body["co2e_kg_per_passenger"] == expected_co2e
    assert body["co2e_kg_per_passenger"] > body["co2_kg_per_passenger"]
    assert body["co2_kg_total"] == expected_co2
    assert body["methodology_version"] == "eco-2024-v1"


def test_passenger_multiplication(client: TestClient) -> None:
    body = estimate(client, passengers=3).json()
    # Totals are multiplied from the unrounded per-passenger value, so they need not equal
    # round(rounded_per_passenger × 3); both are checked against the arithmetic itself.
    assert body["co2e_kg_total"] == round(
        body["distance_km"] * CO2E_FACTOR_KG_PER_PKM * 3, 2
    )
    assert body["co2_kg_total"] == round(body["distance_km"] * CO2_FACTOR_KG_PER_PKM * 3, 2)
    assert abs(body["co2e_kg_total"] - body["co2e_kg_per_passenger"] * 3) < 0.02


def test_business_cabin_multiplier(client: TestClient) -> None:
    economy = estimate(client, cabin="Economy").json()
    business = estimate(client, cabin="Business").json()
    assert business["cabin_multiplier"] == CABIN_MULTIPLIERS["Business"] == 2.9
    assert business["co2e_kg_per_passenger"] == round(
        business["distance_km"] * CO2E_FACTOR_KG_PER_PKM * 2.9, 2
    )
    assert abs(business["co2e_kg_per_passenger"] - economy["co2e_kg_per_passenger"] * 2.9) < 0.02


def test_stops_uplift_is_documented_and_applied(client: TestClient) -> None:
    direct = estimate(client).json()
    one_stop = estimate(client, stops=2).json()
    factor = 1 + PER_STOP_UPLIFT * 2
    assert one_stop["co2e_kg_per_passenger"] == round(
        direct["distance_km"] * CO2E_FACTOR_KG_PER_PKM * factor, 2
    )
    assert abs(one_stop["co2e_kg_per_passenger"] - direct["co2e_kg_per_passenger"] * factor) < 0.02


def test_intensity_is_grams_per_passenger_km(client: TestClient) -> None:
    body = estimate(client).json()
    expected = round(body["co2e_kg_per_passenger"] * 1000 / body["distance_km"], 2)
    assert body["grams_co2e_per_passenger_km"] == expected
    assert 150 < expected < 400


def test_response_discloses_assumptions_and_co2_vs_co2e(client: TestClient) -> None:
    body = estimate(client).json()
    topics = {item["topic"] for item in body["assumptions"]}
    assert {"Distance", "Aircraft", "Cabin", "Occupancy"} <= topics
    joined = " ".join(body["limitations"]).lower()
    assert "not a measured emission" in joined
    assert "co2e" in joined


def test_unsupported_and_identical_cities(client: TestClient) -> None:
    assert estimate(client, source_city="Atlantis").status_code == 422
    same = client.post(
        "/api/v1/eco/estimate", json={"source_city": "Delhi", "destination_city": "Delhi"}
    )
    assert same.status_code == 422


def test_invalid_inputs(client: TestClient) -> None:
    assert estimate(client, passengers=0).status_code == 422
    assert estimate(client, passengers=99).status_code == 422
    assert estimate(client, stops=9).status_code == 422


def test_methodology_endpoint_matches_estimates(client: TestClient) -> None:
    methodology = client.get("/api/v1/eco/methodology").json()
    body = estimate(client).json()
    assert methodology["methodology_version"] == body["methodology_version"]
    assert methodology["co2_factor_kg_per_pkm"] == body["co2_factor_kg_per_pkm"]
    assert methodology["co2e_factor_kg_per_pkm"] == CO2E_FACTOR_KG_PER_PKM
    assert methodology["formula"]
    assert "CO2" in methodology["co2_vs_co2e"]


def test_compare_ranks_consistently(client: TestClient) -> None:
    body = client.post(
        "/api/v1/eco/compare",
        json={
            "routes": [
                {"source_city": "Delhi", "destination_city": "Mumbai"},
                {"source_city": "Delhi", "destination_city": "Bangalore"},
                {"source_city": "Delhi", "destination_city": "Chennai"},
            ]
        },
    ).json()
    rows = body["rows"]
    assert len(rows) == 3
    assert [row["rank"] for row in rows] == [1, 2, 3]
    emissions = [row["co2e_kg_per_passenger"] for row in rows]
    assert emissions == sorted(emissions)
    assert rows[0]["difference_vs_lowest_kg"] == 0.0
    assert body["lowest"]["destination_city"] == rows[0]["destination_city"]
    assert "not a recommendation to fly" in body["lowest_note"]


def test_compare_rejects_a_single_route(client: TestClient) -> None:
    response = client.post(
        "/api/v1/eco/compare",
        json={"routes": [{"source_city": "Delhi", "destination_city": "Mumbai"}]},
    )
    assert response.status_code == 422


def test_compare_is_consistent_with_estimate(client: TestClient) -> None:
    single = estimate(client).json()
    compared = client.post(
        "/api/v1/eco/compare",
        json={
            "routes": [
                {"source_city": "Delhi", "destination_city": "Mumbai"},
                {"source_city": "Delhi", "destination_city": "Kolkata"},
            ]
        },
    ).json()
    mumbai = next(row for row in compared["rows"] if row["destination_city"] == "Mumbai")
    assert mumbai["co2e_kg_per_passenger"] == single["co2e_kg_per_passenger"]
    assert mumbai["distance_km"] == single["distance_km"]


def test_rounding_is_two_decimals(client: TestClient) -> None:
    body = estimate(client, passengers=4).json()
    for key in ("co2_kg_per_passenger", "co2e_kg_per_passenger", "co2_kg_total", "co2e_kg_total"):
        value = body[key]
        assert math.isclose(round(value, 2), value, abs_tol=1e-9)
