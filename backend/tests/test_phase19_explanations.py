"""Phase 19 — prediction explanation, reconciliation, assistant and batch hooks.

Every test here runs the real loaded RandomForestRegressor and the real preprocessing pipeline. No
model, SHAP value or prediction is mocked.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.schemas.response import FeatureContribution
from backend.app.services.prediction_explanation import (
    RECONCILIATION_TOLERANCE_INR,
    PredictionExplanationService,
)
from backend.tests.conftest import VALID_PAYLOAD, make_settings

BASE = "/api/v1/explanations"
BATCH_BASE = "/api/v1/batch-predictions"
MODEL = Path(__file__).resolve().parents[2] / "models" / "phase3" / "best_model.joblib"
MODEL_SHA256 = "da384bc6d5e99c77aeb5e4df2769677751037c6727ebccfc481e56abe96bf6f4"


def explain(client, **overrides):
    payload = {**VALID_PAYLOAD, **overrides}
    return client.post(f"{BASE}/predict", json=payload)


def ask(client, question: str, **overrides):
    payload = {**VALID_PAYLOAD, **overrides}
    return client.post(f"{BASE}/ask", json={**payload, "question": question})


def contribution(value: float) -> FeatureContribution:
    return FeatureContribution(
        feature="days_left",
        label="Days left",
        contribution_inr=value,
        direction="increases_fare" if value >= 0 else "decreases_fare",
        impact_share_pct=100.0,
        input_value="15",
    )


# ------------------------------------------------------------------ engine + catalog
def test_explanation_engine_health_reports_real_components(client):
    response = client.get(f"{BASE}/health")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["model_ready"] is True
    assert body["method"].startswith("SHAP TreeExplainer")
    assert body["shap_version"]
    assert body["max_batch_rows"] > 0
    assert body["reconciliation_tolerance_inr"] == RECONCILIATION_TOLERANCE_INR
    assert body["explainer_ready"] in (True, False)


def test_features_match_the_loaded_model_schema_and_order(client):
    body = client.get(f"{BASE}/features").json()
    schema = client.app.state.model_service.ensure_ready().schema
    assert body["feature_count"] == len(schema["all_model_features"]) == 20
    assert [item["feature"] for item in body["features"]] == schema["all_model_features"]
    assert body["numeric_features"] == schema["numeric_features"]
    assert body["categorical_features"] == schema["categorical_features"]
    assert body["transformed_feature_count"] == schema["transformed_feature_count"] == 75
    by_name = {item["feature"]: item for item in body["features"]}
    assert by_name["class"]["input_field"] == "cabin"
    assert by_name["class"]["supported_values"] == schema["categories"]["class"]
    assert by_name["is_nonstop"]["kind"] == "derived"
    assert by_name["is_nonstop"]["input_field"] is None
    assert by_name["days_left"]["support"]["min"] == 1.0
    assert len({item["feature"] for item in body["features"]}) == 20
    assert body["methods"][0]["id"] == "shap_tree_explainer"
    assert body["methods"][0]["available"] is True


# --------------------------------------------------------------------- real model
def test_prediction_is_the_real_predictor_output_with_interval(client):
    direct = client.post("/api/v1/predict", json=VALID_PAYLOAD).json()
    response = explain(client, top_k=8)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["prediction"] == direct["prediction"]
    assert body["model"] == direct["model"]
    assert body["prediction"]["estimated_fare"] == 3390.58
    assert body["prediction"]["lower_bound"] == 1519.43
    assert body["prediction"]["upper_bound"] == 5261.73
    assert body["feature_count_evaluated"] == 20
    assert body["transformed_feature_count"] == 75
    assert body["shap_version"]


def test_shap_shape_names_and_ranking(client):
    body = explain(client, top_k=7).json()
    contributions = body["contributions"]
    schema = client.app.state.model_service.ensure_ready().schema
    assert len(contributions) == 7
    assert len({item["feature"] for item in contributions}) == 7
    assert all(item["feature"] in schema["all_model_features"] for item in contributions)
    assert all(item["label"] for item in contributions)
    values = [abs(item["contribution_inr"]) for item in contributions]
    assert values == sorted(values, reverse=True)
    assert all(0 <= item["impact_share_pct"] <= 100 for item in contributions)
    # Every source feature is accounted for, either individually or in the remainder.
    assert len(contributions) + body["contributions_omitted"] == body["feature_count_evaluated"]


def test_positive_and_negative_contributions_exist_and_reconcile(client):
    body = explain(client, top_k=20).json()
    assert body["positive_total_inr"] > 0
    assert body["negative_total_inr"] < 0
    assert any(item["contribution_inr"] > 0 for item in body["contributions"])
    assert any(item["contribution_inr"] < 0 for item in body["contributions"])
    total = body["baseline_fare"] + body["positive_total_inr"] + body["negative_total_inr"]
    assert abs(total - body["prediction"]["estimated_fare"]) <= RECONCILIATION_TOLERANCE_INR


def test_visible_contributions_and_remainder_reproduce_the_estimate(client):
    body = explain(client, top_k=5).json()
    recon = body["reconciliation"]
    reconstructed = (
        body["baseline_fare"]
        + sum(item["contribution_inr"] for item in body["contributions"])
        + body["other_contributions_inr"]
    )
    assert abs(reconstructed - recon["reconstructed_fare"]) <= 0.01
    assert recon["final_prediction"] == body["prediction"]["estimated_fare"]
    assert recon["within_tolerance"] is True
    assert recon["status"] in ("reconciled", "rounding_difference")
    assert abs(recon["difference_inr"]) <= RECONCILIATION_TOLERANCE_INR
    assert recon["tolerance_inr"] == RECONCILIATION_TOLERANCE_INR
    assert body["net_feature_effect_inr"] == round(
        body["prediction"]["estimated_fare"] - body["baseline_fare"], 2
    )


def test_reconciliation_flags_an_inconsistent_arithmetic_result(client):
    service: PredictionExplanationService = client.app.state.prediction_explanation_service
    recon = service._reconciliation(100.0, [contribution(10.0)], 0.0, 500.0)
    assert recon.within_tolerance is False
    assert recon.status == "outside_tolerance"
    assert recon.difference_inr == pytest.approx(-390.0)


# ------------------------------------------------------------------- validation
def test_unknown_category_is_rejected_by_the_real_predictor(client):
    response = explain(client, airline="Emirates")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNKNOWN_CATEGORY"
    assert "Emirates" in response.json()["error"]["message"]


def test_missing_and_invalid_payloads_are_rejected(client):
    missing = client.post(f"{BASE}/predict", json={"airline": "IndiGo"})
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "VALIDATION_ERROR"

    same_city = explain(client, destination_city="Delhi")
    assert same_city.status_code == 422

    # 100 is inside the transport bounds but outside the trained 1-49 booking window.
    bad_days = explain(client, days_left=100)
    assert bad_days.status_code == 422
    assert bad_days.json()["error"]["code"] == "OUT_OF_SUPPORT"


def test_top_k_bounds_are_enforced(client):
    assert explain(client, top_k=0).status_code == 422
    assert explain(client, top_k=21).status_code == 422


# ----------------------------------------------------------------------- batch
def test_batch_preserves_order_and_matches_individual_calls(client):
    items = [
        VALID_PAYLOAD,
        {**VALID_PAYLOAD, "cabin": "Business", "airline": "Vistara"},
        {**VALID_PAYLOAD, "days_left": 40},
    ]
    response = client.post(f"{BASE}/batch", json={"items": items, "top_k": 4})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["count"] == 3
    assert [item["index"] for item in body["items"]] == [0, 1, 2]
    for index, item in enumerate(items):
        assert body["items"][index]["success"] is True
        expected = client.post(f"{BASE}/predict", json={**item, "top_k": 4}).json()
        assert (
            body["items"][index]["explanation"]["prediction"]["estimated_fare"]
            == expected["prediction"]["estimated_fare"]
        )


def test_batch_row_error_does_not_discard_accepted_rows(client):
    body = client.post(
        f"{BASE}/batch",
        json={
            "items": [VALID_PAYLOAD, {**VALID_PAYLOAD, "airline": "Emirates"}, VALID_PAYLOAD],
            "top_k": 3,
        },
    ).json()
    assert body["items"][0]["success"] is True
    assert body["items"][1]["success"] is False
    assert body["items"][1]["error"]["code"] == "UNKNOWN_CATEGORY"
    assert body["items"][2]["success"] is True
    assert body["items"][2]["index"] == 2


def test_batch_limit_is_enforced(client):
    body = client.post(
        f"{BASE}/batch",
        json={"items": [VALID_PAYLOAD] * 11, "top_k": 2},
    )
    assert body.status_code == 422
    error = body.json()["error"]
    assert error["code"] == "UNSUPPORTED_REQUEST"
    assert error["details"]["limit"] == 10
    assert error["details"]["requested"] == 11


# ------------------------------------------------------- authentication + limits
def test_batch_explanation_requires_configured_api_key(tmp_path):
    settings = make_settings(
        tmp_path, api_key="phase19-test-secret", persistence_enabled=False
    )
    with TestClient(create_app(settings)) as authed:
        payload = {"items": [VALID_PAYLOAD], "top_k": 2}
        anonymous = authed.post(f"{BASE}/batch", json=payload)
        assert anonymous.status_code == 401
        assert anonymous.json()["error"]["code"] == "UNAUTHORIZED"
        accepted = authed.post(
            f"{BASE}/batch", json=payload, headers={"X-API-Key": "phase19-test-secret"}
        )
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["items"][0]["success"] is True


def test_single_explanation_rate_limit(rate_limited_client):
    assert explain(rate_limited_client).status_code == 200
    assert explain(rate_limited_client).status_code == 200
    limited = explain(rate_limited_client)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"


def test_missing_model_is_reported_without_a_crash(no_model_client):
    degraded, _ = no_model_client
    health = degraded.get(f"{BASE}/health")
    assert health.status_code == 200
    assert health.json()["available"] is False
    assert health.json()["model_ready"] is False
    model_error = str(degraded.get("/health").json()["model"].get("error", ""))
    assert "FileNotFoundError" in model_error
    assert "joblib" not in model_error
    assert "models/" not in model_error.replace("\\", "/")

    response = degraded.post(f"{BASE}/predict", json=VALID_PAYLOAD)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "MODEL_UNAVAILABLE"
    # The reason may name the status, but not a filesystem path.
    assert "joblib" not in response.text
    assert "models/" not in response.text.replace("\\", "/")


# ------------------------------------------------------------- leakage + integrity
def test_no_secret_or_path_leakage(tmp_path):
    secret = "phase19-do-not-leak-this"
    settings = make_settings(tmp_path, api_key=secret, persistence_enabled=False)
    with TestClient(create_app(settings)) as authed:
        headers = {"X-API-Key": secret}
        bodies = [
            authed.get(f"{BASE}/health", headers=headers).text,
            authed.get(f"{BASE}/features", headers=headers).text,
            authed.post(f"{BASE}/predict", json=VALID_PAYLOAD, headers=headers).text,
            authed.post(
                f"{BASE}/ask",
                json={**VALID_PAYLOAD, "question": "Why is this fare high?"},
                headers=headers,
            ).text,
        ]
    combined = "\n".join(bodies).lower()
    for forbidden in (
        secret.lower(),
        "models/",
        ".joblib",
        "best_model",
        "c:\\",
        "traceback",
        "api_key=",
        "database_url",
    ):
        assert forbidden not in combined, forbidden


def test_original_model_hash_is_unchanged():
    assert MODEL.exists()
    assert hashlib.sha256(MODEL.read_bytes()).hexdigest() == MODEL_SHA256


def test_canonical_prediction_is_unchanged(client):
    body = client.post("/api/v1/predict", json=VALID_PAYLOAD).json()
    assert body["prediction"]["estimated_fare"] == 3390.58
    assert body["prediction"]["lower_bound"] == 1519.43
    assert body["prediction"]["upper_bound"] == 5261.73
    assert body["model"]["version"] == "phase3-v1.0.0"


# ---------------------------------------------------------- human-readable text
def test_human_explanation_uses_the_computed_values(client):
    body = explain(client, top_k=8).json()
    human = body["human"]
    assert body["prediction"]["estimated_fare"] == 3390.58
    assert "3,390.58" in human["summary"]
    assert "21,047.50" in human["summary"]
    assert "21,047.50" in human["baseline_sentence"]
    assert human["generated_by"] == "deterministic_template"
    assert human["language"] == "en"
    rendered = " ".join(human["bullets"])
    for item in body["contributions"][: 3]:
        assert item["label"] in rendered
    assert any("lowered" in bullet for bullet in human["bullets"])
    assert any("raised" in bullet for bullet in human["bullets"])
    assert body["caveat"] in human["caveat"]


# ------------------------------------------------------------------- assistant
@pytest.mark.parametrize(
    ("question", "intent", "grounded"),
    [
        ("Why is this fare high?", "why", True),
        ("What lowered my fare?", "decreased", True),
        ("Which feature influenced the prediction most?", "strongest", True),
        ("What does baseline mean?", "baseline", True),
        ("What is SHAP?", "method", True),
        ("Is this a guaranteed fare?", "guarantee", True),
        ("Is this a live fare?", "live_fare", True),
        ("Should I book now?", "unsupported", False),
        ("Where was my personal data sent?", "unsupported", False),
    ],
)
def test_assistant_is_grounded_and_refuses_unsupported_questions(client, question, intent, grounded):
    response = ask(client, question, top_k=10)
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == intent
    assert body["grounded"] is grounded
    assert body["assistant"] == "deterministic_grounded_rules"
    assert body["answer"]
    if grounded:
        assert body["facts_used"]
        assert all(fact and "=" in fact for fact in body["facts_used"])
    else:
        assert body["facts_used"] == []
        assert "will not guess" in body["answer"]
    lowered = body["answer"].lower()
    for fabrication in ("weekday", "seasonal demand", "airline decided", "guaranteed lowest"):
        assert fabrication not in lowered


def test_assistant_facts_match_the_computed_explanation(client):
    explanation = explain(client, top_k=10).json()
    answer = ask(client, "Which feature influenced the prediction most?", top_k=10).json()
    top = explanation["contributions"][0]
    assert f"top_feature={top['feature']}" in answer["facts_used"]
    assert f"top_value={top['contribution_inr']:.2f}" in answer["facts_used"]
    assert top["label"] in answer["answer"]
    assert f"{abs(top['contribution_inr']):,.2f}" in answer["answer"]


# ----------------------------------------------------- Phase 18 row explanations
HEADER = "airline,source_city,destination_city,duration,stops,days_left,cabin\n"
ROWS = (
    "IndiGo,Delhi,Mumbai,2.17,zero,15,Economy\n"
    "Vistara,Delhi,Bangalore,3.5,one,7,Business\n"
    "Air India,Mumbai,Chennai,1.75,zero,30,Economy\n"
)


def predicted_job(client) -> str:
    response = client.post(
        f"{BATCH_BASE}/upload",
        files={"file": ("phase19.csv", (HEADER + ROWS).encode(), "text/csv")},
    )
    assert response.status_code == 201, response.text
    job_id = response.json()["job_id"]
    predicted = client.post(f"{BATCH_BASE}/{job_id}/predict")
    assert predicted.status_code == 200, predicted.text
    assert predicted.json()["predicted_rows"] == 3
    return job_id


def test_phase18_row_explanations_preserve_requested_order(client):
    job_id = predicted_job(client)
    response = client.post(
        f"{BATCH_BASE}/{job_id}/explanations",
        json={"row_numbers": [3, 1], "top_k": 4},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["job_id"] == job_id
    assert body["requested"] == 2
    assert body["returned"] == 2
    assert [item["row_number"] for item in body["items"]] == [3, 1]
    for item in body["items"]:
        assert item["success"] is True
        assert item["explanation"]["reconciliation"]["within_tolerance"] is True
    # The explanation matches the stored batch prediction for that row.
    results = client.get(f"{BATCH_BASE}/{job_id}/results", params={"limit": 10}).json()
    stored = {row["row_number"]: row["predicted_fare"] for row in results["items"]}
    assert body["items"][0]["explanation"]["prediction"]["estimated_fare"] == stored[3]


def test_phase18_row_explanations_report_missing_rows(client):
    job_id = predicted_job(client)
    body = client.post(
        f"{BATCH_BASE}/{job_id}/explanations",
        json={"row_numbers": [99, 2]},
    ).json()
    assert body["items"][0]["success"] is False
    assert body["items"][0]["error"]["code"] == "ROW_NOT_FOUND"
    assert body["items"][1]["success"] is True


def test_phase18_row_explanations_require_predictions_and_a_bound(client):
    upload = client.post(
        f"{BATCH_BASE}/upload",
        files={"file": ("phase19.csv", (HEADER + ROWS).encode(), "text/csv")},
    ).json()
    job_id = upload["job_id"]
    early = client.post(f"{BATCH_BASE}/{job_id}/explanations", json={"row_numbers": [1]})
    assert early.status_code == 422
    assert early.json()["error"]["code"] == "UNSUPPORTED_REQUEST"

    client.post(f"{BATCH_BASE}/{job_id}/predict")
    too_many = client.post(
        f"{BATCH_BASE}/{job_id}/explanations",
        json={"row_numbers": list(range(1, 12))},
    )
    assert too_many.status_code == 422
    assert too_many.json()["error"]["details"]["limit"] == 10


def test_phase18_explanations_do_not_change_existing_results_or_exports(client):
    job_id = predicted_job(client)
    before = client.get(f"{BATCH_BASE}/{job_id}/results", params={"limit": 10}).json()
    explanation = client.post(
        f"{BATCH_BASE}/{job_id}/explanations", json={"row_numbers": [1], "top_k": 3}
    )
    assert explanation.status_code == 200
    after = client.get(f"{BATCH_BASE}/{job_id}/results", params={"limit": 10}).json()
    assert after == before
    export = client.get(f"{BATCH_BASE}/{job_id}/download/csv")
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")


def test_phase18_explanation_payload_does_not_leak_paths(client):
    job_id = predicted_job(client)
    body = client.post(
        f"{BATCH_BASE}/{job_id}/explanations", json={"row_numbers": [1]}
    ).text.lower()
    for forbidden in ("models/", ".joblib", "traceback", "c:\\", "phase18_e2e"):
        assert forbidden not in body
