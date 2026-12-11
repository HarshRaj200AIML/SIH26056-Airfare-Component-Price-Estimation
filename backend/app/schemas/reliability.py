"""Response contracts for the Phase 25 reliability endpoints.

Every field is copied from recorded evidence. `reliability_category` is a category with documented
rules, never a probability, and interpolation intervals carry their nominal level and measured
coverage so a client cannot present them as a guaranteed fare range.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ReliabilityCategory = Literal["HIGH", "MODERATE", "LOW", "INSUFFICIENT_EVIDENCE", "UNSUPPORTED_INPUT"]
EvidenceStatus = Literal["insufficient", "limited", "moderate", "strong"]
FallbackOutcome = Literal[
    "PREDICTION_AVAILABLE",
    "PREDICTION_WITH_WARNING",
    "INSUFFICIENT_ROUTE_EVIDENCE",
    "OOD_WARNING",
    "UNSUPPORTED_INPUT",
    "CALIBRATION_UNAVAILABLE",
]


class SegmentRow(BaseModel):
    group: str
    n: int
    mae: float | None = None
    rmse: float | None = None
    median_abs_error: float | None = None
    p90_abs_error: float | None = None
    mean_residual: float | None = None
    median_residual: float | None = None
    underprediction_pct: float | None = None
    overprediction_pct: float | None = None
    coverage_pct: float | None = None
    mean_interval_width: float | None = None
    bias_ratio: float | None = None
    evidence_status: EvidenceStatus
    reliability_status: Literal["insufficient", "weak", "acceptable"]
    reliability_category: ReliabilityCategory


class RouteRow(SegmentRow):
    source_city: str
    destination_city: str
    route_id: str


class RouteListResponse(BaseModel):
    success: bool = True
    total: int
    limit: int
    offset: int
    items: list[RouteRow]
    evaluation_split: Literal["test"] = "test"
    min_observations: int
    evidence_version: str
    note: str = (
        "Segments of the recorded Phase 3 test evaluation. Sample thresholds are operational "
        "rules, not statistical guarantees."
    )


class SegmentListResponse(BaseModel):
    success: bool = True
    dimension: str
    available_dimensions: list[str]
    total: int
    limit: int
    offset: int
    items: list[SegmentRow]
    evidence_version: str


class RouteCabinRow(SegmentRow):
    """A cabin slice of one route; the width is the cabin's Mondrian width (not per-route)."""

    half_width_inr: float | None = None
    coverage_note: str | None = None


class RouteDetailResponse(BaseModel):
    success: bool = True
    route_id: str
    source_city: str
    destination_city: str
    overall: SegmentRow | None = None
    by_cabin: list[RouteCabinRow]
    by_airline: list[SegmentRow]
    calibration: dict[str, Any]
    warnings: list[str] = Field(default_factory=list)
    evidence_version: str


class AirlineListResponse(BaseModel):
    success: bool = True
    total: int
    items: list[SegmentRow]
    evidence_version: str


class CabinReliability(BaseModel):
    cabin: str
    n: int
    mae: float | None = None
    coverage_pct: float | None = None
    half_width_inr: float | None = None


class CabinListResponse(BaseModel):
    success: bool = True
    items: list[CabinReliability]
    evidence_version: str


class CalibrationLevel(BaseModel):
    nominal: float
    half_width_inr: float | None = None
    attainable: bool = True
    coverage_pct: float | None = None
    coverage_n: int | None = None


class CalibrationCabin(BaseModel):
    cabin: str
    n_calibration: int
    levels: list[CalibrationLevel]


class CalibrationResponse(BaseModel):
    success: bool = True
    available: bool
    method: str | None = None
    calibration_split: str | None = None
    evaluation_split: str | None = None
    default_level: float | None = None
    by_cabin: list[CalibrationCabin] = Field(default_factory=list)
    overall: list[CalibrationLevel] = Field(default_factory=list)
    phase3_reference: dict[str, Any] = Field(default_factory=dict)
    phase3_comparison: dict[str, Any] = Field(default_factory=dict)
    caveat: str | None = None
    evidence_version: str


class OodFlag(BaseModel):
    dimension: str
    value: Any
    kind: Literal["invalid", "unseen", "rare", "unusual"]
    severity: Literal["low", "medium", "high"]
    explanation: str
    reference: dict[str, Any] = Field(default_factory=dict)


class OodStatusResponse(BaseModel):
    success: bool = True
    available: bool
    evidence_version: str
    known_airlines: int = 0
    known_routes: int = 0
    known_route_airline_pairs: int = 0
    rare_route_airline_pairs: int = 0
    numeric_bands: dict[str, Any] = Field(default_factory=dict)
    thresholds: dict[str, Any] = Field(default_factory=dict)
    rare_examples: list[dict[str, Any]] = Field(default_factory=list)
    categories: dict[str, Any] = Field(default_factory=dict)
    note: str = (
        "Input OOD detection compares an itinerary with the training distribution. It is not fare "
        "anomaly detection and it does not label a rare fare as an error."
    )


class ReliabilityOverviewResponse(BaseModel):
    success: bool = True
    evidence_version: str
    generated_utc: str | None = None
    status_active_model: str
    active_model: dict[str, Any]
    evaluation: dict[str, Any]
    routes: dict[str, Any]
    segments: dict[str, Any]
    calibration: dict[str, Any]
    ood: dict[str, Any]
    hyderabad_bangalore: dict[str, Any] = Field(default_factory=dict)
    note: str


class PredictionIntervalBlock(BaseModel):
    level: float
    lower: float | None = None
    upper: float | None = None
    half_width_inr: float | None = None
    method: str
    calibration_status: Literal["validated", "unavailable"]
    measured_coverage_pct: float | None = None
    #: Which width produced these bounds: the served Phase 3 artifact or the Phase 25 re-derivation.
    source: Literal["served-phase3-conformal", "phase25-calibration"] | None = None
    note: str = (
        "Bounds describe model error on the recorded corpus, not a guaranteed airfare range."
    )


class SegmentHierarchyEntry(BaseModel):
    level: str
    group: str
    n: int
    selected: bool


class FallbackDecision(BaseModel):
    outcome: FallbackOutcome
    serves_prediction: bool
    reason: str


class ReliabilityAssessment(BaseModel):
    """Attached to a prediction; additive, so every Phase 1–24 response field is unchanged."""

    evidence_version: str
    reliability_category: ReliabilityCategory
    confidence_is_probability: bool = False
    evidence_status: EvidenceStatus | None = None
    calibration_status: Literal["validated", "unavailable"] = "unavailable"
    prediction_interval: PredictionIntervalBlock | None = None
    segment: dict[str, Any] | None = None
    segment_hierarchy: list[SegmentHierarchyEntry] = Field(default_factory=list)
    #: Route-level evidence beside the selected slice, so a favourable slice on a weak route is
    #: disclosed rather than hidden.
    route_context: dict[str, Any] | None = None
    ood: dict[str, Any] = Field(default_factory=dict)
    fallback: FallbackDecision
    explanation: str
    rules: list[dict[str, Any]] = Field(default_factory=list)
