"""Contracts for Phase 13 fare anomaly detection.

Anomaly ≠ fraud. Nothing in this module asserts manipulation, error or misconduct: a fare is compared
with a robust, context-matched reference distribution and described as statistically unusual or not.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.schemas.prediction import PredictionRequest
from backend.app.schemas.response import FareEstimate, ModelRef
from backend.app.utils.validators import ensure_finite

Classification = Literal["normal", "unusual", "highly_unusual"]
DetectionStatus = Literal["scored", "insufficient_evidence"]
Severity = Literal["none", "moderate", "high"]
Direction = Literal["high", "low", "none"]

DETECT_EXAMPLE = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
    "observed_fare": 9500,
}


class AnomalyDetectRequest(PredictionRequest):
    """An itinerary plus a fare to score against its own reference group."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [DETECT_EXAMPLE]},
    )

    observed_fare: Annotated[
        float,
        Field(
            gt=0,
            le=1_000_000,
            description=(
                "The fare to score, in INR. It is treated as a number you supplied, not as a "
                "verified market observation."
            ),
            examples=[9500],
        ),
    ]

    @field_validator("observed_fare")
    @classmethod
    def _finite(cls, value: float) -> float:
        return ensure_finite(value, "observed_fare")


class ReferenceBaseline(BaseModel):
    reference_group: str = Field(description="Group the fare was compared against.")
    sample_size: int
    median_inr: float
    mad_inr: float
    p10_inr: float
    p90_inr: float
    mean_inr: float
    minimum_sample: int = Field(description="Rows a group needs before it can be scored.")


class AnomalyDetection(BaseModel):
    success: bool = True
    request_id: str
    detected_at: datetime
    status: DetectionStatus
    classification: Classification | None = Field(
        default=None,
        description=(
            "normal / unusual / highly_unusual. Null when the evidence is insufficient — the "
            "detector never guesses. Not a statement of fraud, error or manipulation."
        ),
    )
    severity: Severity = "none"
    direction: Direction = "none"
    score: float | None = Field(
        default=None,
        description=(
            "Absolute modified z-score (0.6745 · (x − median) / MAD) against the reference group. "
            "It is a distance from the group's typical fare, not a probability."
        ),
    )
    method: str = Field(default="robust_z")
    observed_fare: float
    expected_fare: float | None = Field(
        default=None, description="Reference-group median for this route, carrier and cabin."
    )
    model_estimate: float | None = None
    residual_pct: float | None = Field(
        default=None, description="(observed − reference median) / reference median, in percent."
    )
    reason: str
    baseline: ReferenceBaseline | None = None
    data_source: str = Field(
        default="training corpus (300,153 historical observations); observed fare supplied by caller"
    )
    model: ModelRef | None = None
    persistence_note: str | None = None
    persisted: bool = False
    limitations: list[str] = Field(default_factory=list)
    created_at: datetime


class AnomalyRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_id: str
    airline: str
    source_city: str
    destination_city: str
    cabin: str
    stops: int
    days_left: int
    duration_hours: float
    observed_fare: float
    expected_fare: float
    residual_pct: float | None
    score: float
    classification: str
    method: str
    reference_group: str
    reference_size: int
    data_sufficiency: str
    created_at: datetime


class AnomalyHistoryResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AnomalyRecordOut]


class AnomalySummaryResponse(BaseModel):
    total_events: int
    by_classification: dict[str, int]
    by_cabin: dict[str, int]
    insufficient_evidence_events: int
    note: str = (
        "Counts are of stored detections only. An anomaly is a statistical description of a fare "
        "against its reference group; it is not evidence of fraud or manipulation."
    )
