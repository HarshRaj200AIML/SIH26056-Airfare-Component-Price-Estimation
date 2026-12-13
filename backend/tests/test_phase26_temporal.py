"""Phase 26 tests: descriptive statistics, booking windows, service filters and the ten API reads.

The API contract is proven against a synthetic evidence directory, so it does not depend on the
recorded build. A small opt-in block checks the real ``artifacts/phase_26`` evidence when present.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.temporal_intelligence import analytics, buckets
from backend.app.services.temporal_intelligence.stats import describe, margin_label
from backend.app.services.temporal_intelligence_service import (
    TemporalEvidenceUnavailable,
    TemporalIntelligenceService,
)
from backend.tests.conftest import VALID_PAYLOAD, make_settings

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_EVIDENCE = REPO_ROOT / ".github" / "fixtures" / "phase26"


# --------------------------------------------------------------------------- statistics
def test_describe_empty_sample_is_not_invented():
    row = describe([])
    assert row["n"] == 0
    assert row["median"] is None and row["std"] is None
    assert row["insufficient"] is True


def test_describe_reports_quantiles_and_counts_outliers_without_dropping():
    values = [100.0, 110.0, 120.0, 130.0, 140.0, 10_000.0]
    row = describe(values)
    assert row["n"] == 6
    assert row["min"] == 100.0 and row["max"] == 10_000.0
    assert row["p25"] <= row["median"] <= row["p75"] <= row["p90"]
    assert row["iqr"] == round(row["p75"] - row["p25"], 2)
    assert row["outlier_count"] >= 1
    assert row["trimmed_n"] <= row["n"]
    assert row["outlier_count"] + 2 <= row["trimmed_n"] + row["outlier_count"]


def test_describe_flags_thin_samples():
    assert describe([1000.0] * 10)["insufficient"] is True
    assert describe([1000.0] * 40)["insufficient"] is False


def test_margin_label_is_evidence_gated():
    assert margin_label(1000.0, 2000.0, 10) == "insufficient_evidence"
    assert margin_label(1000.0, 2000.0, 100) == "lower_historical_median"
    assert margin_label(2500.0, 2000.0, 100) == "higher_historical_median"
    assert margin_label(2050.0, 2000.0, 100) == "similar_historical_distribution"
    assert margin_label(None, 2000.0, 100) == "insufficient_evidence"


# --------------------------------------------------------------------------- buckets
def test_bucket_edges_cover_the_recorded_range_and_are_inclusive():
    days = np.array([0.0, 1.0, 3.0, 4.0, 7.0, 14.0, 15.0, 21.0, 49.0])
    fares = np.arange(1, len(days) + 1, dtype=float) * 1000
    rows = buckets.bucket_rows(days, fares)
    counts = {row["bucket"]: row["n"] for row in rows if row["n"]}
    assert counts == {"0-3": 3, "4-7": 2, "8-14": 1, "15-21": 2, "46-60": 1}
    assert [row["bucket"] for row in rows] == ["0-3", "4-7", "8-14", "15-21", "22-30",
                                               "31-45", "46-60"]
    assert sum(row["n"] for row in rows) == len(days)
    assert sum(row["share_pct"] for row in rows if row["n"]) == pytest.approx(100.0, abs=0.1)


def test_bucket_rows_keep_an_empty_bucket_visible():
    rows = buckets.bucket_rows(np.array([10.0]), np.array([5000.0]))
    empty = next(row for row in rows if row["bucket"] == "22-30")
    assert empty["n"] == 0 and empty["median"] is None


def test_negative_and_out_of_range_days_are_not_bucketed():
    rows = buckets.bucket_rows(np.array([-5.0, 0.0, 90.0]), np.array([1.0, 2.0, 3.0]))
    assert sum(row["n"] for row in rows) == 1


def test_adjacent_overlap_flags_inside_and_outside_spreads():
    rows = buckets.bucket_rows(
        np.array([1.0] * 10 + [5.0] * 10),
        np.array([100.0] * 5 + [900.0] * 5 + [100.0] * 10),
    )
    pairs = {f"{item['from']}-{item['to']}": item["overlap"]
             for item in buckets.adjacent_overlap(rows) if item["overlap"] is not None}
    assert pairs  # at least one populated adjacent pair is evaluated


# --------------------------------------------------------------------------- analytics
def _frame() -> pd.DataFrame:
    rows = []
    for index in range(60):
        rows.append({
            "price": 3000.0 + index * 100,
            "days_left": [1, 5, 10, 20, 25, 40][index % 6],
            "duration_minutes": 120 + index,
            "total_stops": index % 3,
            "airline": "IndiGo" if index % 2 == 0 else "Vistara",
            "class": "Economy" if index % 3 else "Business",
            "source_city": "Delhi",
            "destination_city": "Mumbai" if index % 2 == 0 else "Bangalore",
            "audit_flag_any_issue": 0,
            "audit_flag_fare_nonpositive": 0,
        })
    return pd.DataFrame(rows)


def test_data_quality_never_deletes_rows():
    quality = analytics.data_quality(_frame(), dataset={"sha256": "x", "bytes": 1, "path": "p"})
    assert quality["rows_total"] == quality["rows_accepted"] + quality["rows_rejected"]
    assert quality["rows_rejected"] == 0
    assert quality["duplicate_itineraries"] >= 0
    assert quality["price"]["nonpositive"] == 0
    assert quality["categorical"]["cabins"] == ["Business", "Economy"]


def test_fare_distribution_covers_every_recorded_dimension():
    payload = analytics.fare_distribution(_frame())
    assert payload["overall"]["n"] == 60
    assert {row["cabin"] for row in payload["by_cabin"]} == {"Business", "Economy"}
    assert {row["airline"] for row in payload["by_airline"]} == {"IndiGo", "Vistara"}
    assert sum(row["n"] for row in payload["by_stops"]) == 60
    assert sum(row["n"] for row in payload["by_duration"]) == 60


def test_booking_window_summary_is_descriptive_only():
    payload = analytics.booking_windows(_frame())
    assert payload["observed_range"] == {"min": 1, "max": 40}
    assert sum(row["n"] for row in payload["buckets"]) == 60
    assert "not the same itinerary" in payload["summary"]["interpretation"]
    assert payload["by_cabin"] and payload["by_airline"]


def test_routes_join_phase25_reliability(tmp_path: Path):
    segments = tmp_path / "segments"
    segments.mkdir(parents=True)
    (segments / "route.json").write_text(json.dumps({"rows": [{
        "group": "Delhi-Mumbai", "n": 1200, "mae": 800.0, "mean_residual": 10.0,
        "coverage_pct": 82.0, "evidence_status": "strong", "reliability_status": "acceptable",
        "reliability_category": "HIGH",
    }]}), encoding="utf-8")
    payload = analytics.routes(_frame(), tmp_path)
    delhi_mumbai = next(row for row in payload["items"] if row["route_id"] == "Delhi-Mumbai")
    assert delhi_mumbai["reliability"]["category"] == "HIGH"
    assert delhi_mumbai["airline_count"] == 1
    bangalore = next(row for row in payload["items"] if row["route_id"] == "Delhi-Bangalore")
    assert bangalore["reliability"] is None


def test_airlines_label_comparisons_within_cabin():
    payload = analytics.airlines(_frame())
    for row in payload["items"]:
        assert row["comparison"] in {
            "lower_historical_median", "higher_historical_median",
            "similar_historical_distribution", "insufficient_evidence", "mixed_by_cabin",
        }
        assert row["routes_served"] >= 1
    assert "never a claim that an airline is cheaper in general" in payload["comparison_note"]


def test_capability_states_the_missing_timestamps():
    limitations = analytics.data_limitations()
    assert limitations["capability"]["code"] == (
        "TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA")
    ids = {item["id"] for item in limitations["items"]}
    assert {"no_timestamps", "days_left_is_a_window", "no_promotion"} <= ids


# --------------------------------------------------------------------------- evidence fixture
def _stats(n: int, median: float) -> dict:
    return {
        "n": n, "mean": median, "median": median, "min": median - 100, "max": median + 100,
        "std": 50.0, "p25": median - 40, "p50": median, "p75": median + 40, "p90": median + 80,
        "iqr": 80.0, "outlier_count": 0, "outlier_pct": 0.0, "trimmed_n": n,
        "trimmed_mean": median, "trimmed_median": median, "insufficient": n < 30,
    }


CAPABILITY = {
    "historical_distribution": "supported",
    "booking_window_analysis": "supported",
    "route_and_airline_comparison": "supported",
    "true_time_series_forecasting": "NOT_SUPPORTED",
    "code": "TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA",
    "reason": "no timestamps",
}


def _bucket(bucket: str, low: int, high: int, n: int, median: float) -> dict:
    return {"bucket": bucket, "label": f"{low}–{high} days before departure",
            "min_days": low, "max_days": high, "share_pct": 10.0, **_stats(n, median)}


def _window_block() -> dict:
    rows = [_bucket("0-3", 0, 3, 10, 9000.0), _bucket("4-7", 4, 7, 12, 8000.0)]
    rows += [_bucket(f"{low}-{high}", low, high, 0, 0) for low, high in
             ((8, 14), (15, 21), (22, 30), (31, 45), (46, 60))]
    return {'buckets': rows, 'curve': rows}


def _evidence(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    routes = [
        {"route_id": "Delhi-Mumbai", "source_city": "Delhi", "destination_city": "Mumbai",
         **_stats(1200, 7000.0), "cabins": [{"cabin": "Economy", "n": 1200}],
         "airlines": [{"airline": "IndiGo", "n": 1200, "share_pct": 100.0}], "airline_count": 1,
         "booking_window": _window_block()["curve"],
         "reliability": {"category": "HIGH", "status": "acceptable", "evidence_status": "strong",
                         "mae": 800.0, "bias": 10.0, "coverage_pct": 82.0, "evaluation_n": 1200}},
        {"route_id": "Hyderabad-Bangalore", "source_city": "Hyderabad",
         "destination_city": "Bangalore", **_stats(12, 21000.0),
         "cabins": [{"cabin": "Business", "n": 12}], "airlines": [], "airline_count": 0,
         "booking_window": [], "reliability": {"category": "LOW", "status": "weak",
                                               "evidence_status": "insufficient", "mae": 15057.34,
                                               "bias": 14906.73, "coverage_pct": 7.76,
                                               "evaluation_n": 12}},
    ]
    files = {
        "overview": {"evidence_version": "phase26-test", "active_model": {"sha256": "abc"},
                     "dataset": {"rows": 2}, "coverage": {"routes": 2},
                     "capability": CAPABILITY, "note": "test"},
        "fare_distribution": {
            "overall": _stats(1200, 7000.0),
            "by_cabin": [{"cabin": "Economy", **_stats(1200, 7000.0)},
                         {"cabin": "Business", **_stats(20, 40000.0)}],
            "by_airline": [{"airline": "IndiGo", **_stats(1200, 7000.0)}],
            "by_route": [{"route": "Delhi-Mumbai", **_stats(1200, 7000.0)}],
            "by_stops": [{"stops": "Non-stop", **_stats(1200, 7000.0)}],
            "by_duration": [{"duration_bucket": "1.5–3 h", **_stats(1200, 7000.0)}],
            "unit": "INR", "note": "test",
        },
        "booking_windows": {
            "buckets": _window_block()["buckets"],
            "adjacent_overlap": [{"from": "0-3", "to": "4-7", "overlap": True}],
            "observed_range": {"min": 1, "max": 49},
            "summary": {"lowest_median_bucket": "4-7", "lowest_median_inr": 8000.0,
                        "highest_median_bucket": "0-3", "highest_median_inr": 9000.0,
                        "span_inr": 1000.0, "span_pct_of_lowest": 12.5,
                        "corpus_median_inr": 7000.0, "interpretation": "descriptive"},
            "by_cabin": [{"cabin": "Economy", **_window_block()}],
            "by_airline": [{"airline": "IndiGo", **_window_block()}],
            "unit": "INR",
        },
        "routes": {"total": 2, "items": routes, "note": "test"},
        "airlines": {
            "total": 1,
            "items": [{"airline": "IndiGo", **_stats(1200, 7000.0), "routes_served": 1,
                       "cabins": [{"cabin": "Economy", **_stats(1200, 7000.0),
                                   "comparison": "similar_historical_distribution"}],
                       "comparison": "similar_historical_distribution",
                       "booking_window": [], "reliability": None}],
            "comparison_note": "test", "reference_median_by_cabin": {"Economy": 7000.0},
        },
        "cabins": {"items": [{"cabin": "Economy", **_stats(1200, 7000.0)}], "note": "test"},
        "forecast_research": {
            "capability": CAPABILITY, "target": "conditional", "why_no_time_series": ["no dates"],
            "protocol": {"fit": "train", "calibration": "validation", "reporting": "test"},
            "experiments": [], "calibration": {"levels": {}},
            "decision": {"promoted": False, "active_model": "Phase 3 Random Forest",
                         "reason": "out of scope"},
        },
        "data_limitations": {"evidence_version": "phase26-test", "capability": CAPABILITY,
                             "items": [{"id": "no_timestamps", "title": "t", "detail": "d"}],
                             "notice": "The dataset has no booking timestamps."},
        "experiments": {"generated_utc": "2026-12-02T00:00:00+00:00", "seed": 26,
                        "sample_rows": 10, "experiments": [
                            {"experiment_id": "p26_hgb_median", "model_name": "HGB",
                             "status": "completed",
                             "status_active_model": "experimental_not_active",
                             "family": "hist_gradient_boosting"}]},
    }
    for name, payload in files.items():
        (root / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")
    return root


@pytest.fixture()
def evidence_dir(tmp_path: Path) -> Path:
    return _evidence(tmp_path / "phase_26")


@pytest.fixture()
def temporal_client(tmp_path: Path, evidence_dir: Path):
    settings = make_settings(tmp_path, phase26_artifacts_dir=evidence_dir)
    with TestClient(create_app(settings)) as client:
        yield client


# --------------------------------------------------------------------------- service
def test_service_raises_when_evidence_is_absent(tmp_path: Path):
    service = TemporalIntelligenceService(tmp_path / "missing")
    with pytest.raises(TemporalEvidenceUnavailable):
        service.overview()


def test_service_redacts_build_machine_paths(evidence_dir: Path):
    overview_path = evidence_dir / "overview.json"
    overview = json.loads(overview_path.read_text(encoding="utf-8"))
    overview["active_model"]["model_path"] = "C:/private/models/model.joblib"
    overview["dataset"]["path"] = "C:/private/data/flights.csv"
    overview_path.write_text(json.dumps(overview), encoding="utf-8")

    for name in ("forecast_research", "experiments"):
        artifact_path = evidence_dir / f"{name}.json"
        payload = json.loads(artifact_path.read_text(encoding="utf-8"))
        payload["experiments"] = [{"artifact": {"path": "C:/private/model.joblib"}}]
        artifact_path.write_text(json.dumps(payload), encoding="utf-8")

    service = TemporalIntelligenceService(evidence_dir)
    assert service.overview()["active_model"]["model_path"] == "[redacted]"
    assert service.overview()["dataset"]["path"] == "[redacted]"
    assert service.forecast_research()["experiments"][0]["artifact"]["path"] == "[redacted]"
    assert service.experiments()["items"][0]["artifact"]["path"] == "[redacted]"


def test_service_paginates_and_sorts_routes(evidence_dir: Path):
    service = TemporalIntelligenceService(evidence_dir)
    page = service.routes(sort="median", order="asc", limit=1, offset=0)
    assert page["total"] == 2 and len(page["items"]) == 1
    assert page["items"][0]["route_id"] == "Delhi-Mumbai"
    assert service.routes(search="hyderabad")["total"] == 1
    weak = service.routes(sort="mae", order="desc")["items"][0]
    assert weak["route_id"] == "Hyderabad-Bangalore"


def test_service_rejects_combined_booking_window_filters(evidence_dir: Path):
    service = TemporalIntelligenceService(evidence_dir)
    with pytest.raises(ValueError):
        service.booking_windows(cabin="Economy", airline="IndiGo")
    with pytest.raises(KeyError):
        service.booking_windows(cabin="Premium")


def test_service_returns_selected_booking_window_dimension(evidence_dir: Path):
    service = TemporalIntelligenceService(evidence_dir)
    payload = service.booking_windows(airline="IndiGo")
    assert payload["applied_filter"] == {"cabin": None, "airline": "IndiGo"}
    assert payload["selected"]["dimension"] == "airline"
    assert payload["buckets"]


def test_service_filters_fare_distribution_cabin(evidence_dir: Path):
    service = TemporalIntelligenceService(evidence_dir)
    payload = service.fare_distribution("business")
    assert payload["overall"]["median"] == 40000.0
    assert payload["applied_filter"] == {"cabin": "Business"}


# --------------------------------------------------------------------------- API
def test_overview_reports_capability(temporal_client):
    response = temporal_client.get("/api/v1/temporal-intelligence/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["capability"]["true_time_series_forecasting"] == "NOT_SUPPORTED"
    assert body["coverage"]["routes"] == 2


def test_fare_distribution_and_cabin_filter(temporal_client):
    assert temporal_client.get(
        "/api/v1/temporal-intelligence/fare-distribution").status_code == 200
    response = temporal_client.get(
        "/api/v1/temporal-intelligence/fare-distribution", params={"cabin": "Economy"})
    assert response.status_code == 200
    assert response.json()["overall"]["n"] == 1200
    assert temporal_client.get(
        "/api/v1/temporal-intelligence/fare-distribution",
        params={"cabin": "First"}).status_code == 404


def test_booking_window_endpoint_filters_and_validation(temporal_client):
    ok = temporal_client.get("/api/v1/temporal-intelligence/booking-windows",
                              params={"cabin": "Economy"})
    assert ok.status_code == 200
    assert len(ok.json()["buckets"]) == 7
    both = temporal_client.get("/api/v1/temporal-intelligence/booking-windows",
                               params={"cabin": "Economy", "airline": "IndiGo"})
    assert both.status_code == 422
    assert temporal_client.get("/api/v1/temporal-intelligence/booking-windows",
                               params={"airline": "Emirates"}).status_code == 404


def test_routes_list_pagination_and_sort_validation(temporal_client):
    response = temporal_client.get("/api/v1/temporal-intelligence/routes",
                                   params={"limit": 1, "offset": 0, "sort": "route",
                                           "order": "asc"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2 and len(body["items"]) == 1
    bad = temporal_client.get("/api/v1/temporal-intelligence/routes", params={"sort": "price"})
    assert bad.status_code == 422
    assert temporal_client.get("/api/v1/temporal-intelligence/routes",
                               params={"limit": 0}).status_code == 422


def test_route_detail_and_unknown_route(temporal_client):
    found = temporal_client.get("/api/v1/temporal-intelligence/routes/Delhi/Mumbai")
    assert found.status_code == 200
    assert found.json()["reliability"]["category"] == "HIGH"
    weak = temporal_client.get(
        "/api/v1/temporal-intelligence/routes/Hyderabad/Bangalore")
    assert weak.status_code == 200
    assert weak.json()["reliability"]["category"] == "LOW"
    assert temporal_client.get(
        "/api/v1/temporal-intelligence/routes/Delhi/Atlantis").status_code == 404
    assert temporal_client.get(
        "/api/v1/temporal-intelligence/routes/Delhi/123").status_code == 422


def test_airlines_cabins_and_sort_validation(temporal_client):
    assert temporal_client.get("/api/v1/temporal-intelligence/airlines").status_code == 200
    assert temporal_client.get("/api/v1/temporal-intelligence/airlines",
                               params={"cabin": "Economy"}).status_code == 200
    assert temporal_client.get("/api/v1/temporal-intelligence/airlines",
                               params={"cabin": "Premium"}).status_code == 404
    assert temporal_client.get("/api/v1/temporal-intelligence/airlines",
                               params={"sort": "name"}).status_code == 422
    assert temporal_client.get("/api/v1/temporal-intelligence/cabins").status_code == 200


def test_research_limitations_and_experiments_are_read_only(temporal_client):
    research = temporal_client.get("/api/v1/temporal-intelligence/forecast-research")
    assert research.status_code == 200
    assert research.json()["decision"]["promoted"] is False
    limitations = temporal_client.get("/api/v1/temporal-intelligence/data-limitations")
    assert limitations.status_code == 200
    assert "booking timestamps" in limitations.json()["notice"]
    experiments = temporal_client.get("/api/v1/temporal-intelligence/experiments")
    assert experiments.status_code == 200
    assert experiments.json()["items"][0]["status_active_model"] == "experimental_not_active"
    assert temporal_client.post(
        "/api/v1/temporal-intelligence/experiments").status_code == 405


def test_missing_evidence_returns_503(tmp_path: Path):
    settings = make_settings(tmp_path, phase26_artifacts_dir=tmp_path / "absent")
    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/temporal-intelligence/overview")
    assert response.status_code == 503


# --------------------------------------------------------------------------- real evidence
@pytest.mark.skipif(not (REAL_EVIDENCE / "overview.json").exists(),
                    reason="Phase 26 evidence not built")
def test_real_evidence_matches_the_recorded_corpus():
    overview = json.loads((REAL_EVIDENCE / "overview.json").read_text(encoding="utf-8"))
    baseline = json.loads((REAL_EVIDENCE / "baseline.json").read_text(encoding="utf-8"))
    assert baseline["model"]["sha256_matches"] is True
    assert baseline["canonical_prediction"]["matches"] is True
    assert overview["dataset"]["rows"] == 300_153
    assert overview["coverage"]["days_left_min"] == 1
    assert overview["coverage"]["days_left_max"] == 49
    assert overview["coverage"]["routes"] == 30
    assert overview["capability"]["code"] == (
        "TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA")
    windows = json.loads((REAL_EVIDENCE / "booking_windows.json").read_text(encoding="utf-8"))
    assert sum(row["n"] for row in windows["buckets"]) == 300_153


@pytest.mark.skipif(not (REAL_EVIDENCE / "overview.json").exists(),
                    reason="Phase 26 evidence not built")
def test_real_evidence_endpoints_load_and_redact_paths(tmp_path: Path):
    settings = make_settings(tmp_path, phase26_artifacts_dir=REAL_EVIDENCE)
    with TestClient(create_app(settings)) as client:
        responses = {
            "overview": client.get("/api/v1/temporal-intelligence/overview"),
            "booking_windows": client.get("/api/v1/temporal-intelligence/booking-windows"),
            "route": client.get("/api/v1/temporal-intelligence/routes/Delhi/Mumbai"),
            "forecast": client.get("/api/v1/temporal-intelligence/forecast-research"),
            "experiments": client.get("/api/v1/temporal-intelligence/experiments"),
        }
    assert {name: response.status_code for name, response in responses.items()} == {
        "overview": 200,
        "booking_windows": 200,
        "route": 200,
        "forecast": 200,
        "experiments": 200,
    }

    def path_values(value):
        if isinstance(value, dict):
            return [
                child if key.lower().endswith("path") else nested
                for key, child in value.items()
                for nested in ([child] if key.lower().endswith("path") else path_values(child))
            ]
        if isinstance(value, list):
            return [nested for child in value for nested in path_values(child)]
        return []

    assert all(
        path == "[redacted]"
        for response in responses.values()
        for path in path_values(response.json())
    )


@pytest.mark.skipif(not (REAL_EVIDENCE / "experiments.json").exists(),
                    reason="Phase 26 experiments not built")
def test_real_experiments_are_isolated_and_never_active():
    payload = json.loads((REAL_EVIDENCE / "experiments.json").read_text(encoding="utf-8"))
    ids = [item["experiment_id"] for item in payload["experiments"]]
    assert "p26_phase3_reference" in ids
    assert "p26_hgb_median" in ids
    for item in payload["experiments"]:
        if item["experiment_id"] == "p26_phase3_reference":
            continue
        assert item["status_active_model"] == "experimental_not_active"
        assert item.get("test", {}).get("n", 0) > 0 or item.get("test_interval")


def test_prediction_endpoint_unchanged_by_phase26(temporal_client):
    response = temporal_client.post("/api/v1/predict", json=VALID_PAYLOAD)
    assert response.status_code == 200
    body = response.json()
    prediction = body["prediction"]
    assert prediction["estimated_fare"] > 0
    assert prediction["lower_bound"] <= prediction["estimated_fare"]
    assert prediction["upper_bound"] >= prediction["estimated_fare"]
