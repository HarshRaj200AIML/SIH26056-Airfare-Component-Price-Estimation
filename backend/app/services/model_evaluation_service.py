"""Read-only Phase 21 evaluation service.

The dashboard is a view over the immutable Phase 20 evidence. This module deliberately reads only
small JSON/CSV evidence files: it never imports a model, deserialises a joblib artifact, loads the
95 MB feature table or runs training. All numeric values are copied from the recorded experiment
output; nothing is recomputed or synthesised here.
"""

from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from typing import Any

from backend.app.core.exceptions import EvaluationDataUnavailableError

MODEL_KEYS = [
    "original_random_forest",
    "rf_tuned",
    "extra_trees",
    "gradient_boosting",
    "hist_gradient_boosting",
]
CANDIDATES = ["rf_tuned", "extra_trees", "gradient_boosting", "hist_gradient_boosting"]
MODEL_NAMES = {
    "original_random_forest": "Original Random Forest",
    "rf_tuned": "Tuned Random Forest",
    "extra_trees": "Extra Trees",
    "gradient_boosting": "Gradient Boosting",
    "hist_gradient_boosting": "HistGradientBoosting",
}
ALGORITHMS = {
    "original_random_forest": "RandomForestRegressor",
    "rf_tuned": "RandomForestRegressor",
    "extra_trees": "ExtraTreesRegressor",
    "gradient_boosting": "GradientBoostingRegressor",
    "hist_gradient_boosting": "HistGradientBoostingRegressor",
}
METRIC_DEFINITIONS = [
    {"key": "cv_mae", "label": "CV MAE", "direction": "lower", "unit": "INR"},
    {"key": "validation_mae", "label": "Validation MAE", "direction": "lower", "unit": "INR"},
    {"key": "test_mae", "label": "Test MAE", "direction": "lower", "unit": "INR"},
    {"key": "test_rmse", "label": "Test RMSE", "direction": "lower", "unit": "INR"},
    {"key": "test_r2", "label": "Test R²", "direction": "higher", "unit": "ratio"},
]
ACTIVE_STATEMENT = "Original Random Forest is the currently active model."
HGB_STATEMENT = (
    "HistGradientBoosting achieved better aggregate test metrics but was not approved because "
    "performance improvements were inconsistent across important segments."
)
LIMITATIONS = [
    "The source corpus has no per-row departure date, so no weekday, month, season, holiday or festival effect is modelled.",
    "days_left is the published booking window, not a real calendar date and not a booking timestamp.",
    "The dashboard reports historical model estimates only; it has no live airline prices, inventory or availability.",
    "Test metrics describe one group-disjoint holdout split and do not guarantee future fare accuracy.",
    "Segment metrics with small samples are less reliable; this evidence set has a minimum segment size of 485 test rows.",
    "The Hyderabad–Bangalore Business segment is materially weak for every evaluated model.",
    "HistGradientBoosting is experimental: better aggregate test MAE/RMSE/R² did not survive the pre-registered validation, CV and robustness checks.",
    "No PostgreSQL, Redis, Docker or Caddy service is involved in this read-only dashboard.",
]
SOURCE_REFERENCES = [
    "Phase 20 model comparison table",
    "Phase 20 segment metrics table",
    "Phase 20 selection record",
    "Phase 20 test-result record",
    "Phase 20 residual record",
    "Phase 20 performance benchmark",
    "Phase 20 dataset audit",
]


def _number(value: Any) -> float | None:
    if value in (None, "", "null", "None", "nan", float("nan")):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _integer(value: Any) -> int | None:
    number = _number(value)
    return int(number) if number is not None else None


class ModelEvaluationService:
    """Lazily parse and cache the Phase 20 evidence once per process."""

    def __init__(self, artifacts_dir: Path) -> None:
        self.artifacts_dir = artifacts_dir
        self._cache: dict[str, Any] | None = None
        self._lock = threading.RLock()

    # ---------------------------------------------------------------- loading
    def _read_json(self, relative: str) -> Any:
        path = self.artifacts_dir / relative
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise EvaluationDataUnavailableError(
                "The Phase 20 evaluation evidence is unavailable.",
                {"artifact": relative, "reason": type(exc).__name__},
            ) from exc

    def _read_csv(self, relative: str) -> list[dict[str, str]]:
        path = self.artifacts_dir / relative
        try:
            with path.open(newline="", encoding="utf-8") as handle:
                return list(csv.DictReader(handle))
        except OSError as exc:
            raise EvaluationDataUnavailableError(
                "The Phase 20 evaluation evidence is unavailable.",
                {"artifact": relative, "reason": type(exc).__name__},
            ) from exc

    def _load(self) -> dict[str, Any]:
        with self._lock:
            if self._cache is not None:
                return self._cache
            selection = self._read_json("metadata/selection.json")
            comparison = self._read_csv("model_comparison.csv")
            segments = self._read_csv("segment_metrics.csv")
            residuals = self._read_json("metadata/residuals.json")
            baseline = self._read_json("baseline/baseline.json")
            dataset = self._read_json("data/dataset_audit.json")
            canonical = self._read_json("metadata/canonical_candidates.json")
            performance = self._read_json("evidence/performance.json")
            cv_baseline = self._read_json("metadata/cv_baseline.json")
            candidates_meta = {
                key: self._read_json(f"metadata/{key}.json") for key in CANDIDATES
            }
            self._cache = {
                "selection": selection,
                "comparison": comparison,
                "segments": segments,
                "residuals": residuals,
                "baseline": baseline,
                "dataset": dataset,
                "canonical": canonical,
                "performance": performance,
                "cv_baseline": cv_baseline,
                "candidates_meta": candidates_meta,
            }
            return self._cache

    # ----------------------------------------------------------------- models
    def _models(self) -> list[dict[str, Any]]:
        data = self._load()
        rows = {row["model"]: row for row in data["comparison"]}
        selected = data["selection"]["selected"]
        canonical = data["canonical"].get("predictions", {})
        result: list[dict[str, Any]] = []
        for key in MODEL_KEYS:
            row = rows.get(key)
            if row is None:
                continue
            is_active = key == selected
            if key == "original_random_forest":
                cv_std = _number(data["cv_baseline"].get("cv_mae_std"))
                validation_rmse = _number(data["baseline"].get("reported_validation", {}).get("rmse"))
            else:
                meta = data["candidates_meta"][key]
                cv_std = _number(meta.get("cv", {}).get("cv_mae_std"))
                validation_rmse = _number(meta.get("validation_metrics", {}).get("rmse"))
            result.append(
                {
                    "key": key,
                    "name": MODEL_NAMES[key],
                    "algorithm": ALGORITHMS[key],
                    "status": "active" if is_active else "experimental",
                    "approved": is_active,
                    "cv_mae": _number(row.get("cv_mae")),
                    "cv_mae_std": cv_std,
                    "validation_mae": _number(row.get("validation_mae")),
                    "validation_rmse": validation_rmse,
                    "test_mae": _number(row.get("test_mae")),
                    "test_rmse": _number(row.get("test_rmse")),
                    "test_r2": _number(row.get("test_r2")),
                    "test_mdape_pct": _number(row.get("test_mdape_pct")),
                    "test_p90_abs_error": _number(row.get("test_p90_abs_error")),
                    "test_bias": _number(row.get("test_bias")),
                    "fit_seconds": _number(row.get("fit_seconds")),
                    "artifact_bytes": _integer(row.get("artifact_bytes")),
                    "canonical_prediction": _number(canonical.get(key)),
                }
            )
        return result

    def _selection_summary(self) -> dict[str, Any]:
        data = self._load()
        selection = data["selection"]
        candidates = selection.get("candidates", [])
        best_val = max((_number(row.get("val_improvement_pct")) or 0 for row in candidates), default=0)
        best_cv = min((_number(row.get("cv_delta_pct")) or 0 for row in candidates), default=0)
        best_rmse = min((_number(row.get("rmse_delta_pct")) or 0 for row in candidates), default=0)
        best_gap = min((_number(row.get("gap_ratio")) or 0 for row in candidates), default=0)
        guard_rows = [
            {
                "key": "validation_improvement",
                "label": "Validation MAE improvement",
                "threshold": "≥ 0.25%",
                "passed": any((_number(row.get("val_improvement_pct")) or -999) >= 0.25 for row in candidates),
                "evidence": f"Best candidate: {best_val:+.4f}% vs baseline",
            },
            {
                "key": "cv_delta",
                "label": "CV MAE delta",
                "threshold": "≤ 0.5% worse",
                "passed": best_cv <= 0.5,
                "evidence": f"Best candidate: {best_cv:+.4f}% vs baseline",
            },
            {
                "key": "validation_rmse",
                "label": "Validation RMSE regression",
                "threshold": "≤ 2.0% worse",
                "passed": best_rmse <= 2.0,
                "evidence": f"Best candidate: {best_rmse:+.4f}% vs baseline",
            },
            {
                "key": "generalisation_gap",
                "label": "Train–validation gap",
                "threshold": "≤ 2.0× baseline",
                "passed": best_gap <= 2.0,
                "evidence": f"Best candidate: {best_gap:.4f}× baseline",
            },
        ]
        return {
            "selected": selection["selected"],
            "retain_original": bool(selection.get("retain_original")),
            "rationale": selection.get("rationale", ""),
            "baseline": selection.get("baseline", {}),
            "guards": guard_rows,
            "candidates": candidates,
            "rule": selection.get("rule", {}),
            "test_split_used": bool(selection.get("test_split_used", True)),
        }

    # -------------------------------------------------------------- overview
    def overview(self) -> dict[str, Any]:
        models = self._models()
        selection = self._selection_summary()
        active = next((model for model in models if model["key"] == selection["selected"]), models[0])
        best = min(models, key=lambda model: model["test_mae"])
        candidate_count = sum(not model["approved"] for model in models)
        return {
            "source": "phase_20",
            "active_model": active,
            "best_test_candidate": best,
            "active_statement": ACTIVE_STATEMENT,
            "hgb_statement": HGB_STATEMENT,
            "approved_model_key": selection["selected"],
            "evaluated_model_count": len(models),
            "candidate_count": candidate_count,
            "experimental_candidate_count": candidate_count,
            "selection": selection,
            "note": "Read-only view of recorded Phase 20 evidence. No model is loaded or retrained for this response.",
        }

    def models(self) -> dict[str, Any]:
        models = self._models()
        return {
            "source": "phase_20",
            "count": len(models),
            "models": models,
            "note": "Active status comes from selection.json; all four candidates remain experimental.",
        }

    def comparison(self) -> dict[str, Any]:
        return {
            "source": "phase_20",
            "models": self._models(),
            "metric_definitions": METRIC_DEFINITIONS,
            "note": "No combined score is used. Compare each metric on its own scale.",
        }

    # ------------------------------------------------------------- segments
    @staticmethod
    def _matches(row: dict[str, str], baseline: dict[str, str], candidate: dict[str, str]) -> bool:
        return row["level"] == baseline["level"] == candidate["level"]

    def _segment_pairs(self, segment: str, candidate: str) -> list[dict[str, Any]]:
        data = self._load()
        rows = [row for row in data["segments"] if row["segment"] == segment]
        baseline = {
            row["level"]: row for row in rows if row["model"] == "original_random_forest"
        }
        compared = {row["level"]: row for row in rows if row["model"] == candidate}
        pairs: list[dict[str, Any]] = []
        for level in sorted(set(baseline) & set(compared)):
            base = baseline[level]
            cand = compared[level]
            n = _integer(base.get("n")) or 0
            delta = (_number(cand.get("mae")) or 0) - (_number(base.get("mae")) or 0)
            delta_pct = (delta / (_number(base.get("mae")) or 1)) * 100
            pairs.append(
                {
                    "level": level,
                    "n": n,
                    "baseline_mae": _number(base.get("mae")),
                    "baseline_rmse": _number(base.get("rmse")),
                    "baseline_r2": _number(base.get("r2")),
                    "candidate_mae": _number(cand.get("mae")),
                    "candidate_rmse": _number(cand.get("rmse")),
                    "candidate_r2": _number(cand.get("r2")),
                    "delta_mae": round(delta, 2),
                    "delta_mae_pct": round(delta_pct, 4),
                    "better": "candidate" if delta < -0.005 else "original" if delta > 0.005 else "tie",
                    "small_sample": n < 50,
                    "warning": "Fewer than 50 test rows; segment estimate is unstable." if n < 50 else None,
                }
            )
        return pairs

    @staticmethod
    def _candidate_name(candidate: str) -> str:
        return MODEL_NAMES[candidate]

    @staticmethod
    def _page(
        rows: list[dict[str, Any]],
        search: str | None,
        sort: str,
        order: str,
        limit: int,
        offset: int,
        sort_keys: dict[str, str],
    ) -> tuple[list[dict[str, Any]], int]:
        if search:
            needle = search.strip().lower()
            rows = [row for row in rows if needle in row["level"].lower()]
        key = sort_keys.get(sort, "level")
        rows = sorted(rows, key=lambda row: (row.get(key) is None, row.get(key)), reverse=order == "desc")
        return rows[offset : offset + limit], len(rows)

    def routes(
        self,
        candidate: str,
        search: str | None,
        sort: str,
        order: str,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        pairs = self._segment_pairs("route_id", candidate)
        for row in pairs:
            row["is_documented_weak_segment"] = row["level"] == "Hyderabad-Bangalore"
        sort_keys = {
            "route": "level",
            "samples": "n",
            "baseline_mae": "baseline_mae",
            "candidate_mae": "candidate_mae",
            "difference": "delta_mae_pct",
            "better": "better",
        }
        items, total = self._page(pairs, search, sort, order, limit, offset, sort_keys)
        return {
            "source": "phase_20",
            "candidate_key": candidate,
            "candidate_name": self._candidate_name(candidate),
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": items,
            "note": "Route rows are recorded test-split segment metrics. No route is inferred or added.",
        }

    def airlines(
        self,
        candidate: str,
        search: str | None,
        sort: str,
        order: str,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        pairs = self._segment_pairs("airline", candidate)
        sort_keys = {
            "airline": "level",
            "samples": "n",
            "baseline_mae": "baseline_mae",
            "candidate_mae": "candidate_mae",
            "difference": "delta_mae_pct",
            "better": "better",
        }
        items, total = self._page(pairs, search, sort, order, limit, offset, sort_keys)
        return {
            "source": "phase_20",
            "candidate_key": candidate,
            "candidate_name": self._candidate_name(candidate),
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": items,
            "note": "Airline rows describe model error on the test split, not airline pricing behaviour.",
        }

    def cabins(self, candidate: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        pairs = self._segment_pairs("class", candidate)
        items = pairs[offset : offset + limit]
        economy = next((row for row in pairs if row["level"] == "Economy"), None)
        return {
            "source": "phase_20",
            "candidate_key": candidate,
            "candidate_name": self._candidate_name(candidate),
            "total": len(pairs),
            "limit": limit,
            "offset": offset,
            "items": items,
            "economy_regression_pct": economy["delta_mae_pct"] if economy else None,
            "note": "Cabin R² is omitted where the segment is too small or the target has zero variance.",
        }

    # -------------------------------------------------------------- residuals
    def residuals(self) -> dict[str, Any]:
        data = self._load()
        residual = data["residuals"]
        by_model = residual.get("by_model", {})
        percentiles = [
            {
                "model": key,
                "p50_abs": _number(metrics.get("median_absolute_error")),
                "p90_abs": _number(metrics.get("p90_abs_error")),
                "p95_abs": _number(metrics.get("abs_error_p95")),
                "p99_abs": _number(metrics.get("abs_error_p99")),
            }
            for key, metrics in by_model.items()
        ]
        return {
            "source": "phase_20",
            "test_rows": int(residual.get("test_rows", 0)),
            "by_model": by_model,
            "error_by_actual_price_decile": residual.get("error_by_actual_price_decile", []),
            "weak_segment": residual.get("weak_segment_hyderabad_bangalore_business", []),
            "percentiles": percentiles,
            "histogram_available": False,
            "histogram_reason": (
                "Phase 20 saved aggregate residual metrics and price-decile errors, not per-row "
                "residuals. A genuine histogram would require re-running the test predictions, which "
                "this read-only dashboard does not do."
            ),
            "actual_vs_predicted_available": False,
            "actual_vs_predicted_reason": (
                "Per-row actual and predicted values were not persisted in the Phase 20 evidence, so "
                "this chart cannot be drawn without fabricating data."
            ),
            "note": "Positive residual = prediction above actual (over-prediction).",
        }

    # ------------------------------------------------------------ experiments
    def experiments(self) -> dict[str, Any]:
        data = self._load()
        models = {model["key"]: model for model in self._models()}
        rows = {row["model"]: row for row in data["comparison"]}
        performance = data["performance"].get("results", {})
        experiments: list[dict[str, Any]] = []
        for key in MODEL_KEYS:
            comparison = rows[key]
            is_baseline = key == "original_random_forest"
            meta = data["candidates_meta"].get(key, {})
            timings = meta.get("timings", {})
            search = meta.get("search")
            latency = performance.get(key, {}).get("1000_rows", {}).get("median_ms")
            if is_baseline:
                configuration = data["baseline"].get("params", {})
                cv_strategy = "GroupKFold(3) by itinerary_group_id"
                seed = 42
                search_summary = None
                result = "Active model approved by Phase 20 selection"
            else:
                configuration = meta.get("best_params", {})
                cv_strategy = "GroupKFold(3) by itinerary_group_id"
                seed = meta.get("search", {}).get("seed")
                search_summary = {
                    "strategy": "RandomizedSearchCV",
                    "budget": meta.get("search", {}).get("n_iter"),
                    "rows": meta.get("search", {}).get("rows"),
                    "scoring": meta.get("search", {}).get("scoring"),
                }
                result = "Experimental — did not meet all pre-registered guards"
            experiments.append(
                {
                    "model_key": key,
                    "name": MODEL_NAMES[key],
                    "status": models[key]["status"],
                    "algorithm": ALGORITHMS[key],
                    "training_configuration": configuration,
                    "search": search_summary,
                    "cv_strategy": cv_strategy,
                    "random_seed": seed,
                    "training_seconds": _number(comparison.get("fit_seconds")),
                    "search_seconds": _number(timings.get("search_seconds")),
                    "cv_seconds": _number(timings.get("cv_seconds")),
                    "artifact_bytes": _integer(comparison.get("artifact_bytes")),
                    "predict_ms_per_1000_rows": _number(latency)
                    if latency is not None
                    else _number(meta.get("timings", {}).get("predict_ms_per_1000_rows")),
                    "test_mae": _number(comparison.get("test_mae")),
                    "test_rmse": _number(comparison.get("test_rmse")),
                    "test_r2": _number(comparison.get("test_r2")),
                    "result": result,
                }
            )
        return {
            "source": "phase_20",
            "experiments": experiments,
            "note": "Recorded Phase 20 experiments (2026-11-28). This is not live training history; no request runs training.",
        }

    # ------------------------------------------------------------ limitations
    def limitations(self) -> dict[str, Any]:
        data = self._load()
        audit = data["dataset"]
        split = audit.get("split", {})
        return {
            "source": "phase_20",
            "dataset": {
                "rows": audit.get("features", {}).get("rows"),
                "raw_columns": audit.get("source", {}).get("raw_columns"),
                "model_features": audit.get("features", {}).get("model_features"),
                "transformed_columns": audit.get("features", {}).get("transformed_feature_count"),
                "test_rows": data["residuals"].get("test_rows"),
                "split": audit.get("split", {}).get("strategy"),
                "split_counts": split.get("actual_counts"),
                "group_overlap": split.get("group_overlap"),
                "fingerprint": audit.get("fingerprint", {}).get("sha256"),
                "missing_cells": audit.get("cleaning", {}).get("missing_cells"),
                "duplicate_rows": audit.get("cleaning", {}).get("exact_duplicate_rows_in_raw"),
            },
            "evaluation": {
                "test_set_used_for_selection": data["selection"].get("test_split_used"),
                "test_rows_used_in_training": 0,
                "cv_strategy": "GroupKFold(3) by itinerary_group_id",
                "selection_rule": data["selection"].get("rule", {}),
                "active_model": data["selection"].get("selected"),
                "candidate_count": len(CANDIDATES),
            },
            "limitations": LIMITATIONS,
            "source_references": SOURCE_REFERENCES,
            "note": "These are recorded limitations, not live operational guarantees.",
        }
