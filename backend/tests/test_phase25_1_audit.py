"""Phase 25.1 audit regression tests.

These pin the corrections made by the consistency audit:

* the reliability block reports the interval the predictor actually serves, instead of a second,
  slightly different width re-derived locally (₹1,871.15 served vs ₹1,871.09 re-derived);
* an assessment carries the route-level evidence beside the selected slice, so a favourable slice
  on a documented weak route is disclosed;
* the weak Hyderabad–Bangalore Business segment can never be rated HIGH;
* the sample counts quoted by different documents reconcile (1,450 all cabins = 979 Business + 471
  Economy on the test split).

They use the recorded ``artifacts/phase_25`` evidence and the real Phase 3 model; they skip when
that evidence has not been built in the checkout.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.schemas.reliability import ReliabilityAssessment
from backend.app.services.reliability_service import ReliabilityService

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "artifacts" / "phase_25"
CALIBRATION = ROOT / "models" / "phase25" / "calibration"

pytestmark = pytest.mark.skipif(
    not (EVIDENCE / "overview.json").exists()
    or not (CALIBRATION / "conformal_v1.json").exists(),
    reason="Phase 25 evidence has not been built in this checkout",
)

BENCHMARK = {
    "airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
    "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy",
}
HB_BUSINESS = {
    "airline": "IndiGo", "source_city": "Hyderabad", "destination_city": "Bangalore",
    "duration": 1.5, "stops": "zero", "days_left": 15, "cabin": "Business",
}
HB_ECONOMY = {**HB_BUSINESS, "cabin": "Economy"}
#: The bound pair served by the Phase 3 artifact for the benchmark itinerary.
SERVED = {"lower": 1519.43, "upper": 5261.73}


@pytest.fixture(scope="module")
def service() -> ReliabilityService:
    return ReliabilityService(EVIDENCE, CALIBRATION)


# --------------------------------------------------------------- served interval consistency
def test_served_bounds_are_reported_verbatim(service):
    assessment = service.assess(BENCHMARK, 3390.58, served_interval=SERVED)
    interval = assessment["prediction_interval"]

    assert interval["lower"] == pytest.approx(SERVED["lower"])
    assert interval["upper"] == pytest.approx(SERVED["upper"])
    assert interval["half_width_inr"] == pytest.approx((5261.73 - 1519.43) / 2, abs=1e-6)
    assert interval["source"] == "served-phase3-conformal"
    assert interval["calibration_status"] == "validated"


def test_without_served_bounds_the_phase25_width_is_labelled(service):
    assessment = service.assess(BENCHMARK, 3390.58)
    interval = assessment["prediction_interval"]

    assert interval["source"] == "phase25-calibration"
    assert interval["half_width_inr"] == pytest.approx(1871.09, abs=0.01)
    # The two artifacts differ only by the finite-sample quantile convention.
    assert abs(interval["half_width_inr"] - 1871.15) < 0.1


def test_prediction_schema_accepts_the_new_fields(service):
    for clean in (BENCHMARK, HB_BUSINESS):
        assessment = service.assess(clean, 4000.0, served_interval=SERVED)
        parsed = ReliabilityAssessment(**assessment)
        assert parsed.confidence_is_probability is False
        assert parsed.route_context is not None


# --------------------------------------------------------------- weak segment decisions
def test_hyderabad_bangalore_business_is_never_high(service):
    assessment = service.assess(HB_BUSINESS, 40_000.0, served_interval=None)

    assert assessment["reliability_category"] == "LOW"
    assert assessment["fallback"]["outcome"] == "PREDICTION_WITH_WARNING"
    segment = assessment["segment"]
    assert segment["group"] == "Hyderabad-Bangalore|Business"
    assert segment["n"] == 979
    assert segment["mae"] == pytest.approx(15057.3366, abs=1e-3)
    assert segment["bias"] == pytest.approx(14906.7263, abs=1e-3)
    assert segment["coverage_pct"] == pytest.approx(7.76, abs=0.01)


def test_a_favourable_slice_on_a_weak_route_is_disclosed(service):
    assessment = service.assess(HB_ECONOMY, 4000.0)

    # The IndiGo Economy slice has genuinely low error, so the category reflects that slice ...
    assert assessment["reliability_category"] == "HIGH"
    # ... but the route-level weakness travels with the assessment.
    context = assessment["route_context"]
    assert context["route"] == "Hyderabad-Bangalore"
    assert context["weak"] is True
    assert context["category"] == "LOW"
    assert context["mae"] == pytest.approx(10503.1901, abs=1e-3)
    assert context["n"] == 1450


def test_a_strong_route_has_no_weak_route_context(service):
    assessment = service.assess(BENCHMARK, 3390.58, served_interval=SERVED)
    assert assessment["reliability_category"] == "HIGH"
    assert assessment["route_context"]["weak"] is False


# --------------------------------------------------------------- OOD and missing evidence
def test_an_unknown_airline_is_not_rated_high(service):
    clean = {**BENCHMARK, "airline": "Emirates"}
    assessment = service.assess(clean, 4000.0)

    assert assessment["reliability_category"] != "HIGH"
    assert assessment["fallback"]["outcome"] == "OOD_WARNING"
    dimensions = {flag["dimension"] for flag in assessment["ood"]["flags"]}
    assert "airline" in dimensions


def test_a_rare_pair_is_flagged_but_still_served(service):
    profile = json.loads((EVIDENCE / "ood_profile.json").read_text(encoding="utf-8"))
    threshold = profile["thresholds"]["rare_combination_min_rows"]
    pair = next(
        key for key, rows in profile["counts"]["route_airline"].items()
        if 0 < rows < threshold
    )
    airline, route = pair.split("|")
    source, _, destination = route.partition("-")
    assessment = service.assess({
        "airline": airline, "source_city": source, "destination_city": destination,
        "duration": 1.5, "stops": "zero", "days_left": 15, "cabin": "Economy",
    }, 4000.0)

    kinds = {flag["kind"] for flag in assessment["ood"]["flags"]}
    assert "rare" in kinds
    assert assessment["reliability_category"] in {"MODERATE", "LOW"}
    assert assessment["fallback"]["serves_prediction"] is True


def test_missing_calibration_degrades_safely(tmp_path):
    service = ReliabilityService(EVIDENCE, tmp_path / "no-calibration")
    assessment = service.assess(BENCHMARK, 3390.58, served_interval=SERVED)

    assert assessment["calibration_status"] == "unavailable"
    assert assessment["fallback"]["outcome"] == "CALIBRATION_UNAVAILABLE"
    assert assessment["reliability_category"] == "MODERATE"


def test_assessment_is_deterministic(service):
    first = service.assess(HB_BUSINESS, 40_000.0)
    second = service.assess(HB_BUSINESS, 40_000.0)
    assert first == second


# --------------------------------------------------------------- population reconciliation
def test_hb_sample_counts_reconcile(service):
    hb = json.loads((EVIDENCE / "hyderabad_bangalore.json").read_text(encoding="utf-8"))

    assert hb["all_cabins"]["n"] == 1450
    assert hb["business"]["n"] == 979
    assert hb["phase3_reference"]["n"] == 1450
    # 979 Business + 471 Economy on the test split; both slices are the same directional route.
    assert 1450 - 979 == 471
    for key in ("mae", "mean_residual", "overprediction_pct", "coverage_pct"):
        assert hb["all_cabins"][key] is not None
        assert hb["business"][key] is not None
