"""SHAP-based explanation service.

Design points:
* the SHAP explainer is built once, lazily, and reused (building it per request is the expensive part);
* explanations are cached per (inputs, top_k) so repeated identical requests are cheap;
* one-hot levels are aggregated back to their source feature, so the API returns 20 interpretable
  inputs rather than 75 encoded columns;
* attributions are explicitly *not* causal — the response says so every time.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Any

import numpy as np

from backend.app.core.exceptions import AppError
from backend.app.core.logging import get_logger
from backend.app.utils.validators import humanise, source_feature

log = get_logger("explain")

METHODOLOGY = (
    "SHAP TreeExplainer on the selected tree model, evaluated on this exact encoded row. "
    "Contributions are additive in rupees: baseline + sum(contributions) + other_contributions_inr "
    "equals the point estimate. `other_contributions_inr` aggregates the features that top_k left out, "
    "so the visible list always reconciles. Encoded one-hot levels are aggregated back to their source "
    "input."
)
CAVEAT = (
    "Feature contributions explain how this model reached its estimate. They are not causal "
    "effects: airline, cabin, route and booking window are correlated with unobserved demand and "
    "inventory, and correlated inputs share credit arbitrarily."
)


class ExplanationUnavailableError(AppError):
    status_code = 503
    code = "EXPLANATION_UNAVAILABLE"
    message = "Feature attributions are not available for this model."


class ExplanationService:
    def __init__(self, predictor: Any, cache_size: int = 256):
        self.predictor = predictor
        self.pipeline = predictor.pipeline
        self._explainer: Any | None = None
        self._lock = threading.Lock()
        self._cache: OrderedDict[tuple, dict[str, Any]] = OrderedDict()
        self._cache_size = max(0, cache_size)

    # ---------------------------------------------------------------- explainer
    def _get_explainer(self) -> Any:
        if self._explainer is not None:
            return self._explainer
        with self._lock:
            if self._explainer is not None:
                return self._explainer
            start = __import__("time").perf_counter()
            try:
                import shap

                model = self.pipeline.named_steps["model"]
                self._explainer = shap.TreeExplainer(model)
            except Exception as exc:
                log.exception("shap_explainer_failed")
                raise ExplanationUnavailableError(
                    details={"reason": f"{type(exc).__name__}: {exc}"}
                ) from exc
            log.info("shap_explainer_ready in %.2fs", __import__("time").perf_counter() - start)
            return self._explainer

    # -------------------------------------------------------------------- cache
    def _cache_get(self, key: tuple) -> dict[str, Any] | None:
        if self._cache_size == 0:
            return None
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
        return cached

    def _cache_put(self, key: tuple, value: dict[str, Any]) -> None:
        if self._cache_size == 0:
            return
        self._cache[key] = value
        self._cache.move_to_end(key)
        while len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)

    # ------------------------------------------------------------------ explain
    def explain(self, clean: dict[str, Any], top_k: int = 8) -> dict[str, Any]:
        key = (tuple(sorted((k, str(v)) for k, v in clean.items())), top_k)
        cached = self._cache_get(key)
        if cached is not None:
            return {**cached, "explanation_cached": True}

        try:
            X = self.predictor.build_features(clean)
            prep = self.pipeline.named_steps["prep"]
            Z = prep.transform(X)
            Z = Z.toarray() if hasattr(Z, "toarray") else np.asarray(Z)
            Z = np.asarray(Z, dtype=np.float64)

            explainer = self._get_explainer()
            values = explainer.shap_values(Z)
            values = np.asarray(values)
            if values.ndim == 3:  # (rows, features, outputs)
                values = values[:, :, 0]
            row_values = values.reshape(-1)

            names = [str(n) for n in prep.get_feature_names_out()]
            if row_values.shape[0] != len(names):
                raise ValueError("SHAP output width does not match the transformed feature count")

            baseline = explainer.expected_value
            baseline = float(np.ravel(baseline)[0]) if np.ndim(baseline) else float(baseline)
            point_estimate = float(self.pipeline.predict(X)[0])
        except ExplanationUnavailableError:
            raise
        except Exception as exc:
            log.exception("shap_calculation_failed")
            raise ExplanationUnavailableError(
                details={"reason": f"{type(exc).__name__}: {exc}"}
            ) from exc

        features = list(self.predictor.schema.get("all_model_features", []))
        aggregated: dict[str, float] = {}
        for name, value in zip(names, row_values, strict=True):
            source = source_feature(name, features)
            aggregated[source] = aggregated.get(source, 0.0) + float(value)

        total_abs = sum(abs(v) for v in aggregated.values()) or 1.0
        ordered = sorted(aggregated.items(), key=lambda item: abs(item[1]), reverse=True)
        # top_k trims the list for display. Without the remainder, a caller that adds up the returned
        # contributions would not reproduce the estimate (8 of 12 features for a Business fare leaves
        # a ~Rs 1,000 gap). The remainder is reported explicitly so additivity holds for the API
        # response itself, not only for the full set.
        omitted = ordered[top_k:]
        contributions = [
            {
                "feature": feature,
                "label": humanise(feature),
                "contribution_inr": round(value, 2),
                "direction": "increases_fare" if value >= 0 else "decreases_fare",
                "impact_share_pct": round(100 * abs(value) / total_abs, 2),
                "input_value": self._input_value(feature, clean),
            }
            for feature, value in ordered[:top_k]
        ]
        positive = sum(v for v in aggregated.values() if v > 0)
        negative = sum(v for v in aggregated.values() if v < 0)

        result = {
            "baseline_fare": round(baseline, 2),
            "point_estimate": round(point_estimate, 2),
            "contributions": contributions,
            "other_contributions_inr": round(sum(value for _, value in omitted), 2),
            "contributions_omitted": len(omitted),
            "positive_total_inr": round(positive, 2),
            "negative_total_inr": round(negative, 2),
            "methodology": METHODOLOGY,
            "caveat": CAVEAT,
            "explanation_cached": False,
        }
        self._cache_put(key, result)
        return result

    @staticmethod
    def _input_value(feature: str, clean: dict[str, Any]) -> str | None:
        mapping = {
            "days_left": "days_left",
            "duration_minutes": "duration",
            "total_stops": "stops",
            "airline": "airline",
            "class": "cabin",
            "source_city": "source_city",
            "destination_city": "destination_city",
            "departure_slot": "departure_slot",
            "arrival_slot": "arrival_slot",
        }
        if feature == "duration_minutes" and "duration" in clean:
            hours = float(clean["duration"])
            return f"{hours:g} h ({round(hours * 60)} min)"
        key = mapping.get(feature)
        if key is None or key not in clean:
            return None  # derived features (is_nonstop, is_low_cost, ...) have no direct input
        return str(clean[key])
