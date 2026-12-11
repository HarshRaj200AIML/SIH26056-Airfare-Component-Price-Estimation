"""Phase 19 prediction explanation orchestration.

This module does not re-implement the model, preprocessing or SHAP maths. It reuses:

* ``ModelService`` for the served prediction and its conformal interval;
* the Phase 3 ``FarePredictor`` for validation and feature construction;
* the existing ``ExplanationService`` for TreeExplainer attributions aggregated to source features.

What it adds is a complete, reconciled explanation contract: baseline, ranked contributions, the
omitted-feature remainder, an explicit additivity check, deterministic prose, a feature catalog and a
grounded question-answering layer. All values come from the real trained pipeline.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import ModelUnavailableError, UnsupportedRequestError
from backend.app.core.logging import get_logger
from backend.app.schemas.explanation import (
    BatchRowExplanationItem,
    BatchRowExplanationsResponse,
    ExplanationAnswerResponse,
    ExplanationBatchItem,
    ExplanationBatchResponse,
    ExplanationErrorInfo,
    ExplanationFeature,
    ExplanationFeaturesResponse,
    ExplanationHealthResponse,
    ExplanationMethodInfo,
    ExplanationReconciliation,
    HumanExplanation,
    PredictionExplanationResponse,
)
from backend.app.schemas.prediction import PredictionRequest
from backend.app.schemas.response import FareEstimate, FeatureContribution, ModelRef
from backend.app.services.explanation_assistant import LIMITATIONS, ExplanationAssistant
from backend.app.services.explanation_service import ExplanationService
from backend.app.services.model_service import ModelService
from backend.app.utils.validators import humanise

log = get_logger("explanation")

#: Additivity is checked after every component has been rounded to paise.
RECONCILIATION_TOLERANCE_INR = 0.05

METHOD = "SHAP TreeExplainer (tree_path_dependent)"
METHOD_DETAIL = (
    "TreeExplainer evaluates every tree in the served RandomForestRegressor on the exact transformed "
    "row produced by the pipeline's preprocessing step. One-hot levels are summed back to their "
    "source input, so all 20 model features are covered exactly once."
)

EXPLANATION_LIMITATIONS = [
    "SHAP values explain the served model's output for this row; they do not explain an airline's "
    "pricing decision and are not causal effects.",
    "Global feature importance is not substituted for a local explanation.",
    "The training corpus has no departure date or booking timestamp, so weekday, month, season and "
    "holiday effects are not modelled.",
    "Conformal bounds describe empirical model error; they are not a guaranteed fare range.",
    "Correlated inputs (airline, cabin, route, booking window) share attribution arbitrarily.",
    "Derived features such as is_nonstop and duration_per_stop are computed by the backend and have "
    "no direct user input value.",
]

#: label, kind, dtype, input field, description. Every model source feature must appear here.
FEATURE_INFO: dict[str, tuple[str, str, str, str | None, str]] = {
    "days_left": (
        "Days left",
        "input",
        "numeric",
        "days_left",
        "Days between booking and departure as published in the corpus (the model supports 1-49).",
    ),
    "duration_minutes": (
        "Duration minutes",
        "derived",
        "numeric",
        "duration",
        "Scheduled flight duration in minutes, converted from the submitted duration in hours.",
    ),
    "total_stops": (
        "Total stops",
        "derived",
        "numeric",
        "stops",
        "Number of stops encoded from the stop category: 0, 1 or 2 or more.",
    ),
    "is_nonstop": (
        "Is nonstop",
        "derived",
        "numeric",
        None,
        "Derived flag: 1 when the itinerary has no stops, otherwise 0.",
    ),
    "departure_hour_proxy": (
        "Departure hour proxy",
        "derived",
        "numeric",
        None,
        "Representative departure hour derived from the departure day-part; there is no real clock "
        "time in the corpus.",
    ),
    "arrival_hour_proxy": (
        "Arrival hour proxy",
        "derived",
        "numeric",
        None,
        "Representative arrival hour derived from the arrival day-part; there is no real clock time "
        "in the corpus.",
    ),
    "departure_slot_ordinal": (
        "Departure slot ordinal",
        "derived",
        "numeric",
        None,
        "Ordinal 0-5 of the departure day-part used by the model.",
    ),
    "arrival_slot_ordinal": (
        "Arrival slot ordinal",
        "derived",
        "numeric",
        None,
        "Ordinal 0-5 of the arrival day-part used by the model.",
    ),
    "is_red_eye": (
        "Is red eye",
        "derived",
        "numeric",
        None,
        "Derived flag for a late-night departure day-part.",
    ),
    "is_early_departure": (
        "Is early departure",
        "derived",
        "numeric",
        None,
        "Derived flag for an early-morning departure day-part.",
    ),
    "is_low_cost": (
        "Is low cost",
        "derived",
        "numeric",
        None,
        "Derived flag: 1 when the carrier is one of the low-cost carriers present in the corpus.",
    ),
    "duration_per_stop": (
        "Duration per stop",
        "derived",
        "numeric",
        None,
        "Derived scheduled minutes per stop; equals total duration when there are no stops.",
    ),
    "is_metro_pair": (
        "Is metro pair",
        "derived",
        "numeric",
        None,
        "Derived flag for a route between corpus metro cities. It is constant 1 in this corpus.",
    ),
    "airline": (
        "Airline",
        "input",
        "categorical",
        "airline",
        "Carrier supplied with the request, restricted to the categories the model was trained on.",
    ),
    "class": (
        "Class",
        "input",
        "categorical",
        "cabin",
        "Cabin class supplied with the request (Economy or Business).",
    ),
    "source_city": (
        "Source city",
        "input",
        "categorical",
        "source_city",
        "Origin city supplied with the request.",
    ),
    "destination_city": (
        "Destination city",
        "input",
        "categorical",
        "destination_city",
        "Destination city supplied with the request.",
    ),
    "route_id": (
        "Route id",
        "derived",
        "categorical",
        None,
        "Directed origin-destination pair derived from the two supplied cities.",
    ),
    "departure_slot": (
        "Departure slot",
        "input",
        "categorical",
        "departure_slot",
        "Optional departure day-part; defaults to Morning when omitted.",
    ),
    "arrival_slot": (
        "Arrival slot",
        "input",
        "categorical",
        "arrival_slot",
        "Optional arrival day-part; defaults to Afternoon when omitted.",
    ),
}


def _money(value: float) -> str:
    return f"INR {value:,.2f}"


def _signed_money(value: float) -> str:
    return f"+INR {value:,.2f}" if value >= 0 else f"-INR {abs(value):,.2f}"


def _shap_version() -> str | None:
    try:
        return version("shap")
    except PackageNotFoundError:  # pragma: no cover - shap is a required dependency
        return None


class PredictionExplanationService:
    def __init__(
        self,
        settings: Settings,
        model: ModelService,
        explanation: ExplanationService | None,
    ) -> None:
        self.settings = settings
        self.model = model
        self.explanation = explanation
        self.assistant = ExplanationAssistant()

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

    def _reconciliation(
        self, baseline: float, contributions: list[FeatureContribution], other: float, final: float
    ) -> ExplanationReconciliation:
        reconstructed = round(baseline + sum(c.contribution_inr for c in contributions) + other, 2)
        difference = round(reconstructed - final, 2)
        magnitude = abs(difference)
        if magnitude <= 0.01:
            status = "reconciled"
            detail = "The additive reconstruction equals the served point estimate."
        elif magnitude <= RECONCILIATION_TOLERANCE_INR:
            status = "rounding_difference"
            detail = (
                "The additive reconstruction differs from the served point estimate only by paise "
                "rounding; the difference is inside the documented tolerance."
            )
        else:
            status = "outside_tolerance"
            detail = (
                "The additive reconstruction does not reproduce the served point estimate within "
                "the documented tolerance. Treat this explanation as unavailable for decisions."
            )
            log.error(
                "explanation_reconciliation_failed difference=%.4f tolerance=%.2f",
                difference,
                RECONCILIATION_TOLERANCE_INR,
            )
        return ExplanationReconciliation(
            reconstructed_fare=reconstructed,
            final_prediction=final,
            difference_inr=difference,
            tolerance_inr=RECONCILIATION_TOLERANCE_INR,
            status=status,
            within_tolerance=magnitude <= RECONCILIATION_TOLERANCE_INR,
            detail=detail,
        )

    @staticmethod
    def _human(
        estimate: FareEstimate,
        baseline: float,
        contributions: list[FeatureContribution],
        other: float,
        omitted: int,
        caveat: str,
    ) -> HumanExplanation:
        final = estimate.estimated_fare
        net = round(final - baseline, 2)
        positives = [item for item in contributions if item.contribution_inr > 0.005]
        negatives = [item for item in contributions if item.contribution_inr < -0.005]

        def describe(item: FeatureContribution) -> str:
            subject = (
                f"{item.label} (input: {item.input_value})"
                if item.input_value
                else item.label
            )
            if item.contribution_inr >= 0:
                return f"{subject} raised the estimate by about {_money(item.contribution_inr)}."
            return f"{subject} lowered the estimate by about {_money(abs(item.contribution_inr))}."

        bullets = [describe(item) for item in positives[:3]]
        bullets.extend(describe(item) for item in negatives[:3])
        if not bullets:
            bullets.append("No displayed feature had a non-zero effect on this estimate.")
        if omitted:
            bullets.append(
                f"{omitted} further feature(s) are not shown individually; together they account for "
                f"{_signed_money(other)}."
            )

        summary = (
            f"Your estimated airfare is {_money(final)}. The model started from a baseline of "
            f"{_money(baseline)} and applied this itinerary's feature effects to reach the estimate."
        )
        baseline_sentence = (
            f"The baseline is the model output before this row's feature attributions: "
            f"{_money(baseline)}. It is not a typical market fare or a minimum price."
        )
        strongest = contributions[0] if contributions else None
        if strongest is None:
            strongest_text = "No ranked feature contribution is available for this prediction."
        else:
            subject = (
                f"{strongest.label} (input: {strongest.input_value})"
                if strongest.input_value
                else strongest.label
            )
            strongest_text = (
                f"The largest displayed effect was {subject} at "
                f"{_signed_money(strongest.contribution_inr)}."
            )

        interpretation = (
            f"The displayed features combine to a net {_signed_money(net)} against the baseline. "
            "Positive amounts add rupees to the baseline, negative amounts remove them. These are "
            "model attributions for this row, not causal airline pricing effects."
        )
        return HumanExplanation(
            summary=summary,
            baseline_sentence=baseline_sentence,
            strongest_influence=strongest_text,
            bullets=bullets,
            interpretation=interpretation,
            caveat=caveat,
        )

    # ------------------------------------------------------------------- explain
    def explain(
        self, payload: PredictionRequest, top_k: int, request_id: str
    ) -> PredictionExplanationResponse:
        predictor = self.model.ensure_ready()
        if self.explanation is None:
            raise ModelUnavailableError("Explanation service is unavailable.")

        raw_payload = payload.to_payload()
        clean, warnings = predictor.validate_payload(raw_payload)

        # One call to the original served predictor supplies the point estimate and conformal bounds.
        predicted = self.model.predict(raw_payload)
        raw = self.explanation.explain(clean, top_k=top_k)

        contributions = [FeatureContribution(**item) for item in raw["contributions"]]
        baseline = float(raw["baseline_fare"])
        other = float(raw.get("other_contributions_inr", 0.0))
        estimate = self._estimate(predicted)
        reconciliation = self._reconciliation(
            baseline, contributions, other, estimate.estimated_fare
        )
        schema = predictor.schema
        caveat = str(raw["caveat"])

        return PredictionExplanationResponse(
            request_id=request_id,
            prediction=estimate,
            model=self._model_ref(),
            baseline_fare=baseline,
            contributions=contributions,
            other_contributions_inr=other,
            contributions_omitted=int(raw.get("contributions_omitted", 0)),
            positive_total_inr=float(raw["positive_total_inr"]),
            negative_total_inr=float(raw["negative_total_inr"]),
            net_feature_effect_inr=round(estimate.estimated_fare - baseline, 2),
            feature_count_evaluated=len(schema.get("all_model_features", [])),
            transformed_feature_count=int(schema.get("transformed_feature_count", 0)),
            method=METHOD,
            method_detail=METHOD_DETAIL,
            shap_version=_shap_version(),
            reconciliation=reconciliation,
            human=self._human(
                estimate,
                baseline,
                contributions,
                other,
                int(raw.get("contributions_omitted", 0)),
                caveat,
            ),
            methodology=str(raw["methodology"]),
            caveat=caveat,
            explanation_cached=bool(raw.get("explanation_cached", False)),
            warnings=list(dict.fromkeys(warnings)),
            created_at=datetime.now(UTC),
        )

    # ---------------------------------------------------------------- assistant
    def ask(
        self, payload: PredictionRequest, question: str, top_k: int, request_id: str
    ) -> ExplanationAnswerResponse:
        explanation = self.explain(payload, top_k, request_id)
        answer = self.assistant.answer(question, explanation)
        return ExplanationAnswerResponse(
            request_id=request_id,
            question=question,
            intent=answer.intent,
            grounded=answer.grounded,
            answer=answer.answer,
            facts_used=answer.facts_used,
            limitations=LIMITATIONS,
            method=METHOD,
            created_at=datetime.now(UTC),
        )

    # ------------------------------------------------------------------- catalog
    def features(self) -> ExplanationFeaturesResponse:
        predictor = self.model.ensure_ready()
        schema = predictor.schema
        categories = schema.get("categories", {})
        numeric_support = schema.get("numeric_support", {})
        defaults = schema.get("defaults", {})
        declared = list(schema.get("all_model_features", []))
        missing = [name for name in declared if name not in FEATURE_INFO]
        if missing:  # the model changed under us; refuse to describe features we do not know
            raise UnsupportedRequestError(
                "The loaded model contains features this explanation catalog does not describe.",
                {"missing_features": missing},
            )

        features = []
        for name in declared:
            label, kind, dtype, input_field, description = FEATURE_INFO[name]
            features.append(
                ExplanationFeature(
                    feature=name,
                    label=humanise(name) if label == "" else label,
                    kind=kind,  # type: ignore[arg-type]
                    dtype=dtype,  # type: ignore[arg-type]
                    description=description,
                    input_field=input_field,
                    supported_values=(
                        list(categories.get(name, [])) if dtype == "categorical" else None
                    ),
                    support=numeric_support.get(name) if dtype == "numeric" else None,
                    default=defaults.get(name),
                )
            )

        return ExplanationFeaturesResponse(
            model_version=str(predictor.metadata.get("model_version", "unknown")),
            feature_count=len(features),
            transformed_feature_count=int(schema.get("transformed_feature_count", 0)),
            numeric_features=list(schema.get("numeric_features", [])),
            categorical_features=list(schema.get("categorical_features", [])),
            features=features,
            methods=[
                ExplanationMethodInfo(
                    id="shap_tree_explainer",
                    name=METHOD,
                    available=self.explanation is not None,
                    detail=METHOD_DETAIL,
                )
            ],
            reconciliation_tolerance_inr=RECONCILIATION_TOLERANCE_INR,
            limitations=EXPLANATION_LIMITATIONS,
        )

    def health(self) -> ExplanationHealthResponse:
        explainer = getattr(self.explanation, "_explainer", None) if self.explanation else None
        cache = getattr(self.explanation, "_cache", {}) if self.explanation else {}
        return ExplanationHealthResponse(
            available=self.explanation is not None and self.model.ready,
            model_ready=self.model.ready,
            explainer_ready=explainer is not None,
            method=METHOD,
            shap_version=_shap_version(),
            cached_explanations=len(cache),
            max_batch_rows=self.settings.explanation_max_batch_rows,
            max_batch_seconds=self.settings.explanation_max_batch_seconds,
            reconciliation_tolerance_inr=RECONCILIATION_TOLERANCE_INR,
            limitations=EXPLANATION_LIMITATIONS,
        )

    # --------------------------------------------------------------- batch (raw)
    def explain_batch(
        self, items: list[PredictionRequest], top_k: int, request_id: str
    ) -> ExplanationBatchResponse:
        limit = self.settings.explanation_max_batch_rows
        if len(items) > limit:
            raise UnsupportedRequestError(
                f"At most {limit} rows can be explained in one request.",
                {"limit": limit, "requested": len(items)},
            )

        started = time.perf_counter()
        deadline = started + self.settings.explanation_max_batch_seconds
        results: list[ExplanationBatchItem] = []
        for index, item in enumerate(items):
            if time.perf_counter() > deadline:
                results.append(
                    ExplanationBatchItem(
                        index=index,
                        success=False,
                        error=ExplanationErrorInfo(
                            code="EXPLANATION_TIME_LIMIT",
                            message=(
                                "Explanation stopped at the configured batch time limit. Split the "
                                "request into smaller batches."
                            ),
                        ),
                    )
                )
                continue
            try:
                explanation = self.explain(item, top_k, request_id)
            except ModelUnavailableError:
                raise
            except Exception as exc:  # one bad row must not lose the accepted rows
                code = str(getattr(exc, "code", "EXPLANATION_FAILED"))
                message = str(getattr(exc, "message", None) or "Explanation failed for this row.")
                log.info("explanation_batch_row_failed index=%s code=%s", index, code)
                results.append(
                    ExplanationBatchItem(
                        index=index,
                        success=False,
                        error=ExplanationErrorInfo(code=code, message=message),
                    )
                )
            else:
                results.append(
                    ExplanationBatchItem(index=index, success=True, explanation=explanation)
                )

        return ExplanationBatchResponse(
            request_id=request_id,
            count=len(results),
            limit=limit,
            items=results,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
            created_at=datetime.now(UTC),
        )

    # ------------------------------------------------------- batch job (Phase 18)
    def explain_batch_rows(
        self,
        job_id: str,
        rows: list[dict[str, Any]],
        top_k: int,
        request_id: str,
    ) -> BatchRowExplanationsResponse:
        started = time.perf_counter()
        deadline = started + self.settings.explanation_max_batch_seconds
        results: list[BatchRowExplanationItem] = []
        for row in rows:
            number = int(row["row_number"])
            if row.get("error_code"):
                results.append(
                    BatchRowExplanationItem(
                        row_number=number,
                        success=False,
                        error=ExplanationErrorInfo(
                            code=str(row["error_code"]),
                            message=str(row.get("error_message") or "Row cannot be explained."),
                        ),
                    )
                )
                continue
            if time.perf_counter() > deadline:
                results.append(
                    BatchRowExplanationItem(
                        row_number=number,
                        success=False,
                        error=ExplanationErrorInfo(
                            code="EXPLANATION_TIME_LIMIT",
                            message=(
                                "Explanation stopped at the configured batch time limit. Request "
                                "fewer rows."
                            ),
                        ),
                    )
                )
                continue
            try:
                payload = PredictionRequest(**dict(row["payload"]))
                explanation = self.explain(payload, top_k, request_id)
            except ModelUnavailableError:
                raise
            except Exception as exc:
                code = str(getattr(exc, "code", "EXPLANATION_FAILED"))
                message = str(getattr(exc, "message", None) or "Explanation failed for this row.")
                log.info("batch_row_explanation_failed row=%s code=%s", number, code)
                results.append(
                    BatchRowExplanationItem(
                        row_number=number,
                        success=False,
                        error=ExplanationErrorInfo(code=code, message=message),
                    )
                )
            else:
                results.append(
                    BatchRowExplanationItem(
                        row_number=number, success=True, explanation=explanation
                    )
                )

        return BatchRowExplanationsResponse(
            request_id=request_id,
            job_id=job_id,
            requested=len(rows),
            returned=sum(1 for item in results if item.success),
            items=results,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
            created_at=datetime.now(UTC),
        )
