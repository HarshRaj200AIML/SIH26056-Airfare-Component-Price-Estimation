"""Phase 21 read-only model-evaluation dashboard tests.

The tests use the real Phase 20 evidence and the real FastAPI app. They assert that the dashboard
copies recorded metrics, never loads a candidate model, and fails closed when the evidence is absent.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import joblib
import pytest

from backend.app.core.config import REPO_ROOT
from backend.app.services.model_evaluation_service import ModelEvaluationService

ARTIFACTS = REPO_ROOT / "artifacts" / "phase_20"
PREFIX = "/api/v1/model-evaluation"


def _comparison() -> dict[str, dict[str, str]]:
    with (ARTIFACTS / "model_comparison.csv").open(newline="", encoding="utf-8") as handle:
        return {row["model"]: row for row in csv.DictReader(handle)}


def test_overview_endpoint_reports_active_and_best_candidate(client):
    response = client.get(f"{PREFIX}/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["active_model"]["key"] == "original_random_forest"
    assert body["active_model"]["approved"] is True
    assert body["best_test_candidate"]["key"] == "hist_gradient_boosting"
    assert body["best_test_candidate"]["approved"] is False
    assert body["evaluated_model_count"] == 5
    assert body["experimental_candidate_count"] == 4
    assert body["active_statement"] == "Original Random Forest is the currently active model."


def test_models_endpoint_returns_all_five_with_statuses(client):
    response = client.get(f"{PREFIX}/models")
    assert response.status_code == 200
    models = response.json()["models"]
    assert len(models) == 5
    assert {model["key"] for model in models} == {
        "original_random_forest",
        "rf_tuned",
        "extra_trees",
        "gradient_boosting",
        "hist_gradient_boosting",
    }
    assert [model["key"] for model in models if model["approved"]] == ["original_random_forest"]
    assert all(model["status"] == "experimental" for model in models if not model["approved"])


def test_metrics_match_phase20_source_evidence(client):
    source = _comparison()
    response = client.get(f"{PREFIX}/comparison")
    assert response.status_code == 200
    for model in response.json()["models"]:
        row = source[model["key"]]
        assert model["cv_mae"] == pytest.approx(float(row["cv_mae"]))
        assert model["validation_mae"] == pytest.approx(float(row["validation_mae"]))
        assert model["test_mae"] == pytest.approx(float(row["test_mae"]))
        assert model["test_rmse"] == pytest.approx(float(row["test_rmse"]))
        assert model["test_r2"] == pytest.approx(float(row["test_r2"]))


def test_route_endpoint_uses_recorded_segments(client):
    response = client.get(f"{PREFIX}/routes", params={"limit": 100})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 30
    assert len(body["items"]) == 30
    weak = next(row for row in body["items"] if row["level"] == "Hyderabad-Bangalore")
    assert weak["is_documented_weak_segment"] is True
    assert weak["n"] > 0
    assert any(row["better"] in {"original", "candidate", "tie"} for row in body["items"])


def test_airline_endpoint_uses_recorded_segments(client):
    response = client.get(f"{PREFIX}/airlines", params={"limit": 100})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert all(row["n"] > 0 for row in body["items"])
    assert all("candidate_mae" in row and "baseline_mae" in row for row in body["items"])


def test_cabin_endpoint_exposes_economy_regression(client):
    response = client.get(f"{PREFIX}/cabins")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["economy_regression_pct"] == pytest.approx(4.6898, abs=0.001)
    economy = next(row for row in body["items"] if row["level"] == "Economy")
    assert economy["better"] == "original"
    assert economy["candidate_mae"] > economy["baseline_mae"]


def test_residual_endpoint_is_honest_about_missing_raw_rows(client):
    response = client.get(f"{PREFIX}/residuals")
    assert response.status_code == 200
    body = response.json()
    assert body["test_rows"] == 45033
    assert body["histogram_available"] is False
    assert body["actual_vs_predicted_available"] is False
    assert body["histogram_reason"]
    assert len(body["percentiles"]) == 5
    assert len(body["error_by_actual_price_decile"]) == 50


def test_experiment_history_is_recorded_not_live(client):
    response = client.get(f"{PREFIX}/experiments")
    assert response.status_code == 200
    body = response.json()
    assert len(body["experiments"]) == 5
    assert "not live training history" in body["note"]
    assert body["experiments"][0]["status"] == "active"
    assert all(experiment["status"] != "active" for experiment in body["experiments"][1:])


def test_limitations_endpoint_exposes_dataset_fingerprint(client):
    response = client.get(f"{PREFIX}/limitations")
    assert response.status_code == 200
    body = response.json()
    assert body["dataset"]["rows"] == 300153
    assert body["dataset"]["test_rows"] == 45033
    assert len(body["dataset"]["fingerprint"]) == 64
    assert len(body["limitations"]) >= 5


def test_routes_pagination_is_bounded_and_reports_offsets(client):
    first = client.get(f"{PREFIX}/routes", params={"limit": 5, "offset": 0}).json()
    second = client.get(f"{PREFIX}/routes", params={"limit": 5, "offset": 5}).json()
    assert first["total"] == second["total"] == 30
    assert len(first["items"]) == 5
    assert first["items"][0]["level"] != second["items"][0]["level"]


def test_routes_sorting_is_applied(client):
    body = client.get(
        f"{PREFIX}/routes", params={"limit": 100, "sort": "baseline_mae", "order": "asc"}
    ).json()
    values = [row["baseline_mae"] for row in body["items"]]
    assert values == sorted(values)


def test_routes_search_filter_is_applied(client):
    body = client.get(f"{PREFIX}/routes", params={"search": "Delhi", "limit": 100}).json()
    assert body["total"] > 0
    assert all("delhi" in row["level"].lower() for row in body["items"])


def test_invalid_query_parameters_are_rejected(client):
    assert client.get(f"{PREFIX}/routes", params={"limit": 0}).status_code == 422
    assert client.get(f"{PREFIX}/routes", params={"limit": 101}).status_code == 422
    assert client.get(f"{PREFIX}/routes", params={"sort": "bogus"}).status_code == 422
    assert client.get(f"{PREFIX}/routes", params={"order": "sideways"}).status_code == 422
    assert client.get(f"{PREFIX}/routes", params={"candidate": "original_random_forest"}).status_code == 422


def test_dashboard_is_public_read_only_and_does_not_require_history_key(rate_limited_client):
    # Like /model-info, the evaluation evidence is aggregate and contains no user data. The history
    # API key is therefore not required; the endpoint is still covered by the rate limiter.
    response = rate_limited_client.get(f"{PREFIX}/overview")
    assert response.status_code == 200


def test_rate_limiting_covers_dashboard(rate_limited_client):
    assert rate_limited_client.get(f"{PREFIX}/overview").status_code == 200
    assert rate_limited_client.get(f"{PREFIX}/models").status_code == 200
    limited = rate_limited_client.get(f"{PREFIX}/comparison")
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"


def test_missing_artifact_returns_structured_unavailable(isolated_client, tmp_path):
    client, _settings = isolated_client
    client.app.state.model_evaluation_service = ModelEvaluationService(tmp_path / "no-evidence")
    response = client.get(f"{PREFIX}/overview")
    assert response.status_code == 503
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "EVALUATION_DATA_UNAVAILABLE"
    assert body["error"]["message"]


def test_dashboard_never_loads_a_model_or_trains(monkeypatch, client):
    def explode(*args, **kwargs):
        raise AssertionError("dashboard must not load or train a model")

    monkeypatch.setattr(joblib, "load", explode)
    for suffix in ("overview", "models", "comparison", "routes", "airlines", "cabins", "residuals", "experiments", "limitations"):
        response = client.get(f"{PREFIX}/{suffix}")
        assert response.status_code == 200, suffix


def test_no_filesystem_paths_or_secrets_leak(client):
    bodies = []
    for suffix in ("overview", "models", "comparison", "routes", "airlines", "cabins", "residuals", "experiments", "limitations"):
        response = client.get(f"{PREFIX}/{suffix}")
        assert response.status_code == 200
        bodies.append(response.text.lower())
    joined = "\n".join(bodies)
    for forbidden in ("c:\\\\", "artifacts/phase", "models/phase", ".joblib", "api_key", "secret", "password", "traceback"):
        assert forbidden not in joined


def test_service_reads_only_evidence_files(tmp_path):
    service = ModelEvaluationService(tmp_path)
    with pytest.raises(Exception) as error:
        service.overview()
    assert error.value.code == "EVALUATION_DATA_UNAVAILABLE"


def test_selection_guards_are_recorded_and_no_candidate_is_eligible(client):
    body = client.get(f"{PREFIX}/overview").json()
    guards = body["selection"]["guards"]
    assert len(guards) == 4
    assert {guard["threshold"] for guard in guards} == {
        "≥ 0.25%",
        "≤ 0.5% worse",
        "≤ 2.0% worse",
        "≤ 2.0× baseline",
    }
    assert all(candidate["eligible"] is False for candidate in body["selection"]["candidates"])
    assert body["selection"]["selected"] == "original_random_forest"


def test_phase20_selection_record_is_unchanged():
    selection = json.loads((ARTIFACTS / "metadata" / "selection.json").read_text(encoding="utf-8"))
    assert selection["selected"] == "original_random_forest"
    assert selection["retain_original"] is True
    assert selection["test_split_used"] is False
    assert all(candidate["eligible"] is False for candidate in selection["candidates"])
