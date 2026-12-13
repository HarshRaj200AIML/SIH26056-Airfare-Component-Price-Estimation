"""Read-only Phase 26 temporal-intelligence service.

Loads the precomputed evidence once (``artifacts/phase_26``) and answers filtered reads. No model is
loaded, nothing is written and no computation touches the full corpus per request, so an API call
cannot become an expensive prediction loop.

A missing artifact raises :class:`TemporalEvidenceUnavailable`, which the route layer maps to 503:
the dashboard then shows its error state instead of invented numbers.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .temporal_intelligence.stats import MIN_OBSERVATIONS

ROUTE_SORTS = {"route", "n", "median", "p25", "p75", "mae", "evidence"}
AIRLINE_SORTS = {"airline", "n", "median", "p25", "p75", "mae"}

_EVIDENCE_ORDER = {"insufficient": 0, "limited": 1, "moderate": 2, "strong": 3}


def _redact_paths(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "[redacted]" if key.lower().endswith("path") else _redact_paths(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_paths(item) for item in value]
    return value


class TemporalEvidenceUnavailable(RuntimeError):
    """The precomputed Phase 26 evidence is absent or unreadable."""


def _evidence_status(n: int) -> str:
    if n < MIN_OBSERVATIONS:
        return "insufficient"
    if n < 100:
        return "limited"
    if n < 500:
        return "moderate"
    return "strong"


class TemporalIntelligenceService:
    def __init__(self, artifacts_dir: Path) -> None:
        self.artifacts_dir = Path(artifacts_dir)
        self._cache: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------ loading
    def _artifact(self, name: str) -> dict[str, Any]:
        if name in self._cache:
            return self._cache[name]
        path = self.artifacts_dir / f"{name}.json"
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise TemporalEvidenceUnavailable(
                f"Phase 26 evidence '{name}' is unavailable; run backend/scripts/phase26/run_phase26.py"
            ) from exc
        if not isinstance(payload, dict):
            raise TemporalEvidenceUnavailable(f"Phase 26 evidence '{name}' has an unexpected shape")
        safe_payload = _redact_paths(payload)
        self._cache[name] = safe_payload
        return safe_payload

    # ------------------------------------------------------------------ reads
    def overview(self) -> dict[str, Any]:
        return self._artifact("overview")

    def data_limitations(self) -> dict[str, Any]:
        return self._artifact("data_limitations")

    def cabins(self) -> dict[str, Any]:
        return self._artifact("cabins")

    def forecast_research(self) -> dict[str, Any]:
        payload = self._artifact("forecast_research")
        return {
            **payload,
            "active_model_note": (
                "The Phase 3 Random Forest serves every prediction; no Phase 26 experiment is "
                "promoted or loaded by the API."
            ),
        }

    def fare_distribution(self, cabin: str | None = None) -> dict[str, Any]:
        payload = self._artifact("fare_distribution")
        if cabin is None:
            return payload
        match = next((row for row in payload["by_cabin"]
                      if str(row["cabin"]).lower() == cabin.lower()), None)
        if match is None:
            raise KeyError(cabin)
        return {**payload, "overall": match, "applied_filter": {"cabin": match["cabin"]}}

    def booking_windows(self, cabin: str | None = None,
                        airline: str | None = None) -> dict[str, Any]:
        if cabin and airline:
            raise ValueError("cabin and airline filters cannot be combined")
        payload = self._artifact("booking_windows")
        applied = {"cabin": None, "airline": None}
        selected: dict[str, Any] | None = None
        if cabin:
            match = next((row for row in payload["by_cabin"]
                          if str(row["cabin"]).lower() == cabin.lower()), None)
            if match is None:
                raise KeyError(cabin)
            applied["cabin"] = match["cabin"]
            selected = {"dimension": "cabin", **match}
        elif airline:
            match = next((row for row in payload["by_airline"]
                          if str(row["airline"]).lower() == airline.lower()), None)
            if match is None:
                raise KeyError(airline)
            applied["airline"] = match["airline"]
            selected = {"dimension": "airline", **match}
        return {
            **payload,
            "buckets": selected["buckets"] if selected else payload["buckets"],
            "selected": ({key: value for key, value in selected.items() if key != "buckets"}
                         if selected else None),
            "applied_filter": applied,
        }

    # ------------------------------------------------------------------ routes
    def routes(self, *, search: str | None = None, sort: str = "mae", order: str = "desc",
               limit: int = 50, offset: int = 0) -> dict[str, Any]:
        payload = self._artifact("routes")
        items = [self._route_row(row) for row in payload["items"]]
        if search:
            needle = search.strip().lower()
            items = [row for row in items
                     if needle in row["route_id"].lower()
                     or needle in row["source_city"].lower()
                     or needle in row["destination_city"].lower()]
        items.sort(key=lambda row: self._route_sort_key(row, sort), reverse=order == "desc")
        window = items[offset:offset + limit]
        return {
            "total": len(items),
            "limit": limit,
            "offset": offset,
            "items": window,
            "note": payload["note"],
            "sort": sort,
            "order": order,
        }

    def route_detail(self, source: str, destination: str) -> dict[str, Any] | None:
        route_id = f"{source.strip()}-{destination.strip()}"
        for row in self._artifact("routes")["items"]:
            if row["route_id"].lower() == route_id.lower():
                return {
                    **self._route_row(row),
                    "available": True,
                    "note": (
                        "Recorded fares for this directional route. Historical medians are not "
                        "bookable prices and the route's Phase 25 reliability disclosure is included."
                    ),
                }
        return None

    def _route_row(self, row: dict[str, Any]) -> dict[str, Any]:
        return {**row, "evidence_status": row.get("evidence_status")
                or _evidence_status(int(row["n"]))}

    def _route_sort_key(self, row: dict[str, Any], sort: str) -> Any:
        if sort == "route":
            return row["route_id"]
        if sort == "evidence":
            return _EVIDENCE_ORDER.get(str(row["evidence_status"]), 0)
        if sort == "mae":
            reliability = row.get("reliability") or {}
            return reliability.get("mae") if reliability.get("mae") is not None else -1.0
        return row.get(sort) if row.get(sort) is not None else -1.0

    # ------------------------------------------------------------------ airlines
    def airlines(self, *, cabin: str | None = None, sort: str = "n",
                 order: str = "desc") -> dict[str, Any]:
        payload = self._artifact("airlines")
        items = payload["items"]
        if cabin:
            def key(row: dict[str, Any]) -> float | None:
                block = next((entry for entry in row["cabins"]
                              if str(entry["cabin"]).lower() == cabin.lower()), None)
                return block["median"] if block else None

            if all(key(row) is None for row in items):
                raise KeyError(cabin)
            if sort == "n":
                sort = "median"
        else:
            def key(row: dict[str, Any]) -> float | None:
                return row.get("n")

        items = sorted(items, key=lambda row: (key(row) is None, key(row) or 0.0),
                       reverse=order == "desc")
        return {
            "total": len(items),
            "items": items,
            "comparison_note": payload["comparison_note"],
            "reference_median_by_cabin": payload["reference_median_by_cabin"],
            "applied_filter": {"cabin": cabin},
        }

    # ------------------------------------------------------------------ experiments
    def experiments(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        payload = self._artifact("experiments")
        items = payload["experiments"]
        return {
            "generated_utc": payload.get("generated_utc"),
            "seed": payload.get("seed"),
            "sample_rows": payload.get("sample_rows"),
            "total": len(items),
            "items": items[offset:offset + limit],
            "active_model": "Phase 3 Random Forest",
            "promotion_policy": (
                "experimental_not_active: every Phase 26 model is a research artifact and none is "
                "served or promoted automatically"
            ),
        }


__all__ = [
    "AIRLINE_SORTS",
    "ROUTE_SORTS",
    "TemporalEvidenceUnavailable",
    "TemporalIntelligenceService",
]
