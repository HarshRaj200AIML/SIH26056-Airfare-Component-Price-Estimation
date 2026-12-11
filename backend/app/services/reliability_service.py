"""Read-only Phase 25 reliability service.

The service reads the precomputed evidence (segment statistics, conformal calibration, OOD profile)
once per process and answers two kinds of question:

* dashboard reads — route/airline/cabin tables, calibration status, OOD profile summary;
* one assessment per prediction — the most specific segment with enough evidence, the confidence
  category produced by the documented rules, the empirical interval and deterministic fallback.

It never loads a model, never trains, and never writes. Missing evidence raises
``ReliabilityDataUnavailableError`` (503) rather than returning invented numbers.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from backend.app.core.exceptions import (
    NotFoundError,
    ReliabilityDataUnavailableError,
    UnsupportedRequestError,
)
from backend.app.ml.reliability import decisions, ood
from backend.app.ml.reliability.config import (
    DEFAULT_COVERAGE_LEVEL,
    MIN_OBSERVATIONS,
)

SEGMENT_DIMENSIONS = (
    "source", "destination", "route", "airline", "cabin",
    "route_airline", "route_cabin", "route_airline_cabin",
)

LEVEL_TO_DIMENSION = {
    "route_airline_cabin": "route_airline_cabin",
    "route_cabin": "route_cabin",
    "route_airline": "route_airline",
    "route": "route",
    "airline": "airline",
    "cabin": "cabin",
}


class ReliabilityService:
    """Lazily parse and cache the Phase 25 evidence once per process."""

    def __init__(self, artifacts_dir: Path, calibration_dir: Path):
        self.dir = Path(artifacts_dir)
        self.calibration_dir = Path(calibration_dir)
        self._lock = threading.Lock()
        self._cache: dict[str, Any] = {}

    # ------------------------------------------------------------------ loading
    def _json(self, path: Path) -> dict[str, Any] | None:
        key = f"json:{path}"
        with self._lock:
            if key in self._cache:
                return self._cache[key]
            payload: dict[str, Any] | None = None
            if path.exists():
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    payload = None
            self._cache[key] = payload
            return payload

    def _required(self, path: Path, what: str) -> dict[str, Any]:
        payload = self._json(path)
        if not payload:
            raise ReliabilityDataUnavailableError(
                f"Phase 25 {what} evidence is unavailable",
                {"reason": f"{path.name} is missing or unreadable",
                 "hint": "run backend/scripts/phase25/run_phase25.py"},
            )
        return payload

    def overview_evidence(self) -> dict[str, Any]:
        return self._required(self.dir / "overview.json", "overview")

    def calibration_evidence(self) -> dict[str, Any] | None:
        return self._json(self.calibration_dir / "conformal_v1.json")

    def ood_profile(self) -> dict[str, Any]:
        return self._required(self.dir / "ood_profile.json", "OOD profile")

    def hb_evidence(self) -> dict[str, Any]:
        return self._json(self.dir / "hyderabad_bangalore.json") or {}

    def _segment_rows(self, dimension: str) -> list[dict[str, Any]]:
        if dimension not in SEGMENT_DIMENSIONS:
            raise UnsupportedRequestError(
                f"unknown segment dimension: {dimension}",
                {"supported": list(SEGMENT_DIMENSIONS)},
            )
        payload = self._required(self.dir / "segments" / f"{dimension}.json",
                                 f"segment ({dimension})")
        return payload.get("rows") or []

    def _index(self, dimension: str) -> dict[str, dict[str, Any]]:
        key = f"index:{dimension}"
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        rows = self._segment_rows(dimension)
        index = {str(row["group"]): row for row in rows}
        with self._lock:
            self._cache[key] = index
        return index

    # ------------------------------------------------------------------ dashboard views
    def overview(self) -> dict[str, Any]:
        overview = self.overview_evidence()
        calibration = self.calibration_evidence()
        payload = dict(overview)
        payload["calibration"] = {
            **(overview.get("calibration") or {}),
            "available": calibration is not None,
        }
        payload["hyderabad_bangalore"] = {
            key: self.hb_evidence().get(key)
            for key in ("all_cabins", "business", "phase3_reference", "conclusion")
            if key in self.hb_evidence()
        }
        payload["evidence_version"] = overview.get("evidence_version")
        payload["note"] = overview.get(
            "note",
            "Reliability categories describe historical evidence; they are not probabilities.",
        )
        return payload

    def routes(self, *, search: str | None, sort: str, order: str,
               limit: int, offset: int) -> dict[str, Any]:
        rows = self._segment_rows("route")
        items = [self._route_row(row) for row in rows]
        if search:
            needle = search.strip().lower()
            items = [item for item in items
                     if needle in item["route_id"].lower()
                     or needle in item["source_city"].lower()
                     or needle in item["destination_city"].lower()]
        valid_sort = {"n", "mae", "rmse", "bias", "coverage_pct", "route"}
        if sort not in valid_sort:
            raise UnsupportedRequestError(
                f"unsupported sort field: {sort}", {"supported": sorted(valid_sort)}
            )
        reverse = order == "desc"
        if sort == "route":
            items.sort(key=lambda item: item["route_id"], reverse=reverse)
        else:
            key = "mean_residual" if sort == "bias" else sort

            def sort_key(item: dict[str, Any]) -> tuple[int, float]:
                value = item.get(key)
                # Missing values sort last in both directions.
                return (1, 0.0) if value is None else (0, float(value))

            items.sort(key=sort_key, reverse=reverse)
        total = len(items)
        return {
            "total": total, "limit": limit, "offset": offset,
            "items": items[offset: offset + limit],
            "min_observations": MIN_OBSERVATIONS,
            "evidence_version": self.overview_evidence().get("evidence_version"),
        }

    @staticmethod
    def _route_row(row: dict[str, Any]) -> dict[str, Any]:
        route_id = str(row["group"])
        source, _, destination = route_id.partition("-")
        return {**row, "route_id": route_id, "source_city": source,
                "destination_city": destination}

    def route_detail(self, source: str, destination: str) -> dict[str, Any]:
        route_id = f"{source.strip()}-{destination.strip()}"
        routes = self._index("route")
        overall = routes.get(route_id)
        known = self.ood_profile().get("categories", {}).get("route", [])
        if overall is None and route_id not in known:
            raise NotFoundError(
                f"route {route_id} is not a supported directional route",
                {"route_id": route_id},
            )
        by_cabin = [row for row in self._segment_rows("route_cabin")
                    if str(row["group"]).startswith(f"{route_id}|")]
        by_airline = [row for row in self._segment_rows("route_airline")
                      if str(row["group"]).startswith(f"{route_id}|")]
        calibration = self.calibration_evidence()
        cabin_widths = {
            cabin: block["levels"][f"{DEFAULT_COVERAGE_LEVEL:.2f}"]["half_width_inr"]
            for cabin, block in (calibration or {}).get("study", {}).get("by_cabin", {}).items()
        } if calibration else {}
        by_cabin = [
            {**row,
             "half_width_inr": cabin_widths.get(str(row["group"]).split("|")[-1]),
             "coverage_note": (
                 "coverage is measured over the rows of this segment that fall in the cabin "
                 "whose width is applied; it is not a per-route conformal guarantee"
             )}
            for row in by_cabin
        ]
        warnings: list[str] = []
        if overall is None:
            warnings.append(
                "This route has no recorded test evaluation; only the global model applies.")
        elif overall.get("reliability_status") == "weak":
            warnings.append(
                f"This route is a weak segment: MAE {overall.get('mae')} INR against a global "
                f"MAE of {(self.overview_evidence().get('evaluation') or {}).get('mae')} INR.")
        if overall and abs(float(overall.get("mean_residual") or 0.0)) >= 500:
            direction = "over" if float(overall["mean_residual"]) > 0 else "under"
            warnings.append(
                f"The model systematically {direction}-predicts this route by "
                f"{abs(float(overall['mean_residual'])):.2f} INR on average.")
        return {
            "route_id": route_id,
            "source_city": source.strip(),
            "destination_city": destination.strip(),
            "overall": overall,
            "by_cabin": by_cabin,
            "by_airline": by_airline,
            "calibration": {
                "available": calibration is not None,
                "default_level": DEFAULT_COVERAGE_LEVEL,
                "half_width_by_cabin": cabin_widths,
                "note": (
                    "Intervals are Mondrian-calibrated per cabin across the whole corpus; this "
                    "route does not have its own validated width."
                ),
            },
            "warnings": warnings,
            "evidence_version": self.overview_evidence().get("evidence_version"),
        }

    def airlines(self) -> dict[str, Any]:
        rows = self._segment_rows("airline")
        return {"total": len(rows), "items": rows,
                "evidence_version": self.overview_evidence().get("evidence_version")}

    def cabins(self) -> dict[str, Any]:
        rows = self._segment_rows("cabin")
        calibration = self.calibration_evidence() or {}
        widths = {
            cabin: block["levels"][f"{DEFAULT_COVERAGE_LEVEL:.2f}"]["half_width_inr"]
            for cabin, block in (calibration.get("study") or {}).get("by_cabin", {}).items()
        }
        items = [{
            "cabin": row["group"], "n": row["n"], "mae": row["mae"],
            "coverage_pct": row["coverage_pct"], "half_width_inr": widths.get(row["group"]),
        } for row in rows]
        return {"items": items,
                "evidence_version": self.overview_evidence().get("evidence_version")}

    def calibration(self) -> dict[str, Any]:
        payload = self.calibration_evidence()
        evidence_version = self.overview_evidence().get("evidence_version")
        if not payload:
            return {"available": False, "by_cabin": [], "overall": [],
                    "evidence_version": evidence_version,
                    "caveat": "No validated Phase 25 calibration artifact is available."}
        study = payload.get("study") or {}
        by_cabin = []
        for cabin, block in sorted((study.get("by_cabin") or {}).items()):
            levels = []
            for label, entry in sorted(block.get("levels", {}).items()):
                levels.append({
                    "nominal": float(label),
                    "half_width_inr": entry.get("half_width_inr"),
                    "attainable": bool(entry.get("attainable")),
                    "coverage_pct": (entry.get("coverage") or {}).get("coverage_pct"),
                    "coverage_n": (entry.get("coverage") or {}).get("n"),
                })
            by_cabin.append({"cabin": cabin, "n_calibration": block.get("n_calibration"),
                             "levels": levels})
        overall = []
        for label, entry in sorted((study.get("overall") or {}).items()):
            overall.append({
                "nominal": float(label), "half_width_inr": entry.get("half_width_inr"),
                "attainable": bool(entry.get("attainable")),
                "coverage_pct": (entry.get("coverage") or {}).get("coverage_pct"),
                "coverage_n": (entry.get("coverage") or {}).get("n"),
            })
        return {
            "available": True,
            "method": payload.get("method"),
            "calibration_split": payload.get("calibration_split"),
            "evaluation_split": payload.get("evaluation_split"),
            "default_level": DEFAULT_COVERAGE_LEVEL,
            "by_cabin": by_cabin,
            "overall": overall,
            "phase3_reference": payload.get("phase3_reference") or {},
            "phase3_comparison": payload.get("phase3_vs_phase25") or {},
            "caveat": payload.get("caveat"),
            "evidence_version": evidence_version,
        }

    def ood_status(self) -> dict[str, Any]:
        profile = self.ood_profile()
        counts = profile.get("counts", {})
        pairs = counts.get("route_airline", {})
        rare = sorted([{"pair": pair, "training_rows": n}
                       for pair, n in pairs.items()
                       if 0 < n < int((profile.get("thresholds") or {})
                                      .get("rare_combination_min_rows", 30))],
                      key=lambda item: item["training_rows"])[:20]
        return {
            "available": True,
            "evidence_version": profile.get("evidence_version"),
            "known_airlines": len((profile.get("categories") or {}).get("airline", [])),
            "known_routes": len((profile.get("categories") or {}).get("route", [])),
            "known_route_airline_pairs": len(pairs),
            "rare_route_airline_pairs": sum(
                1 for n in pairs.values()
                if 0 < n < int((profile.get("thresholds") or {})
                               .get("rare_combination_min_rows", 30))),
            "numeric_bands": profile.get("numeric") or {},
            "thresholds": profile.get("thresholds") or {},
            "rare_examples": rare,
            "categories": {
                "airline": (profile.get("categories") or {}).get("airline", []),
                "cabin": (profile.get("categories") or {}).get("cabin", []),
                "city": (profile.get("categories") or {}).get("source_city", []),
            },
        }

    def segments(self, dimension: str, limit: int, offset: int) -> dict[str, Any]:
        rows = self._segment_rows(dimension)
        return {
            "dimension": dimension,
            "available_dimensions": list(SEGMENT_DIMENSIONS),
            "total": len(rows),
            "limit": limit,
            "offset": offset,
            "items": rows[offset: offset + limit],
            "evidence_version": self.overview_evidence().get("evidence_version"),
        }

    # ------------------------------------------------------------------ assessment
    def _hierarchy(self, clean: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
        route = f"{clean.get('source_city')}-{clean.get('destination_city')}"
        airline = str(clean.get("airline"))
        cabin = str(clean.get("cabin"))
        candidate_groups = {
            "route_airline_cabin": f"{route}|{airline}|{cabin}",
            "route_cabin": f"{route}|{cabin}",
            "route_airline": f"{route}|{airline}",
            "route": route,
            "airline": airline,
            "cabin": cabin,
        }
        entries: list[dict[str, Any]] = []
        selected: dict[str, Any] | None = None
        selected_level = None
        for level, group in candidate_groups.items():
            row = self._index(LEVEL_TO_DIMENSION[level]).get(group)
            entries.append({
                "level": level, "group": group,
                "n": int((row or {}).get("n") or 0), "selected": False,
            })
            if selected is None and row and int(row.get("n") or 0) >= MIN_OBSERVATIONS:
                selected = row
                selected_level = level
        if selected is not None:
            selected = {**selected, "level": selected_level}
            for entry in entries:
                if entry["level"] == selected_level:
                    entry["selected"] = True
        return entries, selected

    def _interval(self, clean: dict[str, Any], fare: float | None,
                  served: dict[str, Any] | None = None) -> dict[str, Any] | None:
        """The interval reported beside a prediction.

        When the predictor already produced bounds, those are the served interval and are reported
        verbatim, so the reliability block and the prediction card can never disagree. The Phase 25
        calibration study supplies the method and the measured per-cabin coverage for that width.
        Without served bounds (direct assessment), the Phase 25 width is used and labelled as such.
        """
        calibration = self.calibration_evidence()
        if not calibration:
            return None
        block = ((calibration.get("study") or {}).get("by_cabin") or {}).get(
            str(clean.get("cabin")))
        if not block:
            return None
        entry = block.get("levels", {}).get(f"{DEFAULT_COVERAGE_LEVEL:.2f}") or {}
        half_width = entry.get("half_width_inr")
        if half_width is None:
            return None
        payload: dict[str, Any] = {
            "level": DEFAULT_COVERAGE_LEVEL,
            "half_width_inr": half_width,
            "method": calibration.get("method", "split conformal"),
            "calibration_status": "validated",
            "measured_coverage_pct": (entry.get("coverage") or {}).get("coverage_pct"),
            "source": "phase25-calibration",
        }
        lower, upper = None, None
        if served and served.get("lower") is not None and served.get("upper") is not None:
            lower, upper = float(served["lower"]), float(served["upper"])
            payload.update({
                "source": "served-phase3-conformal",
                "half_width_inr": round((upper - lower) / 2.0, 4),
            })
        elif fare is not None:
            lower = round(max(float(fare) - float(half_width), 1.0), 2)
            upper = round(float(fare) + float(half_width), 2)
        if lower is not None and upper is not None:
            payload["lower"] = lower
            payload["upper"] = upper
        return payload

    def assess(self, clean: dict[str, Any], fare: float | None = None,
               served_interval: dict[str, Any] | None = None) -> dict[str, Any]:
        """Deterministic reliability assessment for one validated itinerary.

        ``served_interval`` carries the bounds the predictor actually returns; when present they are
        reported verbatim so the reliability block cannot contradict the prediction card.
        """
        overview = self.overview_evidence()
        profile = self.ood_profile()
        calibration = self.calibration_evidence()
        calibration_available = calibration is not None
        global_mae = (overview.get("evaluation") or {}).get("mae")

        flags = ood.evaluate_inputs(clean, profile)
        ood_summary = ood.summarize(flags)
        hierarchy, segment = self._hierarchy(clean)
        decision = decisions.reliability_decision(
            segment=segment, global_mae=global_mae, ood=ood_summary,
            calibration_available=calibration_available,
        )
        route_group = f"{clean.get('source_city')}-{clean.get('destination_city')}"
        route_row = self._index("route").get(route_group)
        route_supported = bool(
            route_row and int(route_row.get("n") or 0) >= MIN_OBSERVATIONS)
        route_context = (
            {
                "route": route_group,
                "n": route_row.get("n"),
                "mae": route_row.get("mae"),
                "bias": route_row.get("mean_residual"),
                "category": route_row.get("reliability_category"),
                "weak": route_row.get("reliability_status") == "weak",
            } if route_row else None
        )
        fallback = decisions.fallback_decision(
            assessment=decision, ood=ood_summary, calibration_available=calibration_available,
            route_supported=route_supported,
        )
        interval = self._interval(clean, fare, served_interval)
        if interval is None and calibration_available:
            fallback = {**fallback, "outcome": "CALIBRATION_UNAVAILABLE",
                        "serves_prediction": True,
                        "reason": "No calibrated width exists for this cabin."}
        return {
            "evidence_version": overview.get("evidence_version"),
            "reliability_category": decision["category"],
            "confidence_is_probability": False,
            "evidence_status": (segment or {}).get("evidence_status"),
            "calibration_status": "validated" if interval else "unavailable",
            "prediction_interval": interval,
            "segment": (
                {
                    "level": segment.get("level"),
                    "group": segment.get("group"),
                    "n": segment.get("n"),
                    "mae": segment.get("mae"),
                    "bias": segment.get("mean_residual"),
                    "coverage_pct": segment.get("coverage_pct"),
                    "reliability_status": segment.get("reliability_status"),
                } if segment else None
            ),
            "segment_hierarchy": hierarchy,
            "route_context": route_context,
            "ood": {**ood_summary, "flags": flags},
            "fallback": fallback,
            "explanation": decision["explanation"],
            "rules": decision["rules"],
        }


__all__ = ["SEGMENT_DIMENSIONS", "ReliabilityService"]
