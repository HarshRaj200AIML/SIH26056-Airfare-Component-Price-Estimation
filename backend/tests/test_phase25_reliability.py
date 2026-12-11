"""Phase 25 pure-logic tests: segment metrics, calibration, OOD and decisions.

These tests use small synthetic arrays so the arithmetic is checkable by hand; the integration tests
in ``test_phase25_reliability_api.py`` cover the recorded evidence.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from backend.app.ml.reliability import decisions, ood
from backend.app.ml.reliability.calibration import calibrate, coverage_block, study
from backend.app.ml.reliability.config import PHASE3_MODEL_PATH, PHASE3_MODEL_SHA256
from backend.app.ml.reliability.metrics import (
    coverage_at,
    describe_errors,
    grouped_segments,
    metric_row,
)


# --------------------------------------------------------------- segment metrics
def test_metric_row_computes_the_documented_statistics():
    y = np.array([100.0, 200.0, 300.0, 400.0])
    p = np.array([110.0, 180.0, 330.0, 380.0])  # residuals +10, -20, +30, -20
    row = metric_row(y, p)

    assert row["n"] == 4
    assert row["mae"] == pytest.approx(20.0)
    assert row["rmse"] == pytest.approx(np.sqrt((100 + 400 + 900 + 400) / 4))
    assert row["mean_residual"] == pytest.approx(0.0)
    assert row["median_residual"] == pytest.approx(-5.0)
    assert row["overprediction_pct"] == pytest.approx(50.0)
    assert row["underprediction_pct"] == pytest.approx(50.0)
    assert row["p90_abs_error"] == pytest.approx(np.quantile([10, 20, 30, 20], 0.90))
    assert row["evidence_status"] == "insufficient"  # n=4 < 30
    assert row["reliability_category"] == "INSUFFICIENT_EVIDENCE"


def test_sample_thresholds_are_operational_buckets():
    y = np.zeros(1)
    assert metric_row(y, y, min_observations=1)["evidence_status"] == "insufficient"
    for n, expected in ((30, "limited"), (99, "limited"), (100, "moderate"), (499, "moderate"),
                        (500, "strong")):
        arr = np.arange(n, dtype=float)
        row = metric_row(arr, arr, min_observations=30)
        assert row["evidence_status"] == expected, n


def test_a_segment_more_than_1_5x_the_global_mae_is_weak():
    y = np.zeros(100)
    p = np.full(100, 1000.0)
    row = metric_row(y, p, global_mae=500.0)
    assert row["mae"] == pytest.approx(1000.0)
    assert row["reliability_status"] == "weak"
    assert row["reliability_category"] == "LOW"


def test_material_bias_downgrades_an_otherwise_acceptable_segment():
    y = np.full(200, 10_000.0)
    p = y + 800.0  # constant over-prediction
    row = metric_row(y, p, global_mae=1000.0)
    assert row["reliability_status"] == "acceptable"
    assert row["bias_ratio"] >= 0.5
    assert row["reliability_category"] == "MODERATE"


def test_grouped_segments_reports_small_groups_instead_of_dropping_them():
    groups = np.array(["a"] * 3 + ["b"] * 40)
    y = np.zeros(43)
    p = np.concatenate([np.ones(3), np.zeros(40)])
    rows = grouped_segments(groups, y, p)
    by_group = {row["group"]: row for row in rows}
    assert set(by_group) == {"a", "b"}
    assert by_group["a"]["evidence_status"] == "insufficient"
    assert rows[0]["group"] == "b"  # sorted by n descending


def test_interval_coverage_is_measured_not_assumed():
    y = np.array([100.0, 200.0, 300.0])
    p = np.array([110.0, 260.0, 300.0])
    assert coverage_at(y, p, np.full(3, 25.0)) == pytest.approx(66.67)
    row = metric_row(y, p, half_width=np.array([50.0, 10.0, 5.0]))
    assert row["coverage_pct"] == pytest.approx(66.67)
    assert row["mean_interval_width"] == pytest.approx(2 * (50 + 10 + 5) / 3, rel=1e-3)


def test_describe_errors_reports_the_residual_distribution():
    block = describe_errors(np.array([100.0, 200.0]), np.array([150.0, 250.0]))
    assert block["mean_residual"] == pytest.approx(50.0)
    assert block["overprediction_pct"] == pytest.approx(100.0)
    assert block["actual_median"] == pytest.approx(150.0)


# --------------------------------------------------------------- conformal calibration
def test_conformal_quantile_uses_the_finite_sample_rank():
    residuals = np.arange(1.0, 11.0)  # 1..10
    width = calibrate(residuals, levels=(0.80,))["levels"]["0.80"]
    # rank = ceil((10 + 1) * 0.8) = 9 -> the 9th smallest value
    assert width["half_width_inr"] == pytest.approx(9.0)
    assert width["attainable"] is True


def test_higher_nominal_levels_give_wider_intervals():
    residuals = np.abs(np.random.default_rng(7).normal(0, 500, 2000))
    widths = calibrate(residuals)["levels"]
    assert widths["0.80"]["half_width_inr"] < widths["0.90"]["half_width_inr"]
    assert widths["0.90"]["half_width_inr"] < widths["0.95"]["half_width_inr"]


def test_coverage_block_measures_the_share_inside_the_width():
    residuals = np.array([10.0, 20.0, 30.0, 40.0])
    assert coverage_block(residuals, 25.0)["coverage_pct"] == pytest.approx(50.0)
    assert coverage_block(residuals, 25.0)["n"] == 4


def test_study_calibrates_per_cabin_and_measures_each_cabin_separately():
    result = study(
        {"Economy": np.array([10.0, 20.0, 30.0, 40.0]),
         "Business": np.array([100.0, 200.0, 300.0, 400.0])},
        {"Economy": np.array([5.0, 15.0]), "Business": np.array([500.0, 600.0])},
        levels=(0.80, 0.90, 0.95),
    )
    economy = result["by_cabin"]["Economy"]["levels"]["0.80"]
    business = result["by_cabin"]["Business"]["levels"]["0.80"]
    assert economy["half_width_inr"] < business["half_width_inr"]
    assert economy["coverage"]["n"] == 2
    # Both Economy evaluation residuals are inside 40; Business width 400 covers only 500-free rows.
    assert economy["coverage"]["coverage_pct"] == pytest.approx(100.0)
    assert business["coverage"]["coverage_pct"] == pytest.approx(0.0)


def test_empty_calibration_sample_is_refused_not_invented():
    with pytest.raises(ValueError):
        calibrate(np.array([]))


# --------------------------------------------------------------- OOD
def _profile() -> dict:
    return {
        "evidence_version": "test",
        "categories": {"airline": ["IndiGo"], "source_city": ["Delhi"],
                       "destination_city": ["Mumbai", "Bangalore"],
                       "cabin": ["Economy", "Business"],
                       "route": ["Delhi-Mumbai"]},
        "counts": {"route_airline": {"IndiGo|Delhi-Mumbai": 1200},
                   "airline": {"IndiGo": 1200}, "route": {"Delhi-Mumbai": 1200}},
        "numeric": {
            "duration_minutes": {"min": 60, "max": 300, "p01": 60, "p50": 120, "p99": 300,
                                 "iqr": 40, "n": 1200},
            "days_left": {"min": 1, "max": 49, "p01": 2, "p50": 26, "p99": 48, "iqr": 20,
                          "n": 1200},
        },
        "thresholds": {"rare_combination_min_rows": 30},
    }


def _clean(**overrides) -> dict:
    base = {"airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
            "cabin": "Economy", "duration": 2.0, "days_left": 15}
    base.update(overrides)
    return base


def test_supported_itinerary_has_no_ood_flag():
    assert ood.evaluate_inputs(_clean(), _profile()) == []
    assert ood.summarize([])["is_ood"] is False


def test_unsupported_cabin_is_invalid_not_unseen():
    flags = ood.evaluate_inputs(_clean(cabin="First"), _profile())
    assert [f["kind"] for f in flags] == ["invalid"]
    assert flags[0]["severity"] == "high"


def test_unseen_route_is_reported_with_medium_severity():
    flags = ood.evaluate_inputs(_clean(destination_city="Bangalore"), _profile())
    dimensions = {f["dimension"] for f in flags}
    assert "route" in dimensions
    assert all(f["kind"] in {"unseen", "rare"} for f in flags)
    assert max(f["severity"] for f in flags) == "medium"


def test_extreme_duration_is_unusual_with_an_explanation():
    flags = ood.evaluate_inputs(_clean(duration=20.0), _profile())
    flag = next(f for f in flags if f["dimension"] == "duration_minutes")
    assert flag["kind"] == "unusual"
    assert "training band" in flag["explanation"]
    assert flag["reference"]["p99"] == 300


def test_rare_route_airline_combination_is_flagged_as_rare():
    profile = _profile()
    profile["counts"]["route_airline"]["IndiGo|Delhi-Mumbai"] = 5
    flags = ood.evaluate_inputs(_clean(), profile)
    assert [f["kind"] for f in flags] == ["rare"]
    assert flags[0]["reference"]["training_rows"] == 5


def test_summary_counts_flags_by_kind():
    flags = ood.evaluate_inputs(_clean(destination_city="Atlantis", cabin="First"), _profile())
    summary = ood.summarize(flags)
    assert summary["flag_count"] == len(flags)
    assert summary["highest_severity"] == "high"
    assert summary["by_kind"]["invalid"] >= 1


# --------------------------------------------------------------- decisions
SEGMENT_OK = {"n": 1200, "mae": 700.0, "mean_residual": 50.0, "evidence_status": "strong",
              "reliability_status": "acceptable"}
NO_OOD = {"is_ood": False, "highest_severity": "none"}


def test_high_requires_evidence_calibration_and_no_flags():
    result = decisions.reliability_decision(
        segment=SEGMENT_OK, global_mae=2600.0, ood=NO_OOD, calibration_available=True)
    assert result["category"] == "HIGH"
    assert result["confidence_is_probability"] is False
    assert all(rule["passed"] for rule in result["rules"])


def test_missing_calibration_prevents_high():
    result = decisions.reliability_decision(
        segment=SEGMENT_OK, global_mae=2600.0, ood=NO_OOD, calibration_available=False)
    assert result["category"] == "MODERATE"
    assert "calibration" in result["explanation"]


def test_small_sample_yields_insufficient_evidence():
    segment = {**SEGMENT_OK, "n": 12, "evidence_status": "insufficient"}
    result = decisions.reliability_decision(
        segment=segment, global_mae=2600.0, ood=NO_OOD, calibration_available=True)
    assert result["category"] == "INSUFFICIENT_EVIDENCE"
    assert result["rules"][0]["passed"] is False


def test_high_severity_ood_forces_low():
    ood_summary = {"is_ood": True, "highest_severity": "high"}
    result = decisions.reliability_decision(
        segment=SEGMENT_OK, global_mae=2600.0, ood=ood_summary, calibration_available=True)
    assert result["category"] == "LOW"


def test_decisions_are_deterministic_for_identical_inputs():
    first = decisions.reliability_decision(
        segment=SEGMENT_OK, global_mae=2600.0, ood=NO_OOD, calibration_available=True)
    second = decisions.reliability_decision(
        segment=SEGMENT_OK, global_mae=2600.0, ood=NO_OOD, calibration_available=True)
    assert first == second


def test_fallback_covers_every_outcome():
    base = {"category": "HIGH"}
    assert decisions.fallback_decision(
        assessment=base, ood=NO_OOD, calibration_available=True, route_supported=True,
    )["outcome"] == "PREDICTION_AVAILABLE"
    assert decisions.fallback_decision(
        assessment=base, ood=NO_OOD, calibration_available=True, route_supported=True,
        input_supported=False,
    )["outcome"] == "UNSUPPORTED_INPUT"
    assert decisions.fallback_decision(
        assessment=base, ood={"is_ood": True, "highest_severity": "high"},
        calibration_available=True, route_supported=True,
    )["outcome"] == "OOD_WARNING"
    assert decisions.fallback_decision(
        assessment={"category": "INSUFFICIENT_EVIDENCE"}, ood=NO_OOD,
        calibration_available=True, route_supported=False,
    )["outcome"] == "INSUFFICIENT_ROUTE_EVIDENCE"
    assert decisions.fallback_decision(
        assessment=base, ood=NO_OOD, calibration_available=False, route_supported=True,
    )["outcome"] == "CALIBRATION_UNAVAILABLE"
    assert decisions.fallback_decision(
        assessment={"category": "MODERATE"}, ood=NO_OOD, calibration_available=True,
        route_supported=True,
    )["outcome"] == "PREDICTION_WITH_WARNING"


def test_unsupported_input_never_serves_a_prediction():
    decision = decisions.fallback_decision(
        assessment={"category": "UNSUPPORTED_INPUT"}, ood=NO_OOD, calibration_available=True,
        route_supported=True, input_supported=False)
    assert decision["serves_prediction"] is False


# --------------------------------------------------------------- model immutability
def test_active_model_hash_is_unchanged():
    digest = hashlib.sha256(PHASE3_MODEL_PATH.read_bytes()).hexdigest()
    assert digest == PHASE3_MODEL_SHA256


def test_phase25_specialist_models_are_experimental_when_present():
    root = Path("artifacts/phase_25")
    research_path = root / "route_model_research.json"
    if not research_path.exists():
        pytest.skip("Phase 25 evidence has not been built in this checkout")
    research = json.loads(research_path.read_text(encoding="utf-8"))
    assert research["active_model_unchanged"] is True
    for experiment in research.get("experiments", []):
        assert experiment["activated"] is False
        assert experiment["status_active_model"] == "experimental_not_active"
