"""Input out-of-distribution detection for Phase 25.

This is **input** OOD detection: it asks whether an itinerary resembles the rows the model was
trained on. It is deliberately not fare-anomaly detection (Phase 13 already does that against
context-matched reference groups).

Four distinct outcomes are reported, never collapsed into one "suspicious" label:

``invalid``   the value is outside the supported schema (the predictor refuses it);
``unseen``    the category/route never appeared in training (supported, but unrepresented);
``rare``      the category or combination exists but has very few training rows;
``unusual``   a numeric value is statistically unusual for this corpus.

Every flag states the dimension, the supplied value and the training reference it was compared
with, so the UI can say exactly *why* an input was flagged.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .config import (
    OOD_HIGH_PERCENTILE,
    OOD_HIGH_SEVERITY_IQR,
    OOD_LOW_PERCENTILE,
    RARE_COMBINATION_MIN_ROWS,
)

NUMERIC_DIMENSIONS = ("duration_minutes", "days_left")


def _numeric_profile(values: np.ndarray) -> dict[str, Any]:
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    q01, q25, q50, q75, q99 = (
        float(np.quantile(arr, OOD_LOW_PERCENTILE)),
        float(np.quantile(arr, 0.25)),
        float(np.quantile(arr, 0.50)),
        float(np.quantile(arr, 0.75)),
        float(np.quantile(arr, OOD_HIGH_PERCENTILE)),
    )
    return {
        "min": round(float(arr.min()), 4),
        "max": round(float(arr.max()), 4),
        "p01": round(q01, 4),
        "p50": round(q50, 4),
        "p99": round(q99, 4),
        "iqr": round(q75 - q25, 4),
        "n": int(arr.size),
    }


def build_profile(frame: Any, *, evidence_version: str) -> dict[str, Any]:
    """Training-distribution profile: category vocabulary, combination counts, numeric bands.

    ``frame`` is the training partition (a pandas DataFrame). Only bounded aggregates are stored, so
    the profile cannot leak individual rows.
    """
    route = frame["source_city"].astype(str) + "-" + frame["destination_city"].astype(str)
    route_airline = frame["airline"].astype(str) + "|" + route
    airline_counts = frame["airline"].astype(str).value_counts()
    route_counts = route.value_counts()
    pair_counts = route_airline.value_counts()
    profile = {
        "evidence_version": evidence_version,
        "built_from_split": "train",
        "categories": {
            "airline": sorted(frame["airline"].astype(str).unique().tolist()),
            "source_city": sorted(frame["source_city"].astype(str).unique().tolist()),
            "destination_city": sorted(frame["destination_city"].astype(str).unique().tolist()),
            "cabin": sorted(frame["class"].astype(str).unique().tolist()),
            "route": sorted(route.unique().tolist()),
        },
        "counts": {
            "airline": {str(k): int(v) for k, v in airline_counts.items()},
            "route": {str(k): int(v) for k, v in route_counts.items()},
            "route_airline": {str(k): int(v) for k, v in pair_counts.items()},
        },
        "numeric": {
            "duration_minutes": _numeric_profile(
                frame["duration_minutes"].to_numpy(dtype=float)),
            "days_left": _numeric_profile(frame["days_left"].to_numpy(dtype=float)),
        },
        "thresholds": {
            "rare_combination_min_rows": RARE_COMBINATION_MIN_ROWS,
            "numeric_band_percentiles": [OOD_LOW_PERCENTILE, OOD_HIGH_PERCENTILE],
            "high_severity_iqr": OOD_HIGH_SEVERITY_IQR,
        },
        "n_training_rows": len(frame),
    }
    return profile


def _numeric_flag(dimension: str, value: float, profile: dict[str, Any]) -> dict[str, Any] | None:
    band = profile["numeric"][dimension]
    p01, p99 = float(band["p01"]), float(band["p99"])
    if p01 <= value <= p99:
        return None
    iqr = float(band["iqr"]) or 1.0
    distance = (p01 - value) if value < p01 else (value - p99)
    severity = "high" if distance / iqr > OOD_HIGH_SEVERITY_IQR else "medium"
    side = "below" if value < p01 else "above"
    return {
        "dimension": dimension,
        "value": round(float(value), 4),
        "kind": "unusual",
        "severity": severity,
        "explanation": (
            f"{dimension}={value:.2f} is {side} the training band "
            f"{p01:.2f}–{p99:.2f} (1st–99th percentile)"
        ),
        "reference": {"p01": p01, "p50": band["p50"], "p99": p99, "iqr": band["iqr"]},
    }


def evaluate_inputs(clean: dict[str, Any], profile: dict[str, Any]) -> list[dict[str, Any]]:
    """Flags for one validated itinerary. ``clean`` is the predictor's normalised payload."""
    flags: list[dict[str, Any]] = []
    categories = profile.get("categories", {})
    counts = profile.get("counts", {})

    airline = str(clean.get("airline", ""))
    if airline and airline not in categories.get("airline", []):
        flags.append({
            "dimension": "airline", "value": airline, "kind": "unseen", "severity": "high",
            "explanation": f"airline {airline!r} never appears in the training corpus",
            "reference": {"known_airlines": len(categories.get("airline", []))},
        })

    source = str(clean.get("source_city", ""))
    destination = str(clean.get("destination_city", ""))
    for dimension, value in (("source_city", source), ("destination_city", destination)):
        if value and value not in categories.get(dimension, []):
            flags.append({
                "dimension": dimension, "value": value, "kind": "unseen", "severity": "high",
                "explanation": f"{dimension} {value!r} never appears in the training corpus",
                "reference": {"known_cities": len(categories.get(dimension, []))},
            })

    cabin = str(clean.get("cabin", ""))
    if cabin and cabin not in categories.get("cabin", []):
        flags.append({
            "dimension": "cabin", "value": cabin, "kind": "invalid", "severity": "high",
            "explanation": f"cabin {cabin!r} is not a supported cabin",
            "reference": {"supported": categories.get("cabin", [])},
        })

    route = f"{source}-{destination}"
    known_routes = categories.get("route", [])
    if source and destination and route not in known_routes:
        flags.append({
            "dimension": "route", "value": route, "kind": "unseen", "severity": "medium",
            "explanation": f"route {route} has no training rows; the estimate relies on the global model",
            "reference": {"known_routes": len(known_routes)},
        })

    pair = f"{airline}|{route}"
    pair_count = int(counts.get("route_airline", {}).get(pair, 0))
    if airline and route in known_routes and pair_count == 0:
        flags.append({
            "dimension": "route_airline", "value": pair, "kind": "unseen", "severity": "medium",
            "explanation": f"{airline} never operated {route} in the training corpus",
            "reference": {"training_rows": 0},
        })
    elif 0 < pair_count < RARE_COMBINATION_MIN_ROWS:
        flags.append({
            "dimension": "route_airline", "value": pair, "kind": "rare", "severity": "medium",
            "explanation": (
                f"{airline} on {route} has only {pair_count} training rows "
                f"(threshold {RARE_COMBINATION_MIN_ROWS})"
            ),
            "reference": {"training_rows": pair_count},
        })

    try:
        duration_minutes = float(clean.get("duration", 0.0)) * 60.0
    except (TypeError, ValueError):
        duration_minutes = 0.0
    if duration_minutes > 0:
        flag = _numeric_flag("duration_minutes", duration_minutes, profile)
        if flag:
            flags.append(flag)
    try:
        days_left = float(clean.get("days_left", 0.0))
    except (TypeError, ValueError):
        days_left = 0.0
    if days_left > 0:
        flag = _numeric_flag("days_left", days_left, profile)
        if flag:
            flags.append(flag)

    return flags


def summarize(flags: list[dict[str, Any]]) -> dict[str, Any]:
    """Deterministic summary: counts by kind and the highest severity present."""
    severity_rank = {"high": 2, "medium": 1, "low": 0}
    highest = "none"
    for flag in flags:
        if severity_rank.get(flag["severity"], 0) > severity_rank.get(highest, -1):
            highest = flag["severity"]
    return {
        "flag_count": len(flags),
        "highest_severity": highest,
        "by_kind": {
            kind: sum(1 for f in flags if f["kind"] == kind)
            for kind in ("invalid", "unseen", "rare", "unusual")
        },
        "is_ood": bool(flags),
    }


__all__ = ["NUMERIC_DIMENSIONS", "build_profile", "evaluate_inputs", "summarize"]
