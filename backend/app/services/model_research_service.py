"""Read-only Phase 24 research service.

The dashboard is a view over the recorded Phase 24 evidence. It reads the small JSON/CSV sidecars
produced by the study and never imports a model, deserialises a joblib artifact or trains anything.
When the evidence is missing the endpoints answer 503 instead of fabricating a result.
"""

from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from typing import Any

from backend.app.core.exceptions import ResearchDataUnavailableError

SEGMENT_DIMENSIONS = [
    "airline", "destination", "route", "source", "cabin",
    "days_left_group", "duration_group", "price_band",
]
ACTIVE_STATEMENT = (
    "Phase 3 Random Forest remains the active model. Every Phase 24 candidate is experimental and none "
    "was promoted."
)


def _float(value: Any) -> float | None:
    if value in (None, "", "None", "null", "nan"):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if number != number else number


def _int(value: Any) -> int | None:
    number = _float(value)
    return int(number) if number is not None else None


#: CSV columns that stay strings; every other value is coerced to a number when it parses as one, so
#: the JSON payload carries numbers rather than the CSV's text.
TEXT_COLUMNS = {"experiment_id", "model_label", "model_family", "stage", "status", "group"}


def _coerce_row(row: dict[str, Any]) -> dict[str, Any]:
    """CSV cells to JSON: empty cells become null, booleans become booleans, numbers stay numbers.

    An unevaluated test metric must be ``null`` in the payload, not ``""``: the schema promises
    ``number | null`` and a client should not have to special-case the empty string.
    """
    out: dict[str, Any] = {}
    for key, value in row.items():
        if value is None or value == "":
            out[key] = None
            continue
        if key in TEXT_COLUMNS:
            out[key] = value
            continue
        if value in ("True", "False"):
            out[key] = value == "True"
            continue
        try:
            out[key] = float(value)
        except (TypeError, ValueError):
            out[key] = value
    return out


def _bool(value: Any) -> bool | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


class ModelResearchService:
    """Lazily parse and cache the Phase 24 evidence once per process."""

    def __init__(self, artifacts_dir: Path):
        self.dir = Path(artifacts_dir)
        self._lock = threading.Lock()
        self._cache: dict[str, Any] = {}

    # ------------------------------------------------------------------ loading
    def _json(self, name: str) -> dict[str, Any] | None:
        with self._lock:
            if name in self._cache:
                return self._cache[name]
            path = self.dir / name
            payload: dict[str, Any] | None = None
            if path.exists():
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    payload = None
            self._cache[name] = payload
            return payload

    def _csv(self, path: Path) -> list[dict[str, Any]]:
        key = f"csv:{path.name}"
        with self._lock:
            if key in self._cache:
                return self._cache[key]
            rows: list[dict[str, Any]] = []
            if path.exists():
                try:
                    with path.open(newline="", encoding="utf-8") as handle:
                        rows = [_coerce_row(row) for row in csv.DictReader(handle)]
                except OSError:
                    rows = []
            self._cache[key] = rows
            return rows

    def _leaderboard(self) -> dict[str, Any]:
        payload = self._json("leaderboard.json")
        if not payload:
            raise ResearchDataUnavailableError(
                "Phase 24 evidence is not available",
                {"reason": "leaderboard.json is missing; run the Phase 24 study first",
                 "artifacts_dir": str(self.dir)},
            )
        return payload

    def _summary(self) -> dict[str, Any]:
        return self._json("summary.json") or {}

    def _comparison_rows(self) -> list[dict[str, Any]]:
        return self._csv(self.dir / "comparison.csv")

    # ------------------------------------------------------------------ views
    def overview(self) -> dict[str, Any]:
        board = self._leaderboard()
        summary = self._summary()
        improvement = board.get("improvement") or {}
        experiments = board.get("experiments") or []
        completed = sum(1 for item in experiments if item.get("status") == "completed")
        failed = sum(1 for item in experiments if item.get("status") not in (None, "completed"))
        available = [d for d in SEGMENT_DIMENSIONS if (self.dir / "segments" / f"{d}.csv").exists()]
        return {
            "generated_utc": board.get("generated_utc"),
            "status_active_model": board.get("status_active_model", "experimental_not_active"),
            "promotion": board.get("promotion", "NONE"),
            "active_model_unchanged": board.get("active_model_unchanged") or {},
            "frozen": self._snapshot(board.get("frozen")),
            "baseline": self._snapshot(board.get("baseline")),
            "improvement": {
                "validation_mae_delta_inr": _float(improvement.get("validation_mae_delta_inr")),
                "validation_mae_pct": _float(improvement.get("validation_mae_pct")),
                "test_mae_delta_inr": _float(improvement.get("test_mae_delta_inr")),
                "test_mae_pct": _float(improvement.get("test_mae_pct")),
                "note": improvement.get("note"),
            },
            "optional_libraries": board.get("optional_libraries") or {},
            "optimization": board.get("optimization") or {},
            "experiments_completed": _int(summary.get("completed")) if summary.get("completed") is not None else completed,
            "experiments_failed": _int(summary.get("failed")) if summary.get("failed") is not None else failed,
            "comparison_available": (self.dir / "comparison.csv").exists(),
            "segments_available": bool(available),
            "hzr_business": board.get("hzr_business") or {},
            "note": ACTIVE_STATEMENT,
        }

    @staticmethod
    def _snapshot(block: dict[str, Any] | None) -> dict[str, Any]:
        block = block or {}
        return {
            "experiment_id": block.get("experiment_id"),
            "model_label": block.get("model_label"),
            "model_family": block.get("model_family"),
            "validation": block.get("validation") or {},
            "test": block.get("test") or {},
        }

    def experiments(self, stage: str | None, family: str | None, status: str | None,
                    limit: int, offset: int) -> dict[str, Any]:
        board = self._leaderboard()
        items = [self._item(row) for row in board.get("experiments") or []]
        if stage:
            items = [item for item in items if item["stage"] == stage]
        if family:
            items = [item for item in items if item["model_family"] == family]
        if status:
            items = [item for item in items if item["status"] == status]
        total = len(items)
        return {
            "total": total, "limit": limit, "offset": offset,
            "items": items[offset: offset + limit],
            "note": "Recorded Phase 24 experiments only. Screening fits are not persisted artifacts.",
        }

    @staticmethod
    def _item(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "experiment_id": str(row.get("experiment_id")),
            "candidate_id": row.get("candidate_id"),
            "model_family": str(row.get("model_family") or "unknown"),
            "stage": str(row.get("stage") or "unknown"),
            "status": str(row.get("status") or "unknown"),
            "val_mae": _float(row.get("val_mae")),
            "test_mae": _float(row.get("test_mae")),
            "fit_seconds": _float(row.get("fit_seconds")),
            "artifact_saved": _bool(row.get("artifact_saved")),
        }

    def experiment(self, experiment_id: str) -> dict[str, Any]:
        board = self._leaderboard()
        item = next((self._item(row) for row in board.get("experiments") or []
                     if row.get("experiment_id") == experiment_id), None)
        if item is None:
            from backend.app.core.exceptions import NotFoundError
            raise NotFoundError(f"unknown Phase 24 experiment: {experiment_id}")
        comparison = next((row for row in self._comparison_rows()
                           if row.get("experiment_id") == experiment_id), None)
        movement = next((row for row in board.get("rank_movement") or []
                         if row.get("candidate_id") == item.get("candidate_id")), None)
        return {
            "experiment_id": experiment_id,
            "item": item,
            "comparison_row": comparison,
            "rank_movement": movement,
            "note": "A candidate's test metrics were produced once, after freezing on validation.",
        }

    def comparison(self, stage: str | None, family: str | None) -> dict[str, Any]:
        rows = self._comparison_rows()
        if not rows:
            raise ResearchDataUnavailableError(
                "Phase 24 comparison table is not available",
                {"reason": "comparison.csv is missing", "artifacts_dir": str(self.dir)},
            )
        filtered = [row for row in rows
                    if (not stage or row.get("stage") == stage)
                    and (not family or row.get("model_family") == family)]
        return {
            "count": len(filtered),
            "columns": list(rows[0].keys()),
            "rows": filtered,
            "ranking_rule": "lowest validation MAE, tie-break validation RMSE; test is not used to rank",
            "note": "Values are copied from the recorded Phase 24 comparison table.",
        }

    def segments(self, dimension: str, limit: int, offset: int) -> dict[str, Any]:
        if dimension not in SEGMENT_DIMENSIONS:
            from backend.app.core.exceptions import UnsupportedRequestError
            raise UnsupportedRequestError(
                f"unknown segment dimension: {dimension}",
                {"supported": SEGMENT_DIMENSIONS},
            )
        path = self.dir / "segments" / f"{dimension}.csv"
        rows = self._csv(path)
        if not rows:
            raise ResearchDataUnavailableError(
                "Phase 24 segment evidence is not available",
                {"reason": f"segments/{dimension}.csv is missing", "artifacts_dir": str(self.dir)},
            )
        available = [d for d in SEGMENT_DIMENSIONS
                     if (self.dir / "segments" / f"{d}.csv").exists()]
        items = [self._segment(row) for row in rows]
        return {
            "dimension": dimension, "available_dimensions": available,
            "count": len(items), "limit": limit, "offset": offset,
            "items": items[offset: offset + limit],
            "note": "Test-split segments of the frozen candidate; segments below the minimum sample are "
                    "flagged, not hidden.",
        }

    @staticmethod
    def _segment(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "group": str(row.get("group") or "unknown"),
            "n": _int(row.get("n")) or 0,
            "sufficient_sample": _bool(row.get("sufficient_sample")),
            "mae": _float(row.get("mae")),
            "rmse": _float(row.get("rmse")),
            "bias": _float(row.get("bias")),
            "mape_pct": _float(row.get("mape_pct")),
            "p90_abs_error": _float(row.get("p90_abs_error")),
            "median_actual": _float(row.get("median_actual")),
            "median_predicted": _float(row.get("median_predicted")),
        }

    def leaderboard(self) -> dict[str, Any]:
        board = self._leaderboard()
        improvement = board.get("improvement") or {}
        return {
            "generated_utc": board.get("generated_utc"),
            "status_active_model": board.get("status_active_model", "experimental_not_active"),
            "promotion": board.get("promotion", "NONE"),
            "active_model_unchanged": board.get("active_model_unchanged") or {},
            "frozen": self._snapshot(board.get("frozen")),
            "baseline": self._snapshot(board.get("baseline")),
            "improvement": {
                "validation_mae_delta_inr": _float(improvement.get("validation_mae_delta_inr")),
                "validation_mae_pct": _float(improvement.get("validation_mae_pct")),
                "test_mae_delta_inr": _float(improvement.get("test_mae_delta_inr")),
                "test_mae_pct": _float(improvement.get("test_mae_pct")),
                "note": improvement.get("note"),
            },
            "ranking": board.get("ranking") or [],
            "rank_movement": board.get("rank_movement") or [],
            "optimization": board.get("optimization") or {},
            "optional_libraries": board.get("optional_libraries") or {},
            "hzr_business": board.get("hzr_business") or {},
            "artifacts": board.get("artifacts") or {},
            "note": ACTIVE_STATEMENT,
        }
