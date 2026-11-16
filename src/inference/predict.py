"""Prediction interface — the contract Phase 4's FastAPI layer will call.

    from src.inference.predict import FarePredictor
    p = FarePredictor()
    p.predict({"airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
               "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy"})

Guarantees
----------
* strict validation with actionable errors (unknown category, out-of-support number, bad type);
* feature construction reuses ``src.features.build_features`` so serving cannot drift from training;
* the saved pipeline applies exactly the preprocessing used in training;
* intervals come from the conformal artefact and are labelled as model-error bounds.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from src.config import get_logger
from src.data_processing.cleaning import LOW_COST_CARRIERS
from src.features import flight_features, route_features
from src.features.build_features import booking_window_features
from src.models.feature_spec import MODEL_FEATURES

log = get_logger("predict")

STOP_WORDS = {"zero": 0, "one": 1, "two_or_more": 2, "two or more": 2, "0": 0, "1": 1, "2": 2}
REQUIRED = ["airline", "source_city", "destination_city", "duration", "stops", "days_left", "cabin"]


class PredictionError(ValueError):
    """Raised for input the model cannot serve. Carries a machine-readable code."""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}

    def as_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class FarePredictor:
    """Loads the serialised pipeline once; validates and predicts per request."""

    def __init__(self, model_dir: str | Path | None = None):
        root = Path(__file__).resolve().parents[2]
        self.model_dir = Path(model_dir) if model_dir else root / "models" / "phase3"
        pipe_path = self.model_dir / "best_model.joblib"
        if not pipe_path.exists():
            raise FileNotFoundError(f"no trained model at {pipe_path}; run the Phase 3 pipeline first")
        self.pipeline = joblib.load(pipe_path)
        self.schema = json.loads((self.model_dir / "feature_schema.json").read_text())
        try:
            self.metadata = json.loads((self.model_dir / "model_metadata.json").read_text())
        except FileNotFoundError:
            self.metadata = {"model_version": self.schema.get("model_version", "unknown")}
        conformal_path = self.model_dir / "conformal.json"
        self.conformal = json.loads(conformal_path.read_text()) if conformal_path.exists() else None

    # ------------------------------------------------------------------ validate
    def _validate(self, payload: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
        if not isinstance(payload, dict):
            raise PredictionError("INVALID_PAYLOAD", "payload must be a JSON object")
        missing = [f for f in REQUIRED if payload.get(f) in (None, "")]
        if missing:
            raise PredictionError("MISSING_FIELD", f"missing required field(s): {missing}",
                                  {"missing": missing})
        warnings: list[str] = []
        cats = self.schema["categories"]

        def norm(value: Any, allowed: list[str], field: str, aliases: dict[str, str] | None = None) -> str:
            text = str(value).strip()
            aliases = aliases or {}
            key = text.lower()
            if key in aliases:
                return aliases[key]
            for level in allowed:
                if level.lower() == key:
                    return level
            raise PredictionError(
                "UNKNOWN_CATEGORY",
                f"{field}={value!r} is not a category the model was trained on",
                {"field": field, "allowed": allowed[:12], "count_allowed": len(allowed)})

        airline = norm(payload["airline"], cats["airline"], "airline")
        cabin = norm(payload["cabin"], cats["class"], "cabin", {"economy": "Economy",
                                                               "business": "Business"})
        source = norm(payload["source_city"], cats["source_city"], "source_city")
        dest = norm(payload["destination_city"], cats["destination_city"], "destination_city")
        if source == dest:
            raise PredictionError("SAME_CITY", "source_city and destination_city must differ")

        try:
            duration = float(payload["duration"])
        except (TypeError, ValueError):
            raise PredictionError("INVALID_NUMBER", "duration must be a number of hours",
                                  {"field": "duration", "received": str(payload["duration"])}) from None
        support = self.schema["numeric_support"]["duration_minutes"]
        if not (support["min"] <= duration * 60 <= support["max"]):
            raise PredictionError(
                "OUT_OF_SUPPORT",
                f"duration={duration}h is outside the trained range "
                f"({support['min'] / 60:.2f}–{support['max'] / 60:.2f}h)",
                {"field": "duration", "min_hours": round(support["min"] / 60, 2),
                 "max_hours": round(support["max"] / 60, 2)})

        stops_raw = payload["stops"]
        stops_key = str(stops_raw).strip().lower().replace("_", "_")
        if stops_key not in STOP_WORDS:
            raise PredictionError("INVALID_VALUE", "stops must be one of zero | one | two_or_more",
                                  {"field": "stops", "allowed": list(STOP_WORDS)})
        stops = STOP_WORDS[stops_key]

        try:
            days_left = int(payload["days_left"])
        except (TypeError, ValueError):
            raise PredictionError("INVALID_NUMBER", "days_left must be an integer",
                                  {"field": "days_left"}) from None
        dl_support = self.schema["numeric_support"]["days_left"]
        if not (dl_support["min"] <= days_left <= dl_support["max"]):
            raise PredictionError(
                "OUT_OF_SUPPORT",
                f"days_left={days_left} is outside the trained booking window "
                f"({int(dl_support['min'])}–{int(dl_support['max'])} days)",
                {"field": "days_left", "min": int(dl_support["min"]),
                 "max": int(dl_support["max"])})

        slots = self.schema["categories"]["departure_slot"]
        dep_slot = payload.get("departure_slot") or self.schema["defaults"]["departure_slot"]
        arr_slot = payload.get("arrival_slot") or self.schema["defaults"]["arrival_slot"]
        if "departure_slot" not in payload:
            warnings.append(f"DEPARTURE_SLOT_DEFAULTED to {dep_slot}")
        if "arrival_slot" not in payload:
            warnings.append(f"ARRIVAL_SLOT_DEFAULTED to {arr_slot}")
        dep_slot = norm(dep_slot, slots, "departure_slot")
        arr_slot = norm(arr_slot, slots, "arrival_slot")

        clean = {
            "airline": airline, "cabin": cabin, "source_city": source,
            "destination_city": dest, "duration": duration, "stops": stops,
            "days_left": days_left, "departure_slot": dep_slot, "arrival_slot": arr_slot,
        }
        return clean, warnings

    # ------------------------------------------------------------------ features
    def validate_payload(self, payload: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
        """Public entry point for the validation step.

        Phase 4's explanation service needs the normalised inputs *without* predicting, so the
        validation contract is exposed rather than duplicated in the API layer.
        """
        return self._validate(payload)

    def build_features(self, clean: dict[str, Any]) -> pd.DataFrame:
        """Reuse the Phase 2 builders so inference matches training exactly."""
        base = pd.DataFrame([{
            "airline": clean["airline"],
            "class": clean["cabin"],
            "source_city": clean["source_city"],
            "destination_city": clean["destination_city"],
            "departure_time": clean["departure_slot"],
            "arrival_time": clean["arrival_slot"],
            "stops": clean["stops"],
            "duration": clean["duration"],
            "days_left": clean["days_left"],
        }])
        window = booking_window_features(base["days_left"])
        # booking-window features repeat days_left, which the base row already carries
        window = window.drop(columns=[c for c in window.columns if c in base.columns])
        derived = [route_features.build(base), flight_features.build(base), window]
        derived = [d.drop(columns=[c for c in d.columns if c in base.columns]) for d in derived]
        feats = pd.concat([base, *derived], axis=1)
        feats["is_low_cost"] = int(clean["airline"] in LOW_COST_CARRIERS)
        feats["airline_route"] = f"{clean['airline']}|{feats['route'].iloc[0]}"
        missing = [c for c in MODEL_FEATURES if c not in feats.columns]
        if missing:
            raise PredictionError("FEATURE_BUILD_FAILED",
                                  f"could not construct model features: {missing}")
        return feats[MODEL_FEATURES]

    # ------------------------------------------------------------------ predict
    def predict(self, payload: dict[str, Any]) -> dict[str, Any]:
        clean, warnings = self._validate(payload)
        X = self.build_features(clean)
        fare = float(self.pipeline.predict(X)[0])
        fare = max(fare, 1.0)

        known_route = clean["source_city"] + "-" + clean["destination_city"] in set(
            self.schema["categories"]["route_id"])
        if not known_route:
            warnings.append("ROUTE_UNSEEN_IN_TRAINING")
        confidence = "high" if known_route else "low"

        result: dict[str, Any] = {
            "predicted_fare": round(fare, 2),
            "currency": "INR",
            "model_version": self.metadata.get("model_version", "unknown"),
            "selected_model": self.metadata.get("selected_model_key", "unknown"),
            "confidence": confidence,
            "inputs_used": clean,
            "warnings": warnings,
        }
        if self.conformal:
            # prefer the Mondrian (per-cabin) width when present: a global width is miscalibrated
            # for Business fares, whose absolute errors are several times larger.
            q = float(self.conformal.get("half_width_by_cabin", {}).get(
                clean["cabin"], self.conformal["half_width_inr"]))
            result.update({
                "interval_lower": round(max(fare - q, 1.0), 2),
                "interval_upper": round(fare + q, 2),
                "interval_nominal_coverage": self.conformal["nominal_coverage"],
                "interval_empirical_coverage": self.conformal["empirical_coverage_pct"],
                "interval_note": "model-error bounds from split conformal prediction, "
                                 "not a guaranteed airfare range",
            })
        else:
            result["interval_unavailable"] = "no validated interval method was fitted"
        return result


_default: FarePredictor | None = None


def predict(payload: dict[str, Any]) -> dict[str, Any]:
    """Module-level convenience wrapper (loads the model once per process)."""
    global _default
    if _default is None:
        _default = FarePredictor()
    return _default.predict(payload)


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Ad-hoc fare prediction")
    ap.add_argument("--json", required=True, help="JSON payload, e.g. '{\"airline\": ...}'")
    args = ap.parse_args()
    print(json.dumps(predict(json.loads(args.json)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
