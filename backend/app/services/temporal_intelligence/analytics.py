"""Historical analytics for Phase 26.

Builds every descriptive artifact from the recorded observations (300,153 rows of the original
corpus, all splits — this is analysis of recorded flights, not model evaluation). Model metrics are
never computed here; they come from the recorded Phase 3 metadata and the separate experiment
module.

What the corpus supports and what it does not is stated in the output itself
(``TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA``), because ``days_left`` is a booking
window, not a date.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import buckets
from .stats import describe, margin_label

EVIDENCE_VERSION = "phase26-v1.0.0"

CAPABILITY = {
    "historical_distribution": "supported",
    "booking_window_analysis": "supported",
    "route_and_airline_comparison": "supported",
    "true_time_series_forecasting": "NOT_SUPPORTED",
    "code": "TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA",
    "reason": (
        "the corpus contains no departure date and no booking timestamp; days_left is a booking "
        "window, so no calendar, seasonal, year-over-year or chronological series can be built"
    ),
}

DATA_LIMITATIONS: tuple[dict[str, str], ...] = (
    {
        "id": "no_timestamps",
        "title": "No departure dates or booking timestamps",
        "detail": (
            "Current historical dataset does not contain actual booking timestamps. Calendar-based "
            "seasonal forecasting and genuine chronological fare forecasting are not available from "
            "this dataset."
        ),
    },
    {
        "id": "days_left_is_a_window",
        "title": "days_left is a booking window",
        "detail": (
            "days_left counts days before departure. It is not a date, weekday, month, season or "
            "booking moment, and it is never converted into one."
        ),
    },
    {
        "id": "cross_sectional_only",
        "title": "Cross-sectional comparisons only",
        "detail": (
            "Differences between booking windows, routes or airlines are descriptive differences "
            "between recorded groups. They are not causal effects and not predictions of future "
            "fare movement."
        ),
    },
    {
        "id": "historical_corpus",
        "title": "Recorded 2022 corpus",
        "detail": (
            "Every statistic describes the recorded dataset. None of it is a live quotation, a "
            "current price or a guarantee of what a ticket will cost."
        ),
    },
    {
        "id": "no_promotion",
        "title": "Experiments are not active",
        "detail": (
            "Phase 26 forecasting experiments are isolated research artifacts. The Phase 3 Random "
            "Forest remains the only model that serves predictions."
        ),
    },
)


def _routes(frame: pd.DataFrame) -> np.ndarray:
    return (frame["source_city"].astype(str) + "-" + frame["destination_city"].astype(str)) \
        .to_numpy(object)


#: Upper edges in minutes for the duration bands (inclusive on the upper bound).
DURATION_EDGES = (90, 180, 360, 720, 1440)
DURATION_LABELS = ("≤1.5 h", "1.5–3 h", "3–6 h", "6–12 h", "12–24 h", ">24 h")


def _duration_bucket(minutes: np.ndarray) -> np.ndarray:
    indices = np.digitize(np.asarray(minutes, dtype=float), DURATION_EDGES)
    return np.asarray(DURATION_LABELS, dtype=object)[indices]


def _stops_label(frame: pd.DataFrame) -> np.ndarray:
    mapping = {0: "Non-stop", 1: "1 stop", 2: "2+ stops"}
    return frame["total_stops"].fillna(0).astype(int).clip(upper=2).map(mapping).to_numpy(object)


def data_quality(frame: pd.DataFrame, *, dataset: dict[str, Any]) -> dict[str, Any]:
    """Audit the corpus before aggregation. Source rows are never deleted."""
    fares = frame["price"].to_numpy(float)
    days = frame["days_left"].to_numpy(float)
    duplicates = int(frame.duplicated(subset=[
        "airline", "source_city", "destination_city", "class", "duration_minutes",
        "days_left", "total_stops", "price",
    ]).sum())
    audit_flags = {
        column: int(frame[column].sum())
        for column in frame.columns
        if column.startswith("audit_flag_") and column != "audit_flag_any_issue"
    }
    return {
        "rows_total": len(frame),
        "rows_accepted": len(frame),
        "rows_rejected": 0,
        "rejection_reasons": [],
        "duplicate_itineraries": duplicates,
        "missing_values": {
            column: int(frame[column].isna().sum())
            for column in ("price", "days_left", "duration_minutes", "airline",
                           "source_city", "destination_city", "class", "total_stops")
        },
        "price": {
            "min": round(float(fares.min()), 2),
            "max": round(float(fares.max()), 2),
            "nonpositive": int((fares <= 0).sum()),
        },
        "days_left": {"min": int(days.min()), "max": int(days.max())},
        "categorical": {
            "airlines": sorted(frame["airline"].astype(str).unique().tolist()),
            "cabins": sorted(frame["class"].astype(str).unique().tolist()),
            "routes": int(pd.Series(_routes(frame)).nunique()),
        },
        "audit_flags": audit_flags,
        "dataset": dataset,
        "note": (
            "No source observation was deleted. Flags are the Phase 2 audit columns and are reported, "
            "not filtered."
        ),
    }


def fare_distribution(frame: pd.DataFrame) -> dict[str, Any]:
    fares = frame["price"].to_numpy(float)
    cabins = frame["class"].astype(str).to_numpy(object)
    airlines = frame["airline"].astype(str).to_numpy(object)
    routes = _routes(frame)
    durations = frame["duration_minutes"].to_numpy(float)
    stops = _stops_label(frame)
    overall = describe(fares)
    return {
        "overall": overall,
        "by_cabin": [
            {"cabin": cabin, **describe(fares[cabins == cabin])}
            for cabin in sorted(np.unique(cabins))
        ],
        "by_airline": [
            {"airline": airline, **describe(fares[airlines == airline])}
            for airline in sorted(np.unique(airlines))
        ],
        "by_route": [
            {"route": route, **describe(fares[routes == route])}
            for route in sorted(np.unique(routes))
        ],
        "by_stops": [
            {"stops": label, **describe(fares[stops == label])}
            for label in ("Non-stop", "1 stop", "2+ stops")
        ],
        "by_duration": [
            {"duration_bucket": label, **describe(fares[_duration_bucket(durations) == label])}
            for label in DURATION_LABELS
        ],
        "unit": "INR per observed itinerary",
        "note": (
            "Distribution of recorded fares. Outliers are counted with the IQR rule and also reported "
            "through a 1st–99th percentile trimmed summary; no row is removed."
        ),
    }


def _window_rows(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return buckets.bucket_rows(frame["days_left"].to_numpy(float),
                               frame["price"].to_numpy(float))


def booking_windows(frame: pd.DataFrame) -> dict[str, Any]:
    fares = frame["price"].to_numpy(float)
    days = frame["days_left"].to_numpy(float)
    rows = _window_rows(frame)
    populated = [row for row in rows if row["n"] > 0]
    lowest = min(populated, key=lambda row: row["median"]) if populated else None
    highest = max(populated, key=lambda row: row["median"]) if populated else None

    by_cabin = []
    for cabin in sorted(frame["class"].astype(str).unique()):
        subset = frame[frame["class"].astype(str) == cabin]
        by_cabin.append({"cabin": cabin, "buckets": _window_rows(subset),
                         "curve": buckets.median_curve(
                             subset["days_left"].to_numpy(float),
                             subset["price"].to_numpy(float))})

    by_airline = []
    for airline in sorted(frame["airline"].astype(str).unique()):
        subset = frame[frame["airline"].astype(str) == airline]
        by_airline.append({
            "airline": airline,
            "buckets": _window_rows(subset),
            "curve": buckets.median_curve(subset["days_left"].to_numpy(float),
                                          subset["price"].to_numpy(float)),
        })

    global_median = float(np.median(fares))
    return {
        "buckets": rows,
        "adjacent_overlap": buckets.adjacent_overlap(rows),
        "observed_range": buckets.observed_range(days),
        "by_cabin": by_cabin,
        "by_airline": by_airline,
        "summary": {
            "lowest_median_bucket": lowest["bucket"] if lowest else None,
            "lowest_median_inr": lowest["median"] if lowest else None,
            "highest_median_bucket": highest["bucket"] if highest else None,
            "highest_median_inr": highest["median"] if highest else None,
            "span_inr": round(highest["median"] - lowest["median"], 2)
            if lowest and highest else None,
            "span_pct_of_lowest": round(
                100 * (highest["median"] - lowest["median"]) / lowest["median"], 2)
            if lowest and highest and lowest["median"] else None,
            "corpus_median_inr": round(global_median, 2),
            "interpretation": (
                "Recorded median fares differ between booking-window buckets. Nothing in this corpus "
                "establishes that fares rise or fall as departure approaches: the buckets are "
                "different groups of recorded flights, not the same itinerary observed over time."
            ),
        },
        "unit": "INR per observed itinerary",
    }


def _reliability_indexes(artifacts_dir: Path | None) -> tuple[dict[str, Any], dict[str, Any]]:
    routes: dict[str, Any] = {}
    airlines: dict[str, Any] = {}
    if artifacts_dir is None:
        return routes, airlines
    # Accept either the Phase 25 root or its ``segments`` directory.
    base = artifacts_dir / "segments" if (artifacts_dir / "segments").is_dir() else artifacts_dir
    route_file = base / "route.json"
    airline_file = base / "airline.json"
    if route_file.exists():
        for row in json.loads(route_file.read_text(encoding="utf-8")).get("rows", []):
            routes[str(row["group"])] = row
    if airline_file.exists():
        for row in json.loads(airline_file.read_text(encoding="utf-8")).get("rows", []):
            airlines[str(row["group"])] = row
    return routes, airlines


def routes(frame: pd.DataFrame, reliability_dir: Path | None = None) -> dict[str, Any]:
    reliability_routes, _ = _reliability_indexes(reliability_dir)
    fares = frame["price"].to_numpy(float)
    route_ids = _routes(frame)
    rows: list[dict[str, Any]] = []
    for route in sorted(np.unique(route_ids)):
        subset_mask = route_ids == route
        subset = frame[subset_mask]
        cabin_counts = subset["class"].astype(str).value_counts().to_dict()
        airline_counts = subset["airline"].astype(str).value_counts()
        stats = describe(fares[subset_mask])
        reliability = reliability_routes.get(route)
        rows.append({
            "route_id": route,
            "source_city": route.split("-")[0],
            "destination_city": route.split("-")[1],
            **stats,
            "cabins": [{"cabin": key, "n": int(value)} for key, value in sorted(cabin_counts.items())],
            "airlines": [
                {"airline": key, "n": int(value),
                 "share_pct": round(100 * value / len(subset), 2)}
                for key, value in airline_counts.items()
            ],
            "airline_count": int(airline_counts.size),
            "booking_window": buckets.median_curve(
                subset["days_left"].to_numpy(float), subset["price"].to_numpy(float)),
            "reliability": (
                {
                    "category": reliability.get("reliability_category"),
                    "status": reliability.get("reliability_status"),
                    "evidence_status": reliability.get("evidence_status"),
                    "mae": reliability.get("mae"),
                    "bias": reliability.get("mean_residual"),
                    "coverage_pct": reliability.get("coverage_pct"),
                    "evaluation_n": reliability.get("n"),
                    "source": "Phase 25 test-split evaluation",
                } if reliability else None
            ),
        })
    rows.sort(key=lambda item: item["route_id"])
    return {
        "total": len(rows),
        "items": rows,
        "note": (
            "Recorded fares by directional route, with the Phase 25 reliability evidence and the "
            "booking-window medians for that route. Historical medians are not current prices."
        ),
    }


def airlines(frame: pd.DataFrame, reliability_dir: Path | None = None) -> dict[str, Any]:
    _, reliability_airlines = _reliability_indexes(reliability_dir)
    fares = frame["price"].to_numpy(float)
    names = frame["airline"].astype(str).to_numpy(object)
    cabo = frame["class"].astype(str).to_numpy(object)
    route_ids = _routes(frame)
    by_cabin_reference = {
        cabin: float(np.median(fares[cabo == cabin])) for cabin in np.unique(cabo)
    }
    rows = []
    for airline in sorted(np.unique(names)):
        mask = names == airline
        subset = frame[mask]
        stats = describe(fares[mask])
        cabin_rows = []
        labels = []
        for cabin in sorted(np.unique(cabo)):
            cabin_mask = mask & (cabo == cabin)
            cabin_stats = describe(fares[cabin_mask])
            label = margin_label(cabin_stats["median"], by_cabin_reference[cabin],
                                 cabin_stats["n"])
            labels.append(label)
            cabin_rows.append({"cabin": cabin, **cabin_stats, "comparison": label})
        reliability = reliability_airlines.get(airline)
        rows.append({
            "airline": airline,
            **stats,
            "routes_served": int(pd.Series(route_ids[mask]).nunique()),
            "cabins": cabin_rows,
            "comparison": labels[0] if len(set(labels)) == 1 else "mixed_by_cabin",
            "booking_window": buckets.median_curve(
                subset["days_left"].to_numpy(float), subset["price"].to_numpy(float)),
            "reliability": (
                {
                    "category": reliability.get("reliability_category"),
                    "status": reliability.get("reliability_status"),
                    "mae": reliability.get("mae"),
                    "bias": reliability.get("mean_residual"),
                    "coverage_pct": reliability.get("coverage_pct"),
                    "evaluation_n": reliability.get("n"),
                    "source": "Phase 25 test-split evaluation",
                } if reliability else None
            ),
        })
    rows.sort(key=lambda item: (-item["n"], item["airline"]))
    return {
        "total": len(rows),
        "items": rows,
        "comparison_note": (
            "Comparison labels describe the recorded fare distribution within the same cabin, never "
            "service quality and never a claim that an airline is cheaper in general: route and cabin "
            "mix differ between carriers."
        ),
        "reference_median_by_cabin": {
            cabin: round(value, 2) for cabin, value in by_cabin_reference.items()
        },
    }


def cabins(frame: pd.DataFrame) -> dict[str, Any]:
    fares = frame["price"].to_numpy(float)
    cabo = frame["class"].astype(str).to_numpy(object)
    rows = []
    for cabin in sorted(np.unique(cabo)):
        mask = cabo == cabin
        subset = frame[mask]
        rows.append({
            "cabin": cabin,
            **describe(fares[mask]),
            "route_count": int(pd.Series(_routes(subset)).nunique()),
            "airline_count": int(subset["airline"].astype(str).nunique()),
            "booking_window": buckets.median_curve(
                subset["days_left"].to_numpy(float), subset["price"].to_numpy(float)),
        })
    return {"items": rows, "note": "Recorded fares by cabin; no fare is comparable across cabins."}


def overview(frame: pd.DataFrame, baseline: dict[str, Any], *,
             quality: dict[str, Any]) -> dict[str, Any]:
    routes_count = int(pd.Series(_routes(frame)).nunique())
    return {
        "evidence_version": EVIDENCE_VERSION,
        "active_model": baseline,
        "dataset": {
            "path": baseline.get("dataset", {}).get("path"),
            "sha256": baseline.get("dataset", {}).get("sha256"),
            "rows": len(frame),
            "rows_accepted": quality["rows_accepted"],
            "rows_rejected": quality["rows_rejected"],
        },
        "coverage": {
            "routes": routes_count,
            "airlines": int(frame["airline"].astype(str).nunique()),
            "cabins": int(frame["class"].astype(str).nunique()),
            "days_left_min": int(frame["days_left"].min()),
            "days_left_max": int(frame["days_left"].max()),
            "booking_window_buckets": len(buckets.WINDOW_EDGES),
        },
        "capability": CAPABILITY,
        "note": (
            "Descriptive analysis of recorded fares. The Phase 3 Random Forest remains the only "
            "active prediction model; no Phase 26 experiment is served."
        ),
    }


def data_limitations() -> dict[str, Any]:
    return {
        "evidence_version": EVIDENCE_VERSION,
        "capability": CAPABILITY,
        "items": list(DATA_LIMITATIONS),
        "notice": DATA_LIMITATIONS[0]["detail"],
    }


__all__ = [
    "CAPABILITY",
    "DATA_LIMITATIONS",
    "EVIDENCE_VERSION",
    "airlines",
    "booking_windows",
    "cabins",
    "data_limitations",
    "data_quality",
    "fare_distribution",
    "overview",
    "routes",
]
