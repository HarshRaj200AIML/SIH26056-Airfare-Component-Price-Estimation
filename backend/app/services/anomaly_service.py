"""Phase 13 — fare anomaly detection.

Method
------
A modified (robust) z-score against a **context-matched** reference group:

    score = 0.6745 · (fare − median) / MAD

The group is ``route · airline · cabin`` when it has at least 30 rows, else ``route · cabin``, else the
cabin-wide baseline. Comparing a Business fare with Economy rows — or a Hyderabad–Bangalore fare with
the whole corpus — is exactly the false-positive mode this cascade avoids.

When MAD is zero (heavily repeated fares in one group) the IQR is used as the scale
(``σ ≈ (p90 − p10) / 2.563``); if that is also zero the detections are reported as
``insufficient_evidence`` instead of assigning an infinite score.

Thresholds (documented, not tuned to look impressive):

* ``|score| < 3.5``            → normal
* ``3.5 ≤ |score| < 5``        → unusual
* ``|score| ≥ 5``              → highly unusual

These are the conventional Iglewicz–Hoaglin cut-offs for the modified z-score (3.5) and a stricter
band for the label "highly unusual". They are distances from a median, **not probabilities**, and the
API never presents them as such.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.logging import get_logger
from backend.app.schemas.anomaly import (
    AnomalyDetectRequest,
    AnomalyDetection,
    AnomalySummaryResponse,
    ReferenceBaseline,
)
from backend.app.schemas.response import ModelRef
from backend.app.services.model_service import ModelService
from backend.app.services.reference_data import MIN_REFERENCE_N, corpus, robust_z

log = get_logger("anomaly")

NORMAL_MAX_Z = 3.5
HIGHLY_UNUSUAL_Z = 5.0

METHOD = "robust_z (modified z-score against a context-matched reference group)"

LIMITATIONS: tuple[str, ...] = (
    "This is anomaly detection, not fraud detection. A flagged fare is statistically unusual for its "
    "reference group; nothing here claims manipulation, error or misconduct.",
    "The score is a distance (modified z-score), not a probability. No p-value or confidence level "
    "is attached to it.",
    "The observed fare is a number the caller supplied. The service cannot verify it against an "
    "airline, a booking system or any live feed.",
    "Reference groups come from a single 2022 collection window of 300,153 historical observations; "
    "they describe that corpus, not today's market.",
    "Groups with fewer than 30 rows are not scored. The detector returns insufficient_evidence "
    "rather than inventing a baseline.",
    "No departure date or booking timestamp exists in the corpus, so the reference group cannot "
    "account for seasonality, weekday or holidays.",
)


def classify(score: float | None) -> tuple[str, str, str]:
    """(classification, severity, direction) from the absolute score.

    Direction is reported even for a normal fare, because "₹250 below the median" is useful context
    and does not imply a flag. Severity stays ``none`` below the 3.5 cut-off.
    """
    if score is None:
        return "normal", "none", "none"
    magnitude = abs(score)
    direction = "none" if magnitude == 0 else ("high" if score > 0 else "low")
    if magnitude < NORMAL_MAX_Z:
        return "normal", "none", direction
    severity = "high" if magnitude >= HIGHLY_UNUSUAL_Z else "moderate"
    classification = "highly_unusual" if magnitude >= HIGHLY_UNUSUAL_Z else "unusual"
    return classification, severity, direction


def score_fare(
    fare: float, median: float, mad: float, p10: float, p90: float
) -> tuple[float | None, str]:
    """Robust z-score with an IQR fallback; ``(None, reason)`` when no scale exists."""
    value = robust_z(fare, median, mad)
    if value == value:  # NaN check without importing math semantics into the caller
        return value, "mad"
    spread = (p90 - p10) / 2.563
    if spread > 0:
        return (fare - median) / spread, "iqr"
    return None, "zero_spread"


class AnomalyService:
    def __init__(self, settings: Settings, model: ModelService, database: Any = None):
        self.settings = settings
        self.model = model
        self.database = database

    def _model_ref(self) -> ModelRef:
        meta = self.model.ensure_ready().metadata
        return ModelRef(
            name=meta.get("display_name", "Random Forest"),
            version=meta.get("model_version", "unknown"),
            family=meta.get("family", "bagging"),
            algorithm=meta.get("selected_model_key") or meta.get("algorithm_detail"),
        )

    def detect(self, payload: AnomalyDetectRequest, request_id: str) -> AnomalyDetection:
        started = time.perf_counter()
        model_estimate: float | None = None
        model_ref: ModelRef | None = None
        # The model call also validates categories/support; an unknown airline or city is a 422 from
        # the predictor, exactly like /predict.
        result = self.model.predict(payload.to_payload())
        model_estimate = float(result["predicted_fare"])
        model_ref = self._model_ref()

        data = corpus(self.settings)
        distribution = (
            None
            if data is None
            else data.distribution(
                payload.source_city,
                payload.destination_city,
                payload.cabin,
                payload.airline,
            )
        )

        if distribution is None or not distribution.sufficient:
            latency_ms = (time.perf_counter() - started) * 1000
            sample = 0 if distribution is None else distribution.n
            log.info(
                "anomaly_insufficient request_id=%s sample=%s latency_ms=%.2f",
                request_id,
                sample,
                latency_ms,
            )
            return AnomalyDetection(
                request_id=request_id,
                detected_at=datetime.now(UTC),
                status="insufficient_evidence",
                classification=None,
                score=None,
                observed_fare=payload.observed_fare,
                expected_fare=None if distribution is None else round(distribution.median, 2),
                model_estimate=model_estimate,
                reason=(
                    "The reference corpus is unavailable for this deployment."
                    if distribution is None
                    else f"Only {sample} comparable observations exist for "
                    f"{distribution.group}; at least {MIN_REFERENCE_N} are required before a fare "
                    "can be called unusual."
                ),
                baseline=None,
                model=model_ref,
                persisted=False,
                limitations=list(LIMITATIONS),
                created_at=datetime.now(UTC),
            )

        score, scale = score_fare(
            payload.observed_fare,
            distribution.median,
            distribution.mad,
            distribution.p10,
            distribution.p90,
        )
        if score is None:
            return AnomalyDetection(
                request_id=request_id,
                detected_at=datetime.now(UTC),
                status="insufficient_evidence",
                classification=None,
                score=None,
                observed_fare=payload.observed_fare,
                expected_fare=round(distribution.median, 2),
                model_estimate=model_estimate,
                reason=(
                    "Every fare in this reference group is identical, so no scale exists to judge "
                    "how far this fare is from typical."
                ),
                baseline=ReferenceBaseline(
                    reference_group=distribution.group,
                    sample_size=distribution.n,
                    median_inr=round(distribution.median, 2),
                    mad_inr=round(distribution.mad, 2),
                    p10_inr=round(distribution.p10, 2),
                    p90_inr=round(distribution.p90, 2),
                    mean_inr=round(distribution.mean, 2),
                    minimum_sample=MIN_REFERENCE_N,
                ),
                model=model_ref,
                persisted=False,
                limitations=list(LIMITATIONS),
                created_at=datetime.now(UTC),
            )

        classification, severity, direction = classify(score)
        residual_pct = (
            round(100 * (payload.observed_fare - distribution.median) / distribution.median, 2)
            if distribution.median > 0
            else None
        )

        if classification == "normal":
            position = "below" if score < 0 else "above"
            reason = (
                f"Within the typical spread of {distribution.group}: the fare is "
                f"{abs(score):.2f} modified z-scores {position} the group median "
                f"({distribution.median:,.0f} INR), inside the 3.5 cut-off."
            )
        elif direction == "high":
            reason = (
                f"Above the typical spread of {distribution.group}: {score:.2f} modified z-scores "
                f"above the median of {distribution.median:,.0f} INR (p90 is "
                f"{distribution.p90:,.0f} INR)."
            )
        else:
            reason = (
                f"Below the typical spread of {distribution.group}: {abs(score):.2f} modified "
                f"z-scores under the median of {distribution.median:,.0f} INR (p10 is "
                f"{distribution.p10:,.0f} INR)."
            )
        if scale == "iqr":
            reason += " MAD was zero in this group, so the IQR was used as the scale."

        persisted = self._persist(
            request_id, payload, distribution, score, classification, residual_pct
        )
        latency_ms = (time.perf_counter() - started) * 1000
        log.info(
            "anomaly_detected request_id=%s classification=%s score=%.3f sample=%d "
            "latency_ms=%.2f persisted=%s",
            request_id,
            classification,
            score,
            distribution.n,
            latency_ms,
            persisted,
        )

        return AnomalyDetection(
            request_id=request_id,
            detected_at=datetime.now(UTC),
            status="scored",
            classification=classification,  # type: ignore[arg-type]
            severity=severity,  # type: ignore[arg-type]
            direction=direction,  # type: ignore[arg-type]
            score=round(score, 4),
            method=METHOD,
            observed_fare=payload.observed_fare,
            expected_fare=round(distribution.median, 2),
            model_estimate=model_estimate,
            residual_pct=residual_pct,
            reason=reason,
            baseline=ReferenceBaseline(
                reference_group=distribution.group,
                sample_size=distribution.n,
                median_inr=round(distribution.median, 2),
                mad_inr=round(distribution.mad, 2),
                p10_inr=round(distribution.p10, 2),
                p90_inr=round(distribution.p90, 2),
                mean_inr=round(distribution.mean, 2),
                minimum_sample=MIN_REFERENCE_N,
            ),
            model=model_ref,
            persistence_note=None if persisted else "The detection was served but not stored.",
            persisted=persisted,
            limitations=list(LIMITATIONS),
            created_at=datetime.now(UTC),
        )

    def _persist(
        self,
        request_id: str,
        payload: AnomalyDetectRequest,
        distribution: Any,
        score: float,
        classification: str,
        residual_pct: float | None,
    ) -> bool:
        if self.database is None or not self.settings.persistence_enabled:
            return False
        try:
            from backend.app.database.intelligence_repository import AnomalyRepository

            with self.database.session() as session:
                AnomalyRepository(session).record(
                    request_id=request_id,
                    detail={
                        "airline": payload.airline,
                        "source_city": payload.source_city,
                        "destination_city": payload.destination_city,
                        "cabin": payload.cabin,
                        "stops": {"zero": 0, "one": 1, "two_or_more": 2}.get(payload.stops, 0),
                        "days_left": payload.days_left,
                        "duration_hours": payload.duration,
                        "observed_fare": payload.observed_fare,
                        "expected_fare": distribution.median,
                        "residual_pct": residual_pct,
                        "score": abs(score),
                        "classification": classification,
                        "method": "robust_z",
                        "reference_group": distribution.group[:64],
                        "reference_size": distribution.n,
                        "data_sufficiency": "sufficient",
                    },
                )
            return True
        except Exception as exc:
            log.warning(
                "anomaly_persist_failed request_id=%s error=%s", request_id, type(exc).__name__
            )
            return False

    # ------------------------------------------------------------------ reads
    def history(self, **filters: Any) -> tuple[list[Any], int]:
        from backend.app.database.intelligence_repository import AnomalyRepository

        with self.database.session() as session:
            return AnomalyRepository(session).list(**filters)

    def summary(self) -> AnomalySummaryResponse:
        from backend.app.database.intelligence_repository import AnomalyRepository

        with self.database.session() as session:
            payload = AnomalyRepository(session).summary()
        return AnomalySummaryResponse(
            total_events=payload["total_events"],
            by_classification=payload["by_classification"],
            by_cabin=payload["by_cabin"],
            insufficient_evidence_events=payload["insufficient_evidence"],
        )
