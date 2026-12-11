"""Orchestration: model call + optional persistence + response assembly.

The prediction path is deliberately thin — validation and feature construction stay in the Phase 3
predictor, and the database write happens *after* a successful prediction so an outage can never
deny a user their estimate.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import DatabaseUnavailableError
from backend.app.core.logging import get_logger
from backend.app.database.connection import Database
from backend.app.database.repository import PredictionRepository
from backend.app.schemas.prediction import ExplanationRequest, PredictionRequest
from backend.app.schemas.reliability import ReliabilityAssessment
from backend.app.schemas.response import (
    DISCLAIMER_TEXT,
    ExplanationResponse,
    FareEstimate,
    FeatureContribution,
    ModelRef,
    PredictionResponse,
)
from backend.app.services.explanation_service import ExplanationService
from backend.app.services.model_service import ModelService

log = get_logger("prediction")

PERSISTENCE_WARNING = "PERSISTENCE_UNAVAILABLE: the estimate was served but not saved to history."


class PredictionService:
    def __init__(
        self,
        settings: Settings,
        model: ModelService,
        database: Database,
        explanation: ExplanationService | None = None,
        reliability: Any | None = None,
    ):
        self.settings = settings
        self.model = model
        self.database = database
        self.explanation = explanation
        # Phase 25: optional read-only reliability service. Absent evidence is a supported state —
        # the prediction is served exactly as before and ``reliability`` is null.
        self.reliability = reliability

    # ------------------------------------------------------------------ helpers
    def _model_ref(self) -> ModelRef:
        meta = self.model.ensure_ready().metadata
        return ModelRef(
            name=meta.get("display_name", "Random Forest"),
            version=meta.get("model_version", "unknown"),
            family=meta.get("family", "bagging"),
            algorithm=meta.get("selected_model_key") or meta.get("algorithm_detail"),
        )

    @staticmethod
    def _estimate(result: dict[str, Any]) -> FareEstimate:
        return FareEstimate(
            estimated_fare=float(result["predicted_fare"]),
            lower_bound=result.get("interval_lower"),
            upper_bound=result.get("interval_upper"),
            interval_nominal_coverage=result.get("interval_nominal_coverage"),
            interval_empirical_coverage_pct=result.get("interval_empirical_coverage"),
            interval_note=result.get(
                "interval_note",
                "Bounds describe model error on the training corpus, not a guaranteed fare range.",
            ),
        )

    def _persist(
        self, request_id: str, inputs: dict[str, Any], estimate: FareEstimate, latency_ms: float
    ) -> bool:
        if not self.settings.persistence_enabled:
            return False
        try:
            with self.database.session() as session:
                PredictionRepository(session).create(
                    request_id=request_id,
                    inputs=inputs,
                    prediction={
                        "estimated_fare": estimate.estimated_fare,
                        "lower_bound": estimate.lower_bound,
                        "upper_bound": estimate.upper_bound,
                    },
                    model_version=self._model_ref().version,
                    latency_ms=latency_ms,
                )
            return True
        except DatabaseUnavailableError as exc:
            log.warning(
                "persistence_failed request_id=%s reason=%s", request_id, exc.details.get("reason")
            )
            return False
        except Exception as exc:
            log.exception("persistence_unexpected_error request_id=%s", request_id)
            log.debug("persistence_exception_type=%s", type(exc).__name__)
            return False

    # ------------------------------------------------------------------ predict
    def _reliability(
        self, result: dict[str, Any], estimate: FareEstimate
    ) -> ReliabilityAssessment | None:
        """Phase 25 assessment. Never blocks or alters the estimate itself."""
        if self.reliability is None:
            return None
        try:
            assessment = self.reliability.assess(
                result.get("inputs_used", {}),
                estimate.estimated_fare,
                served_interval={
                    "lower": result.get("interval_lower"),
                    "upper": result.get("interval_upper"),
                },
            )
            return ReliabilityAssessment(**assessment)
        except Exception as exc:  # evidence missing or malformed: serve the estimate regardless
            log.warning(
                "reliability_unavailable reason=%s",
                type(exc).__name__,
            )
            return None

    def estimate(self, payload: PredictionRequest, request_id: str) -> PredictionResponse:
        started = time.perf_counter()
        result = self.model.predict(payload.to_payload())
        latency_ms = (time.perf_counter() - started) * 1000

        estimate = self._estimate(result)
        warnings = list(result.get("warnings", []))
        persisted = self._persist(request_id, result.get("inputs_used", {}), estimate, latency_ms)
        if self.settings.persistence_enabled and not persisted:
            warnings.append(PERSISTENCE_WARNING)

        log.info(
            "prediction_ok request_id=%s fare=%.2f latency_ms=%.2f persisted=%s",
            request_id,
            estimate.estimated_fare,
            latency_ms,
            persisted,
        )
        return PredictionResponse(
            request_id=request_id,
            prediction=estimate,
            model=self._model_ref(),
            resolved_inputs=result.get("inputs_used", {}),
            warnings=warnings,
            disclaimer=DISCLAIMER_TEXT,
            persisted=persisted,
            created_at=datetime.now(UTC),
            reliability=self._reliability(result, estimate),
        )

    # ------------------------------------------------------------------ explain
    def explain(self, payload: ExplanationRequest, request_id: str) -> ExplanationResponse:
        if self.explanation is None:
            from backend.app.core.exceptions import ModelUnavailableError

            raise ModelUnavailableError("Explanation service is unavailable.")

        clean, warnings = self.model.ensure_ready().validate_payload(payload.to_payload())
        started = time.perf_counter()
        result = self.explanation.explain(clean, top_k=payload.top_k)
        latency_ms = (time.perf_counter() - started) * 1000

        estimate = FareEstimate(
            estimated_fare=float(result["point_estimate"]),
            lower_bound=None,
            upper_bound=None,
            interval_note="Request the /predict endpoint for the calibrated interval.",
        )
        # intervals are available from the predictor too; include them for a complete answer
        try:
            full = self.model.predict(payload.to_payload())
            estimate = self._estimate(full)
            warnings.extend(full.get("warnings", []))
        except Exception:
            log.warning("explain_interval_unavailable request_id=%s", request_id)

        contributions = [FeatureContribution(**item) for item in result["contributions"]]
        log.info(
            "explanation_ok request_id=%s latency_ms=%.2f cached=%s",
            request_id,
            latency_ms,
            result.get("explanation_cached", False),
        )
        return ExplanationResponse(
            request_id=request_id,
            prediction=estimate,
            model=self._model_ref(),
            baseline_fare=float(result["baseline_fare"]),
            contributions=contributions,
            other_contributions_inr=float(result.get("other_contributions_inr", 0.0)),
            contributions_omitted=int(result.get("contributions_omitted", 0)),
            positive_total_inr=float(result["positive_total_inr"]),
            negative_total_inr=float(result["negative_total_inr"]),
            methodology=result["methodology"],
            caveat=result["caveat"],
            explanation_cached=bool(result.get("explanation_cached", False)),
            created_at=datetime.now(UTC),
        )

    # ------------------------------------------------------------------ history
    def history(self, limit: int, offset: int) -> tuple[list[Any], int]:
        with self.database.session() as session:
            return PredictionRepository(session).list(limit=limit, offset=offset)

    def history_item(self, record_id: int) -> Any:
        with self.database.session() as session:
            return PredictionRepository(session).get(record_id)


def _unused_decimal_guard() -> Decimal:  # pragma: no cover - keeps the import meaningful
    return Decimal("0.00")
