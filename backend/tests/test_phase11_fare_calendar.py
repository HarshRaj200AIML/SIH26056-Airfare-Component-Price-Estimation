"""Phase 11 — Smart Fare Calendar.

Two layers, as in Phase 10:

* the pure ranking/summary helpers against hand-built windows, so every branch (single window,
  overlapping band, sub-threshold span) is exercised without a model;
* the endpoint against the real app and the real trained artefact, which proves the wiring, the
  validation, the contract flags and — most importantly — that each row equals `/predict` exactly.

The exactness test is the point of the phase: a calendar that drifts from `/predict` for the same
window would be two models of the same thing.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.app.schemas.fare_calendar import CalendarWindow, FareCalendarRequest
from backend.app.services.fare_calendar_service import (
    DEFAULT_WINDOWS,
    MEANINGFUL_SPAN_PCT,
    FareCalendarService,
    confidence_for,
    rank_windows,
    summarise,
)

ARTIFACT = Path("models/phase3/best_model.joblib")
requires_artifact = pytest.mark.skipif(
    not ARTIFACT.exists(),
    reason=(
        "Phase 3 artefact not provisioned in this workspace (models/**/*.joblib is gitignored); "
        "the endpoint tests need the trained model, which CI provisions as a release step."
    ),
)

BASE = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "cabin": "Economy",
}


def window(day: int, estimate: float, lower: float, upper: float) -> CalendarWindow:
    return CalendarWindow(
        days_left=day,
        estimated_fare=estimate,
        lower_bound=lower,
        upper_bound=upper,
        confidence=confidence_for((estimate, lower, upper)),
        rank=0,
        label="only",
    )


# ------------------------------------------------------------------------------- pure helpers
def test_ranking_is_ascending_and_ties_break_on_smaller_days_left():
    windows = [
        window(30, 4000.0, 3000.0, 5000.0),
        window(7, 3000.0, 2000.0, 4000.0),
        window(14, 3000.0, 2100.0, 3900.0),
    ]
    ranked = rank_windows(windows)
    assert [item.days_left for item in ranked] == [7, 14, 30]
    assert [item.rank for item in ranked] == [1, 2, 3]
    assert [item.label for item in ranked] == ["lowest", "typical", "highest"]
    assert ranked[0].is_lowest and ranked[-1].is_highest
    assert ranked[1].difference_from_lowest_inr == 0.0
    assert ranked[2].difference_from_lowest_inr == pytest.approx(1000.0)
    assert ranked[2].difference_from_lowest_pct == pytest.approx(33.33, abs=0.01)


def test_a_single_window_is_labelled_only_and_has_no_comparison():
    ranked = rank_windows([window(21, 4200.0, 3000.0, 5400.0)])
    summary = summarise(ranked)
    assert ranked[0].label == "only"
    assert ranked[0].rank == 1
    assert summary.highest is None
    assert summary.span_inr == 0.0
    assert summary.meaningful_difference is False
    assert "only one booking window" in summary.comparison_note.lower()


def test_overlapping_intervals_make_the_ranking_indistinguishable():
    windows = [
        window(1, 3390.0, 1519.0, 5261.0),
        window(7, 3600.0, 1700.0, 5400.0),  # overlaps the lowest band
        window(21, 9000.0, 8000.0, 10000.0),  # clear of it
    ]
    summary = summarise(rank_windows(windows))
    assert summary.meaningful_difference is False
    assert summary.indistinguishable_from_lowest == [7]
    assert "overlaps its interval" in summary.comparison_note


def test_wide_intervals_are_never_suppressed_and_block_a_meaningful_difference():
    windows = [
        window(1, 3000.0, 1000.0, 5000.0),
        window(30, 6000.0, 100.0, 11900.0),
    ]
    ranked = rank_windows(windows)
    summary = summarise(ranked)
    assert all(item.lower_bound is not None and item.upper_bound is not None for item in ranked)
    assert ranked[1].confidence == "low"
    assert summary.meaningful_difference is False


def test_disjoint_intervals_with_a_large_span_are_meaningful():
    windows = [
        window(1, 3000.0, 2800.0, 3200.0),
        window(30, 6000.0, 5800.0, 6200.0),
    ]
    summary = summarise(rank_windows(windows))
    assert summary.span_inr == pytest.approx(3000.0)
    assert summary.span_pct == pytest.approx(100.0)
    assert summary.meaningful_difference is True
    assert "no other window's interval overlaps" in summary.comparison_note


def test_disjoint_but_tiny_span_is_not_meaningful():
    windows = [
        window(1, 3000.0, 2900.0, 3100.0),
        window(30, 3030.0, 3200.0, 3400.0),  # disjoint, 1 % span
    ]
    summary = summarise(rank_windows(windows))
    assert summary.meaningful_difference is False
    assert summary.span_pct is not None and summary.span_pct < MEANINGFUL_SPAN_PCT
    assert "too small" in summary.comparison_note


def test_confidence_thresholds_match_the_advisor():
    assert confidence_for((1000.0, 900.0, 1100.0)) == "high"  # 10 % half-width
    assert confidence_for((1000.0, 850.0, 1150.0)) == "high"  # 15 % is the inclusive boundary
    assert confidence_for((1000.0, 800.0, 1200.0)) == "medium"  # 20 %
    assert confidence_for((1000.0, 600.0, 1400.0)) == "low"  # 40 %
    assert confidence_for(None) == "unknown"


def test_default_windows_stay_inside_the_model_support():
    assert DEFAULT_WINDOWS == (1, 7, 14, 21, 28, 35, 42, 49)
    assert min(DEFAULT_WINDOWS) >= 1 and max(DEFAULT_WINDOWS) <= 49


# --------------------------------------------------------------------- model call contract
class _StubModel:
    """Stands in for ModelService so the *call pattern* can be asserted without an artefact."""

    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def ensure_ready(self) -> SimpleNamespace:
        return SimpleNamespace(
            metadata={
                "display_name": "Random Forest",
                "model_version": "stub-v1",
                "family": "bagging",
                "selected_model_key": "random_forest",
            }
        )

    def predict(self, payload: dict[str, object]) -> dict[str, object]:
        self.calls.append(dict(payload))
        days = float(payload["days_left"])
        estimate = 1000.0 + 37.5 * days
        return {
            "predicted_fare": estimate,
            "interval_lower": estimate - 200.0,
            "interval_upper": estimate + 200.0,
            "interval_nominal_coverage": 0.8,
            "interval_empirical_coverage": 81.92,
            "inputs_used": dict(payload),
        }


def test_calendar_reuses_model_service_once_per_window_and_passes_values_through():
    stub = _StubModel()
    service = FareCalendarService(SimpleNamespace(), stub)  # type: ignore[arg-type]
    payload = FareCalendarRequest(**{**BASE, "days_left": [3, 9, 27]})

    body = service.build(payload, "req-stub-1")

    # One predict call per window, and only days_left differs between them.
    assert len(stub.calls) == 3
    assert [call["days_left"] for call in stub.calls] == [3, 9, 27]
    shared = [{k: v for k, v in call.items() if k != "days_left"} for call in stub.calls]
    assert shared[0] == shared[1] == shared[2]
    assert "cabin" in shared[0]

    # Values are passed through unmodified: the calendar is a projection of /predict, not a
    # re-computation with its own rounding or its own average.
    for row in body.windows:
        expected = 1000.0 + 37.5 * row.days_left
        assert row.estimated_fare == expected
        assert row.lower_bound == expected - 200.0
        assert row.upper_bound == expected + 200.0
    assert body.axis == "days_left"
    assert body.date_effects_available is False
    assert body.comparison_point is not None
    assert body.comparison_point.estimated_fare == 1000.0 + 37.5 * 3


# ---------------------------------------------------------------------------------- endpoint
@requires_artifact
def test_default_windows_are_compared_and_flagged_as_a_scenario(client):
    response = client.post("/api/v1/fare-calendar", json=BASE)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["success"] is True
    assert body["axis"] == "days_left"
    assert body["date_effects_available"] is False
    assert body["basis"] == "scenario"
    assert body["currency"] == "INR"
    assert body["supported_days_left"] == {"min": 1, "max": 49}
    # The response is ranked by model estimate (the documented contract), so the rows are ordered by
    # rank, not by days_left; every default window must still be present exactly once.
    assert sorted(item["days_left"] for item in body["windows"]) == sorted(DEFAULT_WINDOWS)
    assert [item["rank"] for item in body["windows"]] == list(range(1, len(DEFAULT_WINDOWS) + 1))
    assert body["summary"]["windows_compared"] == len(DEFAULT_WINDOWS)
    assert body["summary"]["lowest"]["days_left"] == body["windows"][0]["days_left"]
    assert body["windows"][0]["rank"] == 1
    assert body["comparison_point"]["estimated_fare"] == body["windows"][0]["estimated_fare"]
    assert body["model"]["version"]
    assert body["methodology"]
    assert body["limitations"]
    assert body["provenance"]["observed"] is False
    # No invented calendar vocabulary anywhere in the contract.
    assert "weekday" not in body
    assert "date" not in body["summary"]


@requires_artifact
def test_every_window_matches_predict_exactly(client):
    days = [1, 7, 21, 49]
    calendar = client.post("/api/v1/fare-calendar", json={**BASE, "days_left": days})
    assert calendar.status_code == 200, calendar.text
    rows = calendar.json()["windows"]

    # Ranked order, but the requested windows must be exactly the ones returned.
    assert sorted(row["days_left"] for row in rows) == sorted(days)
    for row in rows:
        single = client.post("/api/v1/predict", json={**BASE, "days_left": row["days_left"]})
        assert single.status_code == 200, single.text
        prediction = single.json()["prediction"]
        assert row["estimated_fare"] == prediction["estimated_fare"]
        assert row["lower_bound"] == prediction["lower_bound"]
        assert row["upper_bound"] == prediction["upper_bound"]
        assert row["interval_nominal_coverage"] == prediction["interval_nominal_coverage"]
        assert (
            row["interval_empirical_coverage_pct"]
            == prediction["interval_empirical_coverage_pct"]
        )


@requires_artifact
def test_windows_are_re_ordered_into_rank_and_keep_their_own_fare(client):
    days = [49, 1, 28, 14]
    body = client.post("/api/v1/fare-calendar", json={**BASE, "days_left": days}).json()
    estimates = [row["estimated_fare"] for row in body["windows"]]
    assert estimates == sorted(estimates)
    assert [row["rank"] for row in body["windows"]] == [1, 2, 3, 4]
    assert body["summary"]["lowest"]["estimated_fare"] == min(estimates)
    assert body["summary"]["highest"]["estimated_fare"] == max(estimates)
    assert body["summary"]["span_inr"] == pytest.approx(max(estimates) - min(estimates), abs=0.01)
    for row in body["windows"]:
        assert row["lower_bound"] is not None and row["upper_bound"] is not None
        assert row["lower_bound"] <= row["estimated_fare"] <= row["upper_bound"]


@requires_artifact
def test_a_single_window_is_allowed_and_says_so(client):
    body = client.post("/api/v1/fare-calendar", json={**BASE, "days_left": [15]}).json()
    assert len(body["windows"]) == 1
    assert body["windows"][0]["label"] == "only"
    assert body["summary"]["meaningful_difference"] is False
    assert body["summary"]["highest"] is None


@pytest.mark.parametrize(
    "days_left",
    [
        [0],  # below support
        [50],  # above support
        [1, 1],  # duplicate
        list(range(1, 33)),  # 32 windows > MAX_WINDOWS
    ],
)
def test_invalid_windows_are_rejected(client, days_left):
    response = client.post("/api/v1/fare-calendar", json={**BASE, "days_left": days_left})
    assert response.status_code == 422, response.text


@requires_artifact
def test_unknown_category_is_rejected_like_predict(client):
    response = client.post(
        "/api/v1/fare-calendar",
        json={**BASE, "airline": "Emirates", "days_left": [7, 14]},
    )
    assert response.status_code == 422
    assert response.json()["success"] is False


def test_identical_cities_are_rejected(client):
    response = client.post(
        "/api/v1/fare-calendar",
        json={**BASE, "destination_city": "Delhi", "days_left": [7]},
    )
    assert response.status_code == 422


@requires_artifact
def test_calendar_does_not_write_prediction_history(client):
    """Stateless by design: 31 estimate rows per request have no reader, so nothing is stored."""
    before = client.get("/api/v1/predictions", params={"limit": 1, "offset": 0}).json()["total"]
    assert client.post("/api/v1/fare-calendar", json=BASE).status_code == 200
    after = client.get("/api/v1/predictions", params={"limit": 1, "offset": 0}).json()["total"]
    assert after == before


def test_model_unavailable_returns_503(no_model_client):
    client, _settings = no_model_client
    response = client.post("/api/v1/fare-calendar", json={**BASE, "days_left": [7]})
    assert response.status_code == 503
