"""Read-only Phase 24 research endpoints.

The API is a view over recorded artifacts, so these tests build a small synthetic evidence directory
and assert exactly what the responses claim: experimental status, no promotion, honest NOT AVAILABLE
reporting and a 503 when the evidence is missing.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.tests.conftest import make_settings

LEADERBOARD = {
    "generated_utc": "2026-12-02T09:00:00+00:00",
    "status_active_model": "experimental_not_active",
    "promotion": "NONE — Phase 3 remains the active model; every artifact here is experimental",
    "active_model_unchanged": {"path": "models/phase3/best_model.joblib", "sha256": "abc123",
                               "bytes": 8153468, "unchanged": True},
    "frozen": {"experiment_id": "p24_frozen_rf_1", "model_label": "Random Forest (max_samples_0.7)",
               "model_family": "random_forest",
               "validation": {"n": 45004, "mae": 2759.5547, "rmse": 5266.6694, "r2": 0.948616},
               "test": {"n": 45033, "mae": 2604.838, "rmse": 4770.0993, "r2": 0.95251}},
    "baseline": {"experiment_id": "p24_baseline_rf", "model_label": "Random Forest (Phase 3 baseline)",
                 "model_family": "random_forest",
                 "validation": {"n": 45004, "mae": 2773.1972},
                 "test": {"n": 45033, "mae": 2613.2787, "rmse": 4739.3159, "r2": 0.953121}},
    "improvement": {"validation_mae_delta_inr": -13.6425, "validation_mae_pct": 0.492,
                    "test_mae_delta_inr": -8.4407, "test_mae_pct": 0.323, "note": "vs baseline re-fit"},
    "optimization": {"method": "deterministic bounded grid (Optuna not installed)",
                     "grid_per_family": {"random_forest": 8}, "max_per_family": 8,
                     "screen_rows": {"train": 60000, "validation": 15000},
                     "finalists_per_family": 2, "ensemble_weight_step": 0.1},
    "optional_libraries": {
        "xgboost": {"available": False, "version": None, "reason": "not installed",
                    "status": "NOT AVAILABLE"},
        "optuna": {"available": False, "version": None, "reason": "not installed",
                   "status": "NOT AVAILABLE"},
    },
    "ranking": [],
    "rank_movement": [
        {"candidate_id": "random_forest_max_samples_0.7", "model_family": "random_forest",
         "screen_rank": 2, "screen_val_mae": 2777.6549, "final_val_mae": 2759.5547, "finalist": True},
    ],
    "hzr_business": {"phase3_reference": {"mae": 10503.19, "bias": 10170.18, "n": 1450}},
    "experiments": [
        {"experiment_id": "p24_baseline_rf", "candidate_id": "baseline_rf_phase3",
         "model_family": "random_forest", "stage": "baseline", "status": "completed",
         "val_mae": 2773.1972, "test_mae": 2613.2787, "fit_seconds": 64.8, "artifact_saved": True},
        {"experiment_id": "p24_frozen_rf_1", "candidate_id": "random_forest_max_samples_0.7",
         "model_family": "random_forest", "stage": "frozen", "status": "completed",
         "val_mae": 2759.5547, "test_mae": 2604.838, "fit_seconds": 88.1, "artifact_saved": True},
        {"experiment_id": "p24_screen_hgb_broken", "candidate_id": "hist_gradient_boosting_base",
         "model_family": "hist_gradient_boosting", "stage": "screen", "status": "failed",
         "val_mae": None, "test_mae": None, "fit_seconds": None, "artifact_saved": False},
    ],
    "artifacts": {"comparison_csv": "artifacts/phase_24/comparison.csv"},
}

COMPARISON_ROWS = [
    {"experiment_id": "p24_baseline_rf", "model_label": "Random Forest (Phase 3 baseline)",
     "model_family": "random_forest", "stage": "baseline", "val_mae": 2773.1972,
     "val_rmse": 5270.3738, "val_r2": 0.948543, "val_mape_pct": 17.1025, "val_bias": -442.7263,
     "test_mae": 2613.2787, "test_rmse": 4739.3159, "test_r2": 0.953121, "test_mape_pct": 17.6457,
     "test_bias": 297.7814, "fit_seconds": 64.8, "inference_ms_per_1000": 5.8,
     "model_bytes": 8153468, "status": "completed"},
    {"experiment_id": "p24_frozen_rf_1", "model_label": "Random Forest (max_samples_0.7)",
     "model_family": "random_forest", "stage": "frozen", "val_mae": 2759.5547,
     "val_rmse": 5266.6694, "val_r2": 0.948616, "val_mape_pct": 17.0686, "val_bias": -442.8969,
     "test_mae": 2604.838, "test_rmse": 4770.0993, "test_r2": 0.95251, "test_mape_pct": 17.6867,
     "test_bias": 333.681, "fit_seconds": 88.1, "inference_ms_per_1000": 6.1,
     "model_bytes": 70000000, "status": "completed"},
]

SEGMENT_ROWS = [
    {"group": "Hyderabad-Bangalore", "n": "1450", "sufficient_sample": "True", "mae": "10944.69",
     "rmse": "13168.7517", "bias": "10622.1404", "mape_pct": "33.6246",
     "p90_abs_error": "17229.4225", "median_actual": "38099.0", "median_predicted": "54344.67"},
    {"group": "Chennai-Kolkata", "n": "42", "sufficient_sample": "False", "mae": "3120.8",
     "rmse": "4890.1", "bias": "-310.2", "mape_pct": "18.9", "p90_abs_error": "7410.6",
     "median_actual": "16420.0", "median_predicted": "16110.0"},
]


def _evidence(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "leaderboard.json").write_text(json.dumps(LEADERBOARD), encoding="utf-8")
    (root / "summary.json").write_text(json.dumps({"completed": 3, "failed": 1}), encoding="utf-8")
    with (root / "comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(COMPARISON_ROWS[0]))
        writer.writeheader()
        writer.writerows(COMPARISON_ROWS)
    segments = root / "segments"
    segments.mkdir(exist_ok=True)
    with (segments / "route.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(SEGMENT_ROWS[0]))
        writer.writeheader()
        writer.writerows(SEGMENT_ROWS)
    return root


@pytest.fixture
def research_client(tmp_path):
    evidence = _evidence(tmp_path / "research")
    settings = make_settings(tmp_path, phase24_artifacts_dir=evidence, persistence_enabled=False)
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def empty_research_client(tmp_path):
    settings = make_settings(
        tmp_path, phase24_artifacts_dir=tmp_path / "missing-research", persistence_enabled=False
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def test_overview_never_claims_promotion(research_client):
    body = research_client.get("/api/v1/model-research/overview").json()

    assert body["success"] is True
    assert body["source"] == "phase_24"
    assert body["status_active_model"] == "experimental_not_active"
    assert "NONE" in body["promotion"]
    assert body["active_model_unchanged"]["unchanged"] is True
    assert body["frozen"]["experiment_id"] == "p24_frozen_rf_1"
    assert body["baseline"]["experiment_id"] == "p24_baseline_rf"
    assert body["improvement"]["test_mae_delta_inr"] == pytest.approx(-8.4407)
    assert body["experiments_completed"] == 3
    assert body["experiments_failed"] == 1


def test_optional_libraries_are_reported_as_not_available(research_client):
    body = research_client.get("/api/v1/model-research/overview").json()

    for name in ("xgboost", "optuna"):
        assert body["optional_libraries"][name]["available"] is False
        assert body["optional_libraries"][name]["status"] == "NOT AVAILABLE"
        assert "installed" in body["optional_libraries"][name]["reason"]


def test_experiments_filter_by_stage_and_status(research_client):
    all_rows = research_client.get("/api/v1/model-research/experiments").json()
    assert all_rows["total"] == 3
    assert {item["stage"] for item in all_rows["items"]} == {"baseline", "frozen", "screen"}

    screens = research_client.get(
        "/api/v1/model-research/experiments", params={"stage": "screen"}
    ).json()
    assert screens["total"] == 1
    assert screens["items"][0]["status"] == "failed"
    assert screens["items"][0]["val_mae"] is None

    completed = research_client.get(
        "/api/v1/model-research/experiments", params={"status": "completed"}
    ).json()
    assert completed["total"] == 2


def test_experiment_detail_includes_rank_movement(research_client):
    body = research_client.get("/api/v1/model-research/experiments/p24_frozen_rf_1").json()

    assert body["item"]["stage"] == "frozen"
    assert body["comparison_row"]["val_mae"] == pytest.approx(2759.5547)
    assert body["rank_movement"]["screen_rank"] == 2


def test_unknown_experiment_is_404(research_client):
    response = research_client.get("/api/v1/model-research/experiments/nope")

    assert response.status_code == 404


def test_comparison_exposes_recorded_rows_and_rule(research_client):
    body = research_client.get("/api/v1/model-research/comparison").json()

    assert body["count"] == 2
    assert "validation MAE" in body["ranking_rule"]
    assert body["rows"][1]["test_mae"] == pytest.approx(2604.838)

    frozen_only = research_client.get(
        "/api/v1/model-research/comparison", params={"stage": "frozen"}
    ).json()
    assert frozen_only["count"] == 1


def test_unevaluated_test_metrics_are_null_not_empty_string(research_client):
    """Regression: an empty CSV cell used to leak through as "" instead of null."""
    rows = research_client.get("/api/v1/model-research/comparison").json()["rows"]

    baseline = next(row for row in rows if row["stage"] == "baseline")
    assert baseline["test_mae"] == pytest.approx(2613.2787)
    assert all(row["test_mae"] is None for row in rows if row["stage"] != "frozen" and row is not baseline)


def test_segments_flag_small_samples(research_client):
    body = research_client.get("/api/v1/model-research/segments", params={"dimension": "route"}).json()

    assert body["dimension"] == "route"
    assert body["count"] == 2
    assert body["available_dimensions"] == ["route"]
    small = next(item for item in body["items"] if item["group"] == "Chennai-Kolkata")
    assert small["sufficient_sample"] is False
    assert small["n"] == 42
    # booleans are real booleans in the payload, not "True"/"False" strings
    assert isinstance(small["sufficient_sample"], bool)
    big = next(item for item in body["items"] if item["group"] == "Hyderabad-Bangalore")
    assert big["sufficient_sample"] is True


def test_unsupported_segment_dimension_is_422(research_client):
    response = research_client.get(
        "/api/v1/model-research/segments", params={"dimension": "weekday"}
    )

    assert response.status_code == 422


def test_leaderboard_carries_the_weak_segment(research_client):
    body = research_client.get("/api/v1/model-research/leaderboard").json()

    assert body["hzr_business"]["phase3_reference"]["n"] == 1450
    assert body["rank_movement"][0]["finalist"] is True
    assert body["artifacts"]["comparison_csv"].endswith("comparison.csv")


def test_missing_evidence_answers_503(empty_research_client):
    for path in ("/overview", "/leaderboard", "/comparison", "/segments"):
        response = empty_research_client.get(f"/api/v1/model-research{path}")
        assert response.status_code == 503, path
        assert response.json()["error"]["code"] == "RESEARCH_DATA_UNAVAILABLE"


def test_recorded_phase24_artifacts_are_served_when_present(client):
    """Against the real study output (skipped when the study has not been run here)."""
    from backend.app.ml.experiments.phase24.config import ARTIFACTS_ROOT

    if not (ARTIFACTS_ROOT / "leaderboard.json").exists():
        pytest.skip("Phase 24 study artifacts are not present in this checkout")

    body = client.get("/api/v1/model-research/overview").json()
    assert body["success"] is True
    assert body["status_active_model"] == "experimental_not_active"
    assert body["frozen"]["experiment_id"]
    assert body["comparison_available"] is True
