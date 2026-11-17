"""Phase 10 — Buy Now vs Wait advisor.

Two layers are tested separately:

* the rules (`decision_engine`) against hand-built bands, so every branch of the documented decision
  table is exercised deterministically — including the branches that must refuse to answer;
* the endpoint, against the real app, the real trained artefact and a real (SQLite) migrated database,
  which proves the wiring, validation, persistence and response contract.

The endpoint tests read the model's actual interval rather than assuming one: a hard-coded band would
pass here and drift silently the moment the artefact changed.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from backend.app.services.decision_engine import (
    DECISION_BOOK,
    DECISION_INSUFFICIENT,
    DECISION_WAIT,
    RISK_TOLERANCE,
    DecisionInput,
    FareBand,
    decide,
)

BASE = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
}

# Delhi→Mumbai / IndiGo / Economy / 15 days: 3,390.58 [1,519.43, 5,261.73] (Phase 7/8 evidence).
BAND = FareBand(estimate=3390.58, lower=1519.43, upper=5261.73)


# --------------------------------------------------------------------------- pure rules
def test_quote_below_band_is_book():
    outcome = decide(DecisionInput(band=BAND, quoted_fare=1200.0))
    assert outcome.decision == DECISION_BOOK
    assert outcome.reason_code == "quote_below_band"
    assert outcome.position == "below"
    assert outcome.potential_savings_low is None and outcome.potential_savings_high is None
    assert "below the model's lower bound" in outcome.rationale


def test_quote_above_band_is_wait_with_a_savings_range():
    outcome = decide(DecisionInput(band=BAND, quoted_fare=6500.0))
    assert outcome.decision == DECISION_WAIT
    assert outcome.reason_code == "quote_above_band"
    assert outcome.position == "above"
    # range = quoted - upper .. quoted - estimate
    assert outcome.potential_savings_low == pytest.approx(6500.0 - 5261.73, abs=0.01)
    assert outcome.potential_savings_high == pytest.approx(6500.0 - 3390.58, abs=0.01)
    assert "not a forecast that the fare will fall" in outcome.rationale


def test_quote_inside_band_is_insufficient_evidence():
    outcome = decide(DecisionInput(band=BAND, quoted_fare=4000.0))
    assert outcome.decision == DECISION_INSUFFICIENT
    assert outcome.reason_code == "quote_within_band"
    assert outcome.position == "inside"
    assert outcome.confidence in {"low", "medium", "high"}
    assert "cannot be separated from the model's own error" in outcome.rationale


def test_missing_quote_returns_insufficient_evidence_without_a_comparison():
    outcome = decide(DecisionInput(band=BAND))
    assert outcome.decision == DECISION_INSUFFICIENT
    assert outcome.reason_code == "no_quote"
    assert outcome.position is None
    assert outcome.confidence == "unknown"


def test_wide_interval_blocks_any_recommendation():
    wide = FareBand(estimate=10000.0, lower=1500.0, upper=18500.0)  # 170 % of the estimate
    outcome = decide(DecisionInput(band=wide, quoted_fare=19000.0))
    assert outcome.decision == DECISION_INSUFFICIENT
    assert outcome.reason_code == "interval_too_wide"
    assert "too wide" in outcome.rationale


def test_budget_below_both_quote_and_estimate_is_insufficient():
    outcome = decide(DecisionInput(band=BAND, quoted_fare=6000.0, max_budget=2000.0))
    assert outcome.decision == DECISION_INSUFFICIENT
    assert outcome.reason_code == "budget_below_estimate"


def test_over_budget_quote_waits_even_if_it_is_above_the_band():
    outcome = decide(DecisionInput(band=BAND, quoted_fare=4800.0, max_budget=4000.0))
    assert outcome.decision == DECISION_WAIT
    assert outcome.reason_code == "over_budget"
    assert "above your budget" in outcome.rationale


def test_affordable_quote_inside_band_still_has_no_answer():
    outcome = decide(DecisionInput(band=BAND, quoted_fare=4200.0, max_budget=5000.0))
    assert outcome.decision == DECISION_INSUFFICIENT
    assert outcome.reason_code == "quote_within_band"
    assert "budget_headroom_" in " ".join(outcome.factors)


def test_risk_preference_changes_the_tolerance_band_not_the_model():
    # 5,400 is inside the medium band (upper 5,261.73 is below it? no: 5400 > 5261.73) — use a quote
    # that only the narrowed (high-risk) band classifies as expensive.
    quote = 5200.0
    medium = decide(DecisionInput(band=BAND, quoted_fare=quote, risk_preference="medium"))
    high = decide(DecisionInput(band=BAND, quoted_fare=quote, risk_preference="high"))
    low = decide(DecisionInput(band=BAND, quoted_fare=quote, risk_preference="low"))
    assert medium.decision == DECISION_INSUFFICIENT  # inside the model's own band
    assert high.decision == DECISION_WAIT  # narrower band -> "expensive"
    assert low.decision == DECISION_INSUFFICIENT
    assert RISK_TOLERANCE["low"] > 1 > RISK_TOLERANCE["high"]
    assert low.tolerance == RISK_TOLERANCE["low"]


def test_rules_are_deterministic_and_never_claim_a_forecast():
    first = decide(DecisionInput(band=BAND, quoted_fare=6500.0))
    second = decide(DecisionInput(band=BAND, quoted_fare=6500.0))
    assert first == second
    for outcome in (first, decide(DecisionInput(band=BAND, quoted_fare=1200.0))):
        combined = " ".join([outcome.rationale, *outcome.limitations]).lower()
        assert "does not forecast" in combined or "forecast" not in combined
        assert "probability" not in combined
        assert "will fall" not in outcome.rationale.lower().replace(
            "not a forecast that the fare will fall", ""
        )


# --------------------------------------------------------------------------- endpoint
def _advice(client, **overrides):
    payload = {**BASE, **overrides}
    response = client.post("/api/v1/advice", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def test_advice_returns_estimate_interval_and_decision(client):
    body = _advice(client, quoted_fare=6500.0)
    assert body["success"] is True
    assert body["request_id"]
    assert body["prediction"]["estimated_fare"] > 0
    assert body["prediction"]["lower_bound"] is not None
    assert body["prediction"]["upper_bound"] is not None
    assert body["decision"] in {"book", "wait", "insufficient_evidence"}
    assert body["model"]["version"] == "phase3-v1.0.0"
    assert body["provenance"]["observed"] is False
    assert body["provenance"]["source"] == "model_estimate"
    assert body["limitations"]


def test_advice_matches_the_estimator_it_reuses(client):
    """The advisor must not compute a second, divergent point estimate."""
    predicted = client.post("/api/v1/predict", json=BASE).json()["prediction"]
    advised = _advice(client, quoted_fare=6500.0)["prediction"]
    assert advised["estimated_fare"] == predicted["estimated_fare"]
    assert advised["upper_bound"] == predicted["upper_bound"]
    assert advised["lower_bound"] == predicted["lower_bound"]


def test_advice_without_a_quote_is_insufficient_evidence(client):
    body = _advice(client)
    assert body["decision"] == "insufficient_evidence"
    assert body["reason_code"] == "no_quote"
    assert body["quote_comparison"] is None
    assert body["potential_savings"] is None


def test_advice_quote_inside_interval_returns_insufficient(client):
    predicted = client.post("/api/v1/predict", json=BASE).json()["prediction"]
    inside = (predicted["lower_bound"] + predicted["upper_bound"]) / 2
    body = _advice(client, quoted_fare=round(inside, 2))
    assert body["decision"] == "insufficient_evidence"
    assert body["reason_code"] == "quote_within_band"
    assert body["quote_comparison"]["within_interval"] is True


def test_advice_cheap_quote_books(client):
    predicted = client.post("/api/v1/predict", json=BASE).json()["prediction"]
    below = max(1.0, predicted["lower_bound"] - 200)
    body = _advice(client, quoted_fare=round(below, 2))
    assert body["decision"] == "book"
    assert body["quote_comparison"]["position"] == "below"
    assert body["quote_comparison"]["delta_inr"] < 0


def test_advice_expensive_quote_waits_and_reports_a_range(client):
    predicted = client.post("/api/v1/predict", json=BASE).json()["prediction"]
    above = predicted["upper_bound"] + 1500
    body = _advice(client, quoted_fare=round(above, 2))
    assert body["decision"] == "wait"
    assert body["potential_savings"] is not None
    assert body["potential_savings"]["low_inr"] > 0
    assert body["potential_savings"]["high_inr"] > body["potential_savings"]["low_inr"]
    assert "not a guaranteed saving" in body["potential_savings"]["note"]


def test_advice_business_cabin_works(client):
    body = _advice(
        client,
        airline="Vistara",
        source_city="Mumbai",
        destination_city="Delhi",
        duration=2.1,
        days_left=7,
        cabin="Business",
        quoted_fare=40000.0,
    )
    assert body["prediction"]["estimated_fare"] > 0
    assert body["decision"] in {"book", "wait", "insufficient_evidence"}


def test_advice_rejects_invalid_itineraries(client):
    cases = [
        {**BASE, "days_left": 0},
        {**BASE, "days_left": 400},
        {**BASE, "destination_city": "Delhi"},  # same city
        {**BASE, "airline": "Not An Airline"},
        {**BASE, "cabin": "First"},
        {**BASE, "quoted_fare": 0},
        {**BASE, "quoted_fare": -10},
        {**BASE, "max_budget": 0},
        {**BASE, "risk_preference": "reckless"},
        {**BASE, "unexpected": True},
    ]
    for payload in cases:
        response = client.post("/api/v1/advice", json=payload)
        assert response.status_code == 422, payload
        assert response.json()["error"]["code"] in {
            "VALIDATION_ERROR",
            "OUT_OF_SUPPORT",
            "UNKNOWN_CATEGORY",
        }


def test_advice_persists_scenario_and_recommendation(client):
    body = _advice(client, quoted_fare=6500.0, max_budget=7000.0)
    assert body["persisted"] is True
    assert body["scenario_id"] == body["request_id"]
    assert isinstance(body["recommendation_id"], int)

    engine = client.app.state.database.engine
    with engine.connect() as conn:
        scenario = conn.execute(
            text(
                "SELECT origin_kind, days_left, cabin, model_version FROM fare_scenarios "
                "WHERE scenario_id = :sid"
            ),
            {"sid": body["scenario_id"]},
        ).one()
        recommendation = conn.execute(
            text(
                "SELECT decision, confidence, evidence, estimated_fare, quoted_fare, "
                "potential_savings, risk_preference, scenario_id, rationale "
                "FROM fare_recommendations WHERE request_id = :rid"
            ),
            {"rid": body["request_id"]},
        ).one()
    assert scenario[0] == "api" and scenario[1] == 15 and scenario[2] == "Economy"
    assert scenario[3] == "phase3-v1.0.0"
    assert recommendation[0] == body["decision"]
    assert recommendation[2] == "quoted_fare"
    assert float(recommendation[3]) == pytest.approx(body["prediction"]["estimated_fare"], abs=0.01)
    assert float(recommendation[4]) == pytest.approx(6500.0, abs=0.01)
    assert float(recommendation[5]) == pytest.approx(
        body["potential_savings"]["high_inr"], abs=0.01
    )
    assert recommendation[6] == "medium"
    assert recommendation[7] == body["scenario_id"]
    assert recommendation[8]


def test_advice_without_quote_records_model_evidence(client):
    body = _advice(client)
    engine = client.app.state.database.engine
    with engine.connect() as conn:
        evidence = conn.execute(
            text("SELECT evidence, quoted_fare FROM fare_recommendations WHERE request_id = :rid"),
            {"rid": body["request_id"]},
        ).one()
    assert evidence[0] == "model_estimate"
    assert evidence[1] is None


def test_repository_inserts_the_scenario_before_its_recommendation():
    """PostgreSQL enforces the FK immediately; SQLite does not, so assert the flush order here."""
    from unittest.mock import MagicMock

    from backend.app.database.repository import RecommendationRepository

    session = MagicMock()
    session.flush.side_effect = lambda: None
    RecommendationRepository(session).record(
        request_id="order-check",
        inputs={
            "airline": "IndiGo",
            "source_city": "Delhi",
            "destination_city": "Mumbai",
            "duration": 2.17,
            "stops": 0,
            "days_left": 15,
            "cabin": "Economy",
        },
        model_version="phase3-v1.0.0",
        decision="wait",
        confidence="low",
        evidence="quoted_fare",
        estimate=3390.58,
        lower=1519.43,
        upper=5261.73,
        quoted=6500.0,
        savings_low=1238.27,
        savings_high=3109.42,
        risk_preference="medium",
        rationale="test",
    )
    added = [type(call.args[0]).__name__ for call in session.add.call_args_list]
    assert added == ["FareScenario", "FareRecommendation"]
    assert session.flush.call_count == 2


def test_advice_never_stores_credentials(client):
    """The tables must not gain a credential column by accident."""
    engine = client.app.state.database.engine
    with engine.connect() as conn:
        columns = {
            row[1] for row in conn.execute(text("PRAGMA table_info(fare_recommendations)")).all()
        }
        scenario_columns = {
            row[1] for row in conn.execute(text("PRAGMA table_info(fare_scenarios)")).all()
        }
    for columns_set in (columns, scenario_columns):
        assert not {c for c in columns_set if "key" in c.lower() or "token" in c.lower()}


def test_advice_survives_database_outage(tmp_path):
    """A dead database degrades persistence, never the recommendation itself."""
    from fastapi.testclient import TestClient

    from backend.app.main import create_app
    from backend.tests.conftest import make_settings

    settings = make_settings(
        tmp_path,
        database_url="postgresql+psycopg2://nobody:nobody@127.0.0.1:1/airfare",
        db_connect_timeout=1,
    )
    with TestClient(create_app(settings)) as degraded:
        response = degraded.post("/api/v1/advice", json={**BASE, "quoted_fare": 6500.0})
        assert response.status_code == 200, response.text
        assert response.json()["persisted"] is False
        assert response.json()["decision"] == "wait"


def test_advice_rate_limit_is_applied(tmp_path):
    from fastapi.testclient import TestClient

    from backend.app.main import create_app
    from backend.tests.conftest import make_settings

    settings = make_settings(tmp_path, rate_limit_per_minute=2)
    with TestClient(create_app(settings)) as limited:
        codes = [
            limited.post("/api/v1/advice", json={**BASE, "quoted_fare": 6500.0}).status_code
            for _ in range(3)
        ]
    assert codes[:2] == [200, 200]
    assert codes[2] == 429


def test_existing_prediction_contract_is_unchanged(client):
    """Regression: adding /advice must not alter /predict or /explain responses."""
    prediction = client.post("/api/v1/predict", json=BASE).json()
    assert set(prediction) >= {
        "success",
        "request_id",
        "prediction",
        "model",
        "resolved_inputs",
        "warnings",
        "disclaimer",
        "persisted",
        "created_at",
        "message",
    }
    explanation = client.post("/api/v1/predict/explain", json=BASE).json()
    assert "contributions" in explanation and "other_contributions_inr" in explanation
