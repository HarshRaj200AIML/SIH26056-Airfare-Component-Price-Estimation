"""Catalog endpoints are driven by the model schema, so these counts must match Phase 3."""

from __future__ import annotations


def test_airlines_match_phase3_schema(client):
    body = client.get("/api/v1/airlines").json()
    assert body["count"] == 6
    assert body["airlines"] == sorted(body["airlines"])
    assert "IndiGo" in body["airlines"]
    assert "Air India" in body["airlines"]


def test_routes_match_phase3_schema(client):
    body = client.get("/api/v1/routes").json()
    assert body["count"] == 30
    route_ids = {item["route_id"] for item in body["routes"]}
    assert "Delhi-Mumbai" in route_ids
    assert "Mumbai-Delhi" in route_ids  # directional: the reverse is its own route
    assert all(item["source_city"] != item["destination_city"] for item in body["routes"])


def test_routes_filter_by_source(client):
    body = client.get("/api/v1/routes", params={"source_city": "Delhi"}).json()
    assert body["count"] == 5
    assert {item["source_city"] for item in body["routes"]} == {"Delhi"}


def test_routes_filter_by_destination(client):
    body = client.get("/api/v1/routes", params={"destination_city": "mumbai"}).json()
    assert body["count"] == 5
    assert {item["destination_city"] for item in body["routes"]} == {"Mumbai"}


def test_routes_filter_by_both(client):
    body = client.get(
        "/api/v1/routes", params={"source_city": "Delhi", "destination_city": "Mumbai"}
    ).json()
    assert body["count"] == 1
    assert body["routes"][0]["route_id"] == "Delhi-Mumbai"


def test_routes_filter_can_be_empty(client):
    body = client.get(
        "/api/v1/routes", params={"source_city": "Delhi", "destination_city": "Delhi"}
    ).json()
    assert body["count"] == 0
    assert body["routes"] == []


def test_cabins_carry_their_interval_widths(client):
    body = client.get("/api/v1/cabins").json()
    assert body["count"] == 2
    by_name = {item["cabin"]: item for item in body["cabins"]}
    assert set(by_name) == {"Economy", "Business"}
    assert by_name["Economy"]["interval_half_width_inr"] == 1871.15
    assert by_name["Business"]["interval_half_width_inr"] == 9971.65
    assert by_name["Economy"]["measured_coverage_pct"] == 83.42
    assert by_name["Business"]["measured_coverage_pct"] == 78.39


def test_stops_match_inference_contract(client):
    body = client.get("/api/v1/stops").json()
    assert body["count"] == 3
    assert body["stops"] == ["zero", "one", "two_or_more"]
    assert "inference contract" in body["note"]


def test_catalog_requires_model(no_model_client):
    client, _ = no_model_client
    for path in ("/api/v1/airlines", "/api/v1/routes", "/api/v1/cabins", "/api/v1/stops"):
        response = client.get(path)
        assert response.status_code == 503, path
        assert response.json()["error"]["code"] == "MODEL_UNAVAILABLE"
