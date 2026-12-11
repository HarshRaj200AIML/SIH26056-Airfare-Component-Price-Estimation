"""Response contracts. Every endpoint has a typed model so OpenAPI documents the real shape."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.reliability import ReliabilityAssessment

DISCLAIMER_TEXT = (
    "Model estimate from historical dataset patterns — not a live airline quotation. No departure "
    "date or booking timestamp exists in the training data, so no calendar, seasonal or "
    "future-date effect is modelled."
)


class FareEstimate(BaseModel):
    estimated_fare: float = Field(description="Point estimate in INR.")
    currency: Literal["INR"] = "INR"
    lower_bound: float | None = Field(default=None, description="Lower conformal bound (INR).")
    upper_bound: float | None = Field(default=None, description="Upper conformal bound (INR).")
    interval_nominal_coverage: float | None = Field(
        default=None, description="Nominal coverage the interval was calibrated for (0.8 = 80%)."
    )
    interval_empirical_coverage_pct: float | None = Field(
        default=None, description="Coverage measured on the Phase 3 test split, in percent."
    )
    interval_method: str = Field(default="split conformal (Mondrian by cabin)")
    interval_note: str = Field(
        default="Bounds describe model error on the training corpus, not a guaranteed fare range."
    )


class ModelRef(BaseModel):
    name: str = Field(description="Human-readable model name, e.g. 'Random Forest'.")
    version: str = Field(description="Model artefact version, e.g. 'phase3-v1.0.0'.")
    family: str = Field(default="bagging", description="Algorithm family.")
    algorithm: str | None = Field(default=None, description="Registry key of the algorithm.")


class PredictionResponse(BaseModel):
    success: bool = True
    request_id: str
    prediction: FareEstimate
    model: ModelRef
    resolved_inputs: dict[str, Any] = Field(
        description="Inputs as the model received them, including any applied defaults."
    )
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = DISCLAIMER_TEXT
    persisted: bool = Field(description="Whether the record was written to prediction history.")
    created_at: datetime
    message: str = "Estimated airfare generated successfully."
    reliability: ReliabilityAssessment | None = Field(
        default=None,
        description=(
            "Phase 25 reliability assessment: category, empirical interval, evidence sufficiency "
            "and input OOD flags. Additive — null when the reliability evidence is unavailable. "
            "The category is not a probability."
        ),
    )


class FeatureContribution(BaseModel):
    feature: str = Field(description="Input feature that moved the prediction.")
    label: str = Field(description="Frontend-friendly label for the feature.")
    contribution_inr: float = Field(description="Signed rupee contribution to this prediction.")
    direction: Literal["increases_fare", "decreases_fare"]
    impact_share_pct: float = Field(description="Share of total absolute attribution, in percent.")
    input_value: str | None = Field(default=None, description="Value supplied for this feature.")


class ExplanationResponse(BaseModel):
    success: bool = True
    request_id: str
    prediction: FareEstimate
    model: ModelRef
    baseline_fare: float = Field(description="Model output before this row's feature effects.")
    contributions: list[FeatureContribution]
    other_contributions_inr: float = Field(
        default=0.0,
        description=(
            "Combined rupee effect of the features omitted by top_k. baseline_fare + "
            "sum(contributions) + other_contributions_inr equals the point estimate."
        ),
    )
    contributions_omitted: int = Field(
        default=0, description="How many source features top_k left out of the response."
    )
    positive_total_inr: float = Field(description="Sum of fare-increasing contributions.")
    negative_total_inr: float = Field(description="Sum of fare-decreasing contributions.")
    methodology: str = Field(description="How the attributions were computed.")
    caveat: str = Field(description="Why these are not causal effects.")
    explanation_cached: bool = False
    created_at: datetime


# --------------------------------------------------------------------- catalogs
class AirlinesResponse(BaseModel):
    count: int
    airlines: list[str]


class RouteItem(BaseModel):
    route_id: str
    source_city: str
    destination_city: str


class RoutesResponse(BaseModel):
    count: int
    routes: list[RouteItem]


class CabinItem(BaseModel):
    cabin: str
    interval_half_width_inr: float | None = Field(
        default=None, description="Mondrian conformal half-width for this cabin."
    )
    measured_coverage_pct: float | None = Field(
        default=None, description="Coverage measured on the Phase 3 test split."
    )


class CabinsResponse(BaseModel):
    count: int
    cabins: list[CabinItem]


class StopsResponse(BaseModel):
    count: int
    stops: list[str]
    note: str = "Stop categories are the labels accepted by the Phase 3 inference contract."


# ------------------------------------------------------------------ model info
class DatasetInfo(BaseModel):
    name: str
    rows: int
    features: int
    airlines: int
    routes: int
    booking_window: str
    cabins: str
    source_note: str


class MetricBlock(BaseModel):
    n: int | None = None
    mae: float | None = None
    rmse: float | None = None
    r2: float | None = None
    mdape_pct: float | None = None
    p90_abs_error: float | None = None
    bias_mean_error: float | None = None


class IntervalInfo(BaseModel):
    method: str
    nominal_coverage: float | None = None
    empirical_coverage_pct: float | None = None
    half_width_by_cabin: dict[str, float] = Field(default_factory=dict)
    coverage_by_cabin: dict[str, Any] = Field(default_factory=dict)
    caveat: str


class ModelInfoResponse(BaseModel):
    name: str
    version: str
    family: str
    target: str
    selection_rule: str
    dataset: DatasetInfo
    numeric_features: list[str]
    categorical_features: list[str]
    metrics: dict[str, MetricBlock]
    interval: IntervalInfo
    limitations: list[str]
    known_weaknesses: list[str] = Field(default_factory=list)
    compatible: bool = True
    warnings: list[str] = Field(default_factory=list)


# -------------------------------------------------------------------- history
class PredictionRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_id: str
    airline: str
    source_city: str
    destination_city: str
    duration_hours: float
    stops: int
    days_left: int
    cabin: str
    predicted_fare: float
    lower_bound: float | None
    upper_bound: float | None
    model_version: str
    latency_ms: float | None
    created_at: datetime


class PaginatedPredictions(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[PredictionRecordOut]


# ---------------------------------------------------------------------- health
class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    uptime_seconds: float
    model: dict[str, Any]
    database: dict[str, Any]


class ReadinessResponse(BaseModel):
    ready: bool
    checks: dict[str, Any]
    message: str
