"""Phase 25 API contract tests.

A synthetic evidence directory proves the contract without depending on the recorded build, and a
second, opt-in test set checks the values against the real ``artifacts/phase_25`` evidence. The
prediction endpoint must keep every Phase 1–24 field and only add ``reliability``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.tests.conftest import VALID_PAYLOAD, make_settings

EVIDENCE_VERSION = "phase25-test"

SEGMENT_TEMPLATE = {
    "mae": 700.0, "rmse": 900.0, "median_abs_error": 500.0, "p90_abs_error": 1500.0,
    "mean_residual": 100.0, "median_residual": 90.0, "underprediction_pct": 40.0,
    "overprediction_pct": 60.0, "coverage_pct": 84.0, "mean_interval_width": 3742.0,
    "bias_ratio": 0.14, "evidence_status": "strong", "reliability_status": "acceptable",
    "reliability_category": "HIGH",
}


def _rows(*groups: tuple[str, int]) -> list[dict]:
    return [{"group": group, "n": n, **SEGMENT_TEMPLATE} for group, n in groups]


def _evidence(root: Path, calibration_dir: Path) -> tuple[Path, Path]:
    root.mkdir(parents=True, exist_ok=True)
    segments = root / "segments"
    segments.mkdir(exist_ok=True)
    dims = {
        "source": _rows(("Delhi", 1500)),
        "destination": _rows(("Mumbai", 1500)),
        "route": _rows(("Delhi-Mumbai", 1200), ("Chennai-Kolkata", 10)),
        "airline": _rows(("IndiGo", 1500)),
        "cabin": _rows(("Economy", 1500), ("Business", 400)),
        "route_airline": _rows(("Delhi-Mumbai|IndiGo", 1200)),
        "route_cabin": _rows(("Delhi-Mumbai|Economy", 1200)),
        "route_airline_cabin": _rows(("Delhi-Mumbai|IndiGo|Economy", 1200)),
    }
    for dimension, rows in dims.items():
        (segments / f"{dimension}.json").write_text(json.dumps({
            "dimension": dimension, "evaluation_split": "test", "min_observations": 30,
            "interval_level": "0.80", "rows": rows,
        }), encoding="utf-8")

    (root / "overview.json").write_text(json.dumps({
        "evidence_version": EVIDENCE_VERSION,
        "generated_utc": "2026-12-03T00:00:00+00:00",
        "status_active_model": "active_model_unchanged",
        "active_model": {"path": "models/phase3/best_model.joblib", "sha256": "abc", "bytes": 1,
                         "version": "phase3-v1.0.0", "display_name": "Random Forest"},
        "dataset": {"sha256": "dataset"},
        "schema_fingerprint": "schema",
        "split_counts": {"train": 1, "validation": 1, "test": 1},
        "evaluation": {"evaluation_split": "test", "n": 1200, "mae": 2600.0, "rmse": 4700.0,
                       "median_abs_error": 1200.0, "p90_abs_error": 6000.0,
                       "mean_residual": 50.0, "coverage_pct": 83.0,
                       "mean_interval_width": 3700.0},
        "validation": {"n": 1200, "mae": 2700.0},
        "routes": {"total": 2, "supported": 1, "insufficient": 1, "limited": 0, "weak": 0,
                   "weak_routes": []},
        "airlines": {"total": 1},
        "cabins": [{"cabin": "Economy", "n": 1500, "mae": 700.0, "coverage_pct": 84.0,
                    "half_width_inr": 1871.09}],
        "segments": {"dimensions": list(dims), "counts": {k: len(v) for k, v in dims.items()},
                     "min_observations": 30, "evidence_buckets": {}},
        "calibration": {"available": True, "method": "split conformal", "levels": ["0.80"],
                        "default_level": "0.80", "by_cabin": {}, "overall": {},
                        "phase3_delta": {}},
        "ood": {"profile_version": EVIDENCE_VERSION, "known_airlines": 1, "known_routes": 1,
                "known_route_airline_pairs": 1, "rare_route_airline_pairs": 0,
                "unseen_route_airline_pairs": 0, "numeric_bands": {}},
        "note": "Categories describe historical evidence, not probabilities.",
    }), encoding="utf-8")

    (root / "ood_profile.json").write_text(json.dumps({
        "evidence_version": EVIDENCE_VERSION,
        "categories": {"airline": ["IndiGo"], "source_city": ["Delhi"],
                       "destination_city": ["Mumbai", "Kolkata", "Chennai"],
                       "cabin": ["Economy", "Business"],
                       "route": ["Delhi-Mumbai", "Chennai-Kolkata"]},
        "counts": {"route_airline": {"IndiGo|Delhi-Mumbai": 1200},
                   "airline": {"IndiGo": 1200}, "route": {"Delhi-Mumbai": 1200}},
        "numeric": {"duration_minutes": {"min": 50, "max": 300, "p01": 60, "p50": 130,
                                         "p99": 300, "iqr": 40, "n": 1200},
                    "days_left": {"min": 1, "max": 49, "p01": 2, "p50": 26, "p99": 48,
                                  "iqr": 20, "n": 1200}},
        "thresholds": {"rare_combination_min_rows": 30,
                       "numeric_band_percentiles": [0.01, 0.99], "high_severity_iqr": 3.0},
        "n_training_rows": 1200,
    }), encoding="utf-8")

    calibration_dir.mkdir(parents=True, exist_ok=True)
    level = {"0.80": {"half_width_inr": 1871.09, "attainable": True,
                      "coverage": {"n": 100, "coverage_pct": 83.42,
                                   "mean_width_inr": 3742.18}}}
    (calibration_dir / "conformal_v1.json").write_text(json.dumps({
        "method": "split conformal, absolute residuals, Mondrian by cabin",
        "calibration_split": "validation", "evaluation_split": "test",
        "default_level": "0.80",
        "study": {"levels": ["0.80", "0.90", "0.95"],
                  "overall": levels_from(level),
                  "by_cabin": {"Economy": {"n_calibration": 100, "levels": level}}},
        "phase3_reference": {"half_width_by_cabin": {"Economy": 1871.15}},
        "phase3_vs_phase25": {"Economy": {"phase3_half_width_inr": 1871.15,
                                          "phase25_half_width_inr": 1871.09,
                                          "delta_inr": -0.06}},
        "caveat": "intervals express model error, not a guaranteed fare range",
    }), encoding="utf-8")
    return root, calibration_dir


def levels_from(level: dict) -> dict:
    return {label: {"half_width_inr": entry["half_width_inr"],
                    "attainable": entry["attainable"],
                    "coverage": entry["coverage"]}
            for label, entry in level.items()}


@pytest.fixture
def reliability_client(tmp_path):
    artifacts, calibration = _evidence(tmp_path / "phase25", tmp_path / "calibration")
    settings = make_settings(
        tmp_path, phase25_artifacts_dir=artifacts, phase25_calibration_dir=calibration,
        persistence_enabled=False,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def empty_reliability_client(tmp_path):
    settings = make_settings(
        tmp_path,
        phase25_artifacts_dir=tmp_path / "missing-phase25",
        phase25_calibration_dir=tmp_path / "missing-calibration",
        persistence_enabled=False,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


# ------------------------------------------------------------------ dashboard endpoints
def test_overview_reports_coverage_and_calibration(reliability_client):
    body = reliability_client.get("/api/v1/reliability/overview").json()

    assert body["success"] is True
    assert body["evidence_version"] == EVIDENCE_VERSION
    assert body["status_active_model"] == "active_model_unchanged"
    assert body["routes"]["total"] == 2
    assert body["evaluation"]["mae"] == pytest.approx(2600.0)
    assert body["calibration"]["available"] is True
    assert "probabilit" in body["note"]


def test_routes_are_sorted_paginated_and_searchable(reliability_client):
    body = reliability_client.get("/api/v1/reliability/routes", params={
        "sort": "mae", "order": "desc", "limit": 1, "offset": 0}).json()
    assert body["total"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["route_id"] == "Delhi-Mumbai"
    assert body["items"][0]["source_city"] == "Delhi"

    searched = reliability_client.get("/api/v1/reliability/routes", params={
        "search": "chennai"}).json()
    assert searched["total"] == 1
    assert searched["items"][0]["n"] == 10
    assert searched["items"][0]["evidence_status"] == "strong"  # copied, not recomputed

    bad = reliability_client.get("/api/v1/reliability/routes", params={"sort": "price"})
    assert bad.status_code == 422


def test_route_detail_includes_cabin_breakdown_and_unknown_route_is_404(reliability_client):
    body = reliability_client.get("/api/v1/reliability/routes/Delhi/Mumbai").json()
    assert body["route_id"] == "Delhi-Mumbai"
    assert body["overall"]["n"] == 1200
    assert body["by_cabin"][0]["group"] == "Delhi-Mumbai|Economy"
    assert body["by_cabin"][0]["half_width_inr"] == pytest.approx(1871.09)
    assert body["calibration"]["available"] is True

    missing = reliability_client.get("/api/v1/reliability/routes/Nowhere/Atlantis")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"


def test_route_detail_warns_about_a_weak_route(reliability_client, tmp_path):
    # A weak route row is served with its warning rather than hidden.
    path = tmp_path / "phase25" / "segments" / "route.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["rows"][0].update({"reliability_status": "weak", "mean_residual": 10170.18,
                               "mae": 10503.19})
    path.write_text(json.dumps(payload), encoding="utf-8")
    body = reliability_client.get("/api/v1/reliability/routes/Delhi/Mumbai").json()
    assert any("weak segment" in warning for warning in body["warnings"])
    assert any("systematically over-predicts" in warning for warning in body["warnings"])


def test_segments_endpoint_validates_the_dimension(reliability_client):
    body = reliability_client.get("/api/v1/reliability/segments", params={
        "dimension": "route_airline_cabin", "limit": 5}).json()
    assert body["dimension"] == "route_airline_cabin"
    assert body["total"] == 1
    assert set(body["available_dimensions"]) == {
        "source", "destination", "route", "airline", "cabin",
        "route_airline", "route_cabin", "route_airline_cabin"}

    assert reliability_client.get(
        "/api/v1/reliability/segments", params={"dimension": "nonsense"}).status_code == 422


def test_calibration_endpoint_reports_levels_and_phase3_comparison(reliability_client):
    body = reliability_client.get("/api/v1/reliability/calibration").json()
    assert body["available"] is True
    assert body["calibration_split"] == "validation"
    assert body["evaluation_split"] == "test"
    economy = next(item for item in body["by_cabin"] if item["cabin"] == "Economy")
    assert economy["levels"][0]["half_width_inr"] == pytest.approx(1871.09)
    assert economy["levels"][0]["coverage_pct"] == pytest.approx(83.42)
    assert body["phase3_comparison"]["Economy"]["delta_inr"] == pytest.approx(-0.06)


def test_ood_status_exposes_the_training_profile(reliability_client):
    body = reliability_client.get("/api/v1/reliability/ood-status").json()
    assert body["available"] is True
    assert body["known_airlines"] == 1
    assert body["known_routes"] == 2
    assert "duration_minutes" in body["numeric_bands"]
    assert "not fare anomaly detection" in body["note"]


def test_airlines_and_cabins(reliability_client):
    airlines = reliability_client.get("/api/v1/reliability/airlines").json()
    cabins = reliability_client.get("/api/v1/reliability/cabins").json()
    assert airlines["items"][0]["group"] == "IndiGo"
    assert cabins["items"][0]["half_width_inr"] == pytest.approx(1871.09)


def test_missing_evidence_is_503_not_an_invented_table(empty_reliability_client):
    response = empty_reliability_client.get("/api/v1/reliability/overview")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "RELIABILITY_DATA_UNAVAILABLE"


def test_calibration_unavailable_is_reported_honestly(reliability_client, tmp_path):
    for path in (tmp_path / "calibration").glob("*.json"):
        path.unlink()
    body = reliability_client.get("/api/v1/reliability/calibration").json()
    assert body["available"] is False
    assert body["by_cabin"] == []


# ------------------------------------------------------------------ prediction integration
def test_prediction_is_unchanged_and_gains_a_reliability_block(reliability_client):
    response = reliability_client.post("/api/v1/predict", json=VALID_PAYLOAD)
    assert response.status_code == 200
    body = response.json()

    # Phase 1–24 contract: every original field is still present.
    for field in ("success", "request_id", "prediction", "model", "resolved_inputs", "warnings",
                  "disclaimer", "persisted", "created_at", "message"):
        assert field in body
    assert body["prediction"]["estimated_fare"] == pytest.approx(3390.58, abs=0.01)

    block = body["reliability"]
    assert block is not None
    assert block["reliability_category"] == "HIGH"
    assert block["confidence_is_probability"] is False
    assert block["calibration_status"] == "validated"
    assert block["prediction_interval"]["level"] == pytest.approx(0.80)
    # Phase 25.1: the reliability block reports the interval the predictor serves, verbatim.
    assert block["prediction_interval"]["lower"] == pytest.approx(
        body["prediction"]["lower_bound"], abs=1e-6)
    assert block["prediction_interval"]["upper"] == pytest.approx(
        body["prediction"]["upper_bound"], abs=1e-6)
    assert block["prediction_interval"]["source"] == "served-phase3-conformal"
    assert block["segment"]["level"] == "route_airline_cabin"
    assert block["fallback"]["outcome"] == "PREDICTION_AVAILABLE"
    assert block["ood"]["is_ood"] is False


def test_prediction_warns_when_the_route_has_little_evidence(reliability_client):
    payload = {**VALID_PAYLOAD, "destination_city": "Kolkata"}
    body = reliability_client.post("/api/v1/predict", json=payload).json()
    block = body["reliability"]
    # No route_airline_cabin / route_cabin evidence for Kolkata: the assessment falls back.
    assert block["reliability_category"] in {"INSUFFICIENT_EVIDENCE", "MODERATE", "HIGH"}
    if block["reliability_category"] == "INSUFFICIENT_EVIDENCE":
        assert block["fallback"]["outcome"] == "INSUFFICIENT_ROUTE_EVIDENCE"
        assert block["fallback"]["serves_prediction"] is True


def test_prediction_works_when_phase25_evidence_is_absent(empty_reliability_client):
    response = empty_reliability_client.post("/api/v1/predict", json=VALID_PAYLOAD)
    assert response.status_code == 200
    body = response.json()
    assert body["prediction"]["estimated_fare"] == pytest.approx(3390.58, abs=0.01)
    assert body["reliability"] is None


def test_assessment_is_deterministic(reliability_client):
    first = reliability_client.post("/api/v1/predict", json=VALID_PAYLOAD).json()["reliability"]
    second = reliability_client.post("/api/v1/predict", json=VALID_PAYLOAD).json()["reliability"]
    assert first == second


# ------------------------------------------------------------------ recorded evidence
REAL_EVIDENCE = Path("artifacts/phase_25")


@pytest.fixture(scope="module")
def real_client(tmp_path_factory):
    if not (REAL_EVIDENCE / "overview.json").exists():
        pytest.skip("Phase 25 evidence has not been built in this checkout")
    tmp_path = tmp_path_factory.mktemp("phase25-real")
    settings = make_settings(tmp_path, persistence_enabled=False)
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def test_recorded_routes_match_the_build(real_client):
    body = real_client.get("/api/v1/reliability/routes", params={"limit": 200}).json()
    assert body["total"] == 30
    hyderabad = next(item for item in body["items"]
                     if item["route_id"] == "Hyderabad-Bangalore")
    assert hyderabad["n"] == 1450
    assert hyderabad["mae"] == pytest.approx(10503.1901, abs=0.01)
    assert hyderabad["mean_residual"] == pytest.approx(10170.1763, abs=0.01)
    assert hyderabad["reliability_status"] == "weak"


def test_recorded_hb_business_is_disclosed(real_client):
    detail = real_client.get("/api/v1/reliability/routes/Hyderabad/Bangalore").json()
    business = next(item for item in detail["by_cabin"]
                    if item["group"] == "Hyderabad-Bangalore|Business")
    assert business["n"] == 979
    assert business["overprediction_pct"] > 90
    assert business["coverage_pct"] < 20

    prediction = real_client.post("/api/v1/predict", json={
        **VALID_PAYLOAD, "source_city": "Hyderabad", "destination_city": "Bangalore",
        "duration": 1.4, "cabin": "Business",
    }).json()["reliability"]
    assert prediction["reliability_category"] == "LOW"
    assert prediction["fallback"]["serves_prediction"] is True


def test_recorded_calibration_has_three_levels_and_reproduces_phase3(real_client):
    body = real_client.get("/api/v1/reliability/calibration").json()
    assert body["available"] is True
    assert [level["nominal"] for level in body["overall"]] == [0.80, 0.90, 0.95]
    widths = {level["nominal"]: level["half_width_inr"] for level in body["overall"]}
    assert widths[0.80] < widths[0.90] < widths[0.95]
    economy = next(item for item in body["by_cabin"] if item["cabin"] == "Economy")
    assert economy["levels"][0]["half_width_inr"] == pytest.approx(1871.09, abs=0.5)
    assert body["phase3_comparison"]["Economy"]["delta_inr"] == pytest.approx(-0.06, abs=0.1)


def test_recorded_overview_never_claims_a_probability(real_client):
    body = real_client.get("/api/v1/reliability/overview").json()
    assert body["routes"]["total"] == 30
    assert body["evidence_version"].startswith("phase25-")
    assert body["calibration"]["available"] is True
    assert "probabilit" in body["note"]
    assert body["active_model"]["sha256"].startswith("da384bc6")
