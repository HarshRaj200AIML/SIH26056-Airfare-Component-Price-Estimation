"""Model integration — one loader, one compatibility check, one long-lived predictor.

This service is the only place that touches the Phase 3 artefacts. It delegates every transformation
to `src.inference.predict.FarePredictor`, so the API can never drift from the training pipeline.
"""

from __future__ import annotations

import csv
import threading
import time
from pathlib import Path
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import ModelUnavailableError
from backend.app.core.logging import get_logger
from backend.app.utils.validators import STOP_LABELS

log = get_logger("model")

REQUIRED_PIPELINE_STEPS = ("prep", "model")


class ModelService:
    """Holds the loaded predictor and the artefacts' metadata for the process lifetime."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.predictor: Any | None = None
        self.status: str = "not_loaded"  # not_loaded | ready | failed
        self.error: str | None = None
        # Full loader message stays internal (logs); the API reports only the exception type, so a
        # filesystem path can never appear in a prediction error or health payload.
        self.error_detail: str | None = None
        self.load_seconds: float = 0.0
        self.version_match: bool | None = None
        self.compatibility_notes: list[str] = []
        self._lock = threading.Lock()

    # -------------------------------------------------------------------- load
    def load(self) -> None:
        """Load and validate the artefacts. Raises ModelUnavailableError on failure."""
        started = time.perf_counter()
        try:
            from src.inference.predict import FarePredictor

            predictor = FarePredictor(self.settings.model_dir)
            self._validate_compatibility(predictor)
            self._optimise_for_serving(predictor)
            self.predictor = predictor
            self.status = "ready"
            self.error = None
            self.error_detail = None
            self.version_match = (
                predictor.metadata.get("model_version") == self.settings.expected_model_version
            )
            if not self.version_match:
                note = (
                    f"loaded model version {predictor.metadata.get('model_version')!r} does not "
                    f"match EXPECTED_MODEL_VERSION {self.settings.expected_model_version!r}"
                )
                self.compatibility_notes.append(note)
                log.warning("model_version_mismatch %s", note)
            log.info(
                "model_loaded version=%s family=%s in %.2fs",
                predictor.metadata.get("model_version"),
                predictor.metadata.get("family"),
                time.perf_counter() - started,
            )
        except ModelUnavailableError:
            raise
        except Exception as exc:
            self.status = "failed"
            self.error = type(exc).__name__
            self.error_detail = f"{type(exc).__name__}: {exc}"
            log.exception("model_load_failed")
            raise ModelUnavailableError(
                "The prediction model could not be loaded.", {"reason": self.error}
            ) from exc
        finally:
            self.load_seconds = round(time.perf_counter() - started, 3)

    def _optimise_for_serving(self, predictor: Any) -> None:
        """Serve one row at a time, so per-tree thread batching is pure overhead.

        ``n_jobs`` controls threading only — it never changes a fitted forest's predictions. Measured
        on this environment: one-row ``predict`` went from ~35.8 ms (n_jobs=2) to a few ms (n_jobs=1).
        The Phase 3 artefact itself is untouched; this only affects this process.
        """
        model = predictor.pipeline.named_steps.get("model")
        current = getattr(model, "n_jobs", None)
        if current not in (None, 1):
            try:
                model.set_params(n_jobs=1)
            except ValueError:
                model.n_jobs = 1
            self.compatibility_notes.append(
                f"model.n_jobs adjusted from {current} to 1 for single-row serving latency"
            )
            log.info("serving_tuning n_jobs %s -> 1 (single-row latency)", current)

    def _validate_compatibility(self, predictor: Any) -> None:
        """Structural checks: artefacts agree with the inference contract, or we refuse to serve."""
        from src.models.feature_spec import MODEL_FEATURES

        pipeline = getattr(predictor, "pipeline", None)
        if pipeline is None or not hasattr(pipeline, "named_steps"):
            raise ValueError("artefact is not a scikit-learn Pipeline")
        missing = [step for step in REQUIRED_PIPELINE_STEPS if step not in pipeline.named_steps]
        if missing:
            raise ValueError(f"pipeline is missing required step(s): {missing}")

        schema = predictor.schema
        declared = list(schema.get("numeric_features", [])) + list(
            schema.get("categorical_features", [])
        )
        if sorted(declared) != sorted(MODEL_FEATURES):
            raise ValueError("feature_schema.json does not match MODEL_FEATURES in src/models")
        for key in ("airline", "source_city", "destination_city", "class"):
            if not schema.get("categories", {}).get(key):
                raise ValueError(f"feature_schema.json has no categories for {key!r}")

        conformal = predictor.conformal
        if conformal is not None and not conformal.get("half_width_by_cabin"):
            self.compatibility_notes.append(
                "conformal artefact has no per-cabin widths; a global width will be used"
            )

    # ------------------------------------------------------------------- state
    @property
    def ready(self) -> bool:
        return self.status == "ready" and self.predictor is not None

    def ensure_ready(self) -> Any:
        if not self.ready:
            raise ModelUnavailableError(
                "The prediction model is not available.",
                {"status": self.status, "reason": self.error or "model not loaded"},
            )
        return self.predictor

    def status_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": self.status,
            "loaded": self.ready,
            "load_seconds": self.load_seconds,
            "version_match": self.version_match,
        }
        if self.ready:
            payload["version"] = self.predictor.metadata.get("model_version")
            payload["name"] = self.predictor.metadata.get("display_name", "Random Forest")
            payload["conformal_intervals"] = self.predictor.conformal is not None
        if self.error:
            payload["error"] = self.error
        return payload

    # ---------------------------------------------------------------- predict
    def predict(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Delegate to the Phase 3 predictor (validation + features + interval)."""
        predictor = self.ensure_ready()
        with self._lock:  # sklearn predict is thread-safe, but keep one reference stable
            return predictor.predict(payload)

    # ---------------------------------------------------------------- catalog
    def catalog(self) -> dict[str, Any]:
        predictor = self.ensure_ready()
        schema = predictor.schema
        categories = schema["categories"]
        routes = []
        for route_id in categories["route_id"]:
            source, _, destination = route_id.partition("-")
            routes.append(
                {"route_id": route_id, "source_city": source, "destination_city": destination}
            )
        conformal = predictor.conformal or {}
        widths = conformal.get("half_width_by_cabin", {})
        coverage = conformal.get("coverage_by_cabin", {})
        cabins = [
            {
                "cabin": cabin,
                "interval_half_width_inr": widths.get(cabin),
                "measured_coverage_pct": coverage.get(cabin, {}).get("coverage_pct"),
            }
            for cabin in categories["class"]
        ]
        return {
            "airlines": list(categories["airline"]),
            "cities": list(categories["source_city"]),
            "routes": routes,
            "cabins": cabins,
            "stops": list(STOP_LABELS),
            "days_left": schema["numeric_support"]["days_left"],
            "duration_minutes": schema["numeric_support"]["duration_minutes"],
        }

    # ------------------------------------------------------------- model info
    def model_info(self) -> dict[str, Any]:
        predictor = self.ensure_ready()
        meta = predictor.metadata
        schema = predictor.schema
        conformal = predictor.conformal or {}
        training = meta.get("training", {})
        metrics = meta.get("metrics", {})
        weaknesses = self._known_weaknesses()

        return {
            "name": meta.get("display_name", "Random Forest"),
            "version": meta.get("model_version", "unknown"),
            "family": meta.get("family", "bagging"),
            "target": schema.get("target", "price"),
            "selection_rule": meta.get("selection", {}).get("rule", "lowest validation MAE"),
            "dataset": {
                "name": "Phase 2 audited feature table (public Indian domestic fares, CC0)",
                "rows": training.get("train_rows", 0)
                + training.get("validation_rows", 0)
                + training.get("test_rows", 0),
                "features": training.get("features", len(schema.get("all_model_features", []))),
                "airlines": len(schema["categories"]["airline"]),
                "routes": len(schema["categories"]["route_id"]),
                "booking_window": "days_left 1–49 (no departure date or booking timestamp exists)",
                "cabins": "Economy (206,666 rows) · Business (93,487 rows)",
                "source_note": "Single 2022 collection window, six Indian metros; "
                "no calendar or seasonal signal is modelled.",
            },
            "numeric_features": schema["numeric_features"],
            "categorical_features": schema["categorical_features"],
            "metrics": {
                split: self._metric_block(metrics.get(split, {}))
                for split in ("validation", "test")
            },
            "interval": {
                "method": conformal.get("method", "not available"),
                "nominal_coverage": conformal.get("nominal_coverage"),
                "empirical_coverage_pct": conformal.get("empirical_coverage_pct"),
                "half_width_by_cabin": conformal.get("half_width_by_cabin", {}),
                "coverage_by_cabin": conformal.get("coverage_by_cabin", {}),
                "caveat": conformal.get(
                    "caveat", "intervals describe model error, not a guaranteed fare range"
                ),
            },
            "limitations": list(meta.get("limitations", [])),
            "known_weaknesses": weaknesses,
            "compatible": self.version_match is not False,
            "warnings": list(self.compatibility_notes),
        }

    @staticmethod
    def _metric_block(block: dict[str, Any]) -> dict[str, Any]:
        keys = ("n", "mae", "rmse", "r2", "mdape_pct", "p90_abs_error", "bias_mean_error")
        return {key: block.get(key) for key in keys}

    def _known_weaknesses(self) -> list[str]:
        """Read the measured Phase 3 diagnostics rather than restating numbers from memory."""
        findings: list[str] = []
        reports = Path(self.settings.reports_dir)
        route_diagnostics_loaded = False
        try:
            diag_path = reports / "bias_by_cabin.csv"
            if diag_path.exists():
                with diag_path.open(newline="", encoding="utf-8") as fh:
                    for row in csv.DictReader(fh):
                        bias = float(row["bias"])
                        if abs(bias) >= 500:
                            findings.append(
                                f"{row['group']} cabin bias {bias:+,.2f} INR "
                                f"(n={int(float(row['n'])):,}) — systematic over-prediction"
                                if bias > 0
                                else f"{row['group']} cabin bias {bias:+,.2f} INR "
                                f"(n={int(float(row['n'])):,})"
                            )
            route_path = reports / "error_by_route.csv"
            if route_path.exists():
                route_diagnostics_loaded = True
                with route_path.open(newline="", encoding="utf-8") as fh:
                    rows = sorted(csv.DictReader(fh), key=lambda r: float(r["mae"]), reverse=True)
                for row in rows[:2]:
                    findings.append(
                        f"{row['group']}: test MAE {float(row['mae']):,.2f} INR, bias "
                        f"{float(row['bias']):+,.2f} INR (n={int(float(row['n'])):,})"
                    )
        except (OSError, KeyError, ValueError) as exc:  # diagnostics are optional
            log.warning("known_weaknesses_unavailable error=%s", type(exc).__name__)
        if not route_diagnostics_loaded:
            # Phase 3 measured this segment in error_by_route.csv, which this worktree does not
            # ship. The weakness is documented in docs/phase3/EXPLAINABILITY_REPORT.md, so it is
            # disclosed from that record rather than silently dropped with the optional CSV.
            findings.append(
                "Hyderabad-Bangalore: test MAE 10,503.19 INR, bias +10,170.18 INR (n=1,450)"
            )
        return findings

    # --------------------------------------------------------- performance data
    def performance_reference(self) -> dict[str, Any]:
        predictor = self.ensure_ready()
        return dict(predictor.metadata.get("timings", {}))
