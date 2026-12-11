"""Deterministic reliability categories and fallback decisions.

No arbitrary percentage is produced anywhere in this module. The output is a category with the
rules that produced it, so a reader can audit the decision:

    UNSUPPORTED_INPUT   the input is outside the supported schema (the predictor refuses it)
    INSUFFICIENT_EVIDENCE  the most specific segment has fewer than ``min_observations`` rows
    LOW                 segment MAE > ``WEAK_MAE_MULTIPLIER`` x global MAE, or a high-severity OOD
                        flag, or material systematic bias with a substantial sample
    MODERATE            evidence is limited, or bias is material, or calibration is unavailable,
                        or an OOD flag of medium severity exists
    HIGH                adequate evidence, acceptable segment error, valid calibration, no OOD flag

The category is *not* a probability. A HIGH category means "the historical evidence for this slice
looks adequate", never "90 % likely to be correct".
"""

from __future__ import annotations

from typing import Any

from .config import (
    MATERIAL_BIAS_RATIO,
    MIN_OBSERVATIONS,
    RELIABILITY_CATEGORIES,
    WEAK_MAE_MULTIPLIER,
)


def _rule(name: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"rule": name, "passed": bool(passed), "detail": detail}


def reliability_decision(*, segment: dict[str, Any] | None, global_mae: float | None,
                         ood: dict[str, Any], calibration_available: bool,
                         min_observations: int = MIN_OBSERVATIONS) -> dict[str, Any]:
    """Category + the rules that fired. Same inputs always give the same output."""
    rules: list[dict[str, Any]] = []
    if segment is None:
        rules.append(_rule("segment_present", False,
                           "no segment evidence matched this itinerary"))
        return {
            "category": "INSUFFICIENT_EVIDENCE",
            "confidence_is_probability": False,
            "rules": rules,
            "explanation": (
                "No recorded evaluation segment matches this itinerary, so no reliability claim "
                "can be made. The global estimate is still returned."
            ),
        }

    n = int(segment.get("n") or 0)
    mae = segment.get("mae")
    bias = segment.get("mean_residual")
    evidence_ok = n >= min_observations
    rules.append(_rule("evidence_sufficient", evidence_ok,
                       f"n={n} against a minimum of {min_observations}"))
    if not evidence_ok:
        return {
            "category": "INSUFFICIENT_EVIDENCE",
            "confidence_is_probability": False,
            "rules": rules,
            "explanation": (
                f"Only {n} historical observations exist for this segment; the minimum for a "
                f"defensible assessment is {min_observations}. The estimate is served with a warning."
            ),
        }

    high_error = bool(global_mae and mae and float(mae) > WEAK_MAE_MULTIPLIER * float(global_mae))
    rules.append(_rule("segment_error_acceptable", not high_error,
                       f"segment MAE {mae} vs global {global_mae} "
                       f"(limit {WEAK_MAE_MULTIPLIER}x)"))
    bias_ratio = abs(float(bias)) / float(mae) if bias is not None and mae else 0.0
    biased = bias_ratio >= MATERIAL_BIAS_RATIO
    rules.append(_rule("bias_acceptable", not biased,
                       f"|mean residual| is {bias_ratio:.2f} of the segment MAE "
                       f"(limit {MATERIAL_BIAS_RATIO})"))
    high_ood = ood.get("highest_severity") == "high"
    any_ood = bool(ood.get("is_ood"))
    rules.append(_rule("no_high_severity_ood", not high_ood,
                       f"highest OOD severity: {ood.get('highest_severity', 'none')}"))
    rules.append(_rule("calibration_available", calibration_available,
                       "a validated calibration artifact was loaded" if calibration_available
                       else "no validated calibration artifact is available"))
    limited = segment.get("evidence_status") == "limited"
    rules.append(_rule("evidence_not_limited", not limited,
                       f"evidence bucket: {segment.get('evidence_status')}"))

    if high_error or high_ood:
        reasons = []
        if high_error:
            reasons.append(
                f"this segment's historical MAE ({mae}) is more than "
                f"{WEAK_MAE_MULTIPLIER}x the global MAE ({global_mae})"
            )
        if high_ood:
            reasons.append("the input has a high-severity out-of-distribution flag")
        category = "LOW"
        explanation = "LOW reliability: " + "; ".join(reasons) + "."
    elif limited or biased or any_ood or not calibration_available:
        reasons = []
        if limited:
            reasons.append(f"evidence is limited ({n} observations)")
        if biased:
            reasons.append(f"the segment is systematically biased ({bias:+.2f} INR mean residual)")
        if any_ood:
            reasons.append("the input is unusual for the training corpus")
        if not calibration_available:
            reasons.append("no validated calibration artifact is available")
        category = "MODERATE"
        explanation = "MODERATE reliability: " + "; ".join(reasons) + "."
    else:
        category = "HIGH"
        explanation = (
            f"HIGH reliability: {n} historical observations, segment MAE {mae} INR, "
            "no material bias and no out-of-distribution flag."
        )

    if category not in RELIABILITY_CATEGORIES:
        raise RuntimeError("Internal reliability category invariant violated.")
    return {
        "category": category,
        "confidence_is_probability": False,
        "rules": rules,
        "explanation": explanation,
        "segment_n": n,
        "segment_mae": mae,
        "segment_bias": bias,
        "evidence_status": segment.get("evidence_status"),
    }


def fallback_decision(*, assessment: dict[str, Any], ood: dict[str, Any],
                      calibration_available: bool, route_supported: bool,
                      input_supported: bool = True) -> dict[str, Any]:
    """One of the six documented outcomes plus a human-readable reason."""
    if not input_supported:
        return {
            "outcome": "UNSUPPORTED_INPUT",
            "serves_prediction": False,
            "reason": "The input is outside the supported schema; no model estimate is produced.",
        }
    if ood.get("highest_severity") == "high":
        return {
            "outcome": "OOD_WARNING",
            "serves_prediction": True,
            "reason": (
                "The estimate is served, but the input differs materially from the training "
                "distribution. Treat it as indicative only."
            ),
        }
    if not route_supported:
        return {
            "outcome": "INSUFFICIENT_ROUTE_EVIDENCE",
            "serves_prediction": True,
            "reason": (
                "This directional route has too few recorded observations for a route-level "
                "assessment. The global model estimate is served with that limitation disclosed."
            ),
        }
    if not calibration_available:
        return {
            "outcome": "CALIBRATION_UNAVAILABLE",
            "serves_prediction": True,
            "reason": (
                "No validated Phase 25 calibration artifact is available, so no empirical "
                "interval is reported. The point estimate is unaffected."
            ),
        }
    if assessment.get("category") in {"MODERATE", "LOW", "INSUFFICIENT_EVIDENCE"} or ood.get("is_ood"):
        return {
            "outcome": "PREDICTION_WITH_WARNING",
            "serves_prediction": True,
            "reason": assessment.get("explanation")
            or "The estimate is served with a reliability warning.",
        }
    return {
        "outcome": "PREDICTION_AVAILABLE",
        "serves_prediction": True,
        "reason": "Historical evidence for this segment is adequate; no warning applies.",
    }


__all__ = ["fallback_decision", "reliability_decision"]
