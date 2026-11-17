"""Orchestration for the Buy Now vs Wait advisor: model call -> rules -> optional persistence.

The model is reached only through `ModelService` (the single artefact entry point), and the decision
itself lives in `decision_engine` so it can be tested without a model or a database. Persistence
happens *after* a successful prediction, exactly like the Phase 4 prediction path: a database outage
must never deny the advice, it only sets `persisted: false`.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import DatabaseUnavailableError
from backend.app.core.logging import get_logger
from backend.app.database.connection import Database
from backend.app.database.repository import RecommendationRepository
from backend.app.schemas.advice import (
    AdviceProvenance,
    AdviceRequest,
    AdviceResponse,
    BudgetCheck,
    QuoteComparison,
    SavingsRange,
)
from backend.app.schemas.response import FareEstimate, ModelRef
from backend.app.services.decision_engine import (
    DECISION_INSUFFICIENT,
    LIMITATIONS,
    DecisionInput,
    FareBand,
    decide,
)
from backend.app.services.model_service import ModelService

log = get_logger("advice")

PERSISTENCE_WARNING = "PERSISTENCE_UNAVAILABLE: the advice was served but not saved."


class AdviceService:
    """Builds one recommendation from one itinerary."""

    def __init__(self, settings: Settings, model: ModelService, database: Database):
        self.settings = settings
        self.model = model
        self.database = database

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
        self,
        *,
        request_id: str,
        inputs: dict[str, Any],
        model_version: str,
        decision: str,
        confidence: str,
        estimate: FareEstimate,
        quoted: float | None,
        savings: SavingsRange | None,
        risk_preference: str,
        rationale: str,
    ) -> tuple[bool, int | None]:
        if not self.settings.persistence_enabled:
            return False, None
        try:
            with self.database.session() as session:
                record = RecommendationRepository(session).record(
                    request_id=request_id,
                    inputs=inputs,
                    model_version=model_version,
                    decision=decision,
                    confidence=confidence,
                    # Pretending this were an observation would be the one unforgivable shortcut.
                    evidence="quoted_fare" if quoted is not None else "model_estimate",
                    estimate=estimate.estimated_fare,
                    lower=estimate.lower_bound,
                    upper=estimate.upper_bound,
                    quoted=quoted,
                    savings_low=savings.low_inr if savings else None,
                    savings_high=savings.high_inr if savings else None,
                    risk_preference=risk_preference,
                    rationale=rationale,
                )
                return True, record.id
        except DatabaseUnavailableError as exc:
            log.warning(
                "advice_persistence_failed request_id=%s reason=%s",
                request_id,
                exc.details.get("reason"),
            )
            return False, None
        except Exception:
            log.exception("advice_persistence_unexpected request_id=%s", request_id)
            return False, None

    # ---------------------------------------------------------------- recommend
    def recommend(self, payload: AdviceRequest, request_id: str) -> AdviceResponse:
        started = time.perf_counter()

        # The only prediction entry point. Predictor-side validation raises its own 422 codes, so
        # the advisor accepts exactly the itineraries /predict accepts.
        result = self.model.predict(payload.to_payload())
        estimate = self._estimate(result)
        inputs = result.get("inputs_used", {})
        model_ref = self._model_ref()
        now = datetime.now(UTC)
        quoted = float(payload.quoted_fare) if payload.quoted_fare is not None else None
        budget = float(payload.max_budget) if payload.max_budget is not None else None

        budget_check = BudgetCheck(
            max_budget=budget,
            within_budget=(quoted <= budget)
            if (budget is not None and quoted is not None)
            else None,
            headroom_inr=round(budget - quoted, 2)
            if (budget is not None and quoted is not None)
            else None,
        )

        lower, upper = estimate.lower_bound, estimate.upper_bound
        if lower is None or upper is None:
            # No conformal band: no comparison is defensible, so say so instead of inventing one.
            log.warning("advice_interval_unavailable request_id=%s", request_id)
            limitations = list(LIMITATIONS)
            return AdviceResponse(
                request_id=request_id,
                generated_at=now,
                decision=DECISION_INSUFFICIENT,
                reason_code="interval_unavailable",
                confidence="unknown",
                prediction=estimate,
                model=model_ref,
                quote_comparison=None,
                potential_savings=None,
                budget=budget_check,
                rationale=(
                    "The model returned no prediction interval for this itinerary, so the quoted "
                    "fare cannot be judged against it."
                ),
                key_factors=["interval_unavailable"],
                limitations=limitations,
                provenance=AdviceProvenance(
                    model_version=model_ref.version,
                    confidence="unknown",
                    generated_at=now,
                    limitations=limitations,
                ),
                persisted=False,
                scenario_id=None,
                recommendation_id=None,
                created_at=now,
            )

        band = FareBand(
            estimate=estimate.estimated_fare,
            lower=float(lower),
            upper=float(upper),
            nominal_coverage=estimate.interval_nominal_coverage,
            empirical_coverage_pct=estimate.interval_empirical_coverage_pct,
        )
        outcome = decide(
            DecisionInput(
                band=band,
                quoted_fare=quoted,
                max_budget=budget,
                risk_preference=payload.risk_preference,
            )
        )

        comparison = None
        if quoted is not None:
            delta = round(quoted - band.estimate, 2)
            comparison = QuoteComparison(
                quoted_fare=quoted,
                delta_inr=delta,
                delta_pct=round(100 * delta / band.estimate, 2),
                position=outcome.position or "inside",
                within_interval=band.lower <= quoted <= band.upper,
                lower_bound=round(band.lower, 2),
                upper_bound=round(band.upper, 2),
            )

        savings = None
        if outcome.potential_savings_low is not None and outcome.potential_savings_high is not None:
            savings = SavingsRange(
                low_inr=outcome.potential_savings_low, high_inr=outcome.potential_savings_high
            )

        persisted, recommendation_id = self._persist(
            request_id=request_id,
            inputs=inputs,
            model_version=model_ref.version,
            decision=outcome.decision,
            confidence=outcome.confidence,
            estimate=estimate,
            quoted=quoted,
            savings=savings,
            risk_preference=payload.risk_preference,
            rationale=outcome.rationale,
        )

        limitations = list(outcome.limitations)
        latency_ms = (time.perf_counter() - started) * 1000
        log.info(
            "advice_ok request_id=%s decision=%s reason=%s position=%s confidence=%s "
            "latency_ms=%.2f persisted=%s",
            request_id,
            outcome.decision,
            outcome.reason_code,
            outcome.position,
            outcome.confidence,
            latency_ms,
            persisted,
        )
        return AdviceResponse(
            request_id=request_id,
            generated_at=now,
            decision=outcome.decision,
            reason_code=outcome.reason_code,
            confidence=outcome.confidence,
            prediction=estimate,
            model=model_ref,
            quote_comparison=comparison,
            potential_savings=savings,
            budget=budget_check,
            rationale=outcome.rationale,
            key_factors=list(outcome.factors),
            limitations=limitations,
            provenance=AdviceProvenance(
                model_version=model_ref.version,
                confidence=outcome.confidence,
                generated_at=now,
                limitations=limitations,
            ),
            persisted=persisted,
            scenario_id=request_id if persisted else None,
            recommendation_id=recommendation_id,
            created_at=now,
        )
