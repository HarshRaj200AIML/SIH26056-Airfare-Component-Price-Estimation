"""Contracts for the Phase 12 route and budget optimizer.

Two kinds of candidate exist and they are never conflated:

``direct``
    A supported directional route the model was trained on. The fare is the model estimate for that
    route; the duration is the corpus median for that route unless the caller supplies one.

``theoretical_connecting``
    Two supported legs that share a hub. The fare is the **sum of two independent model estimates**,
    the duration is the **sum of the two scheduled flight times**. No layover, connection
    feasibility, schedule, carrier agreement or through-ticket price exists in this dataset, so the
    candidate is explicitly not bookable and is labelled as an estimate of two separate tickets.

``bookable`` is therefore always false: nothing in this system knows a real itinerary.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.schemas.response import FareEstimate, ModelRef
from backend.app.utils.validators import ensure_finite, normalise_cabin

CandidateKind = Literal["direct", "theoretical_connecting"]
DataQuality = Literal["verified_metadata", "derived", "estimated"]
BudgetStatus = Literal["within", "over", "unknown"]
Feasibility = Literal["feasible", "infeasible", "insufficient_evidence"]

OPTIMIZE_EXAMPLE = {
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "cabin": "Economy",
    "days_left": 15,
    "budget": 5000,
    "airlines": ["IndiGo", "Vistara"],
    "max_duration_hours": 4.0,
}


class RouteOptimizeRequest(BaseModel):
    """An itinerary request plus the budget and constraints to rank candidates against."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [OPTIMIZE_EXAMPLE]},
    )

    source_city: Annotated[
        str, Field(min_length=1, max_length=64, description="Origin city.", examples=["Delhi"])
    ]
    destination_city: Annotated[
        str,
        Field(min_length=1, max_length=64, description="Destination city.", examples=["Mumbai"]),
    ]
    cabin: Annotated[
        str, Field(default="Economy", description="Economy or Business.", examples=["Economy"])
    ] = "Economy"
    days_left: Annotated[
        int,
        Field(default=15, ge=1, le=49, description="Booking window in days (the model supports 1–49)."),
    ] = 15
    budget: Annotated[
        float | None,
        Field(
            default=None,
            gt=0,
            le=1_000_000,
            description="Maximum total fare you will pay, in INR. Optional.",
            examples=[5000],
        ),
    ] = None
    airlines: Annotated[
        list[str] | None,
        Field(
            default=None,
            max_length=6,
            description=(
                "Preferred carriers, in priority order. Omit to compare every carrier that serves "
                "the route; listed carriers are ranked ahead of the rest."
            ),
        ),
    ] = None
    max_duration_hours: Annotated[
        float | None,
        Field(
            default=None,
            gt=0,
            le=60,
            description=(
                "Longest acceptable scheduled flight time. Applied to the sum of flight times for a "
                "connecting candidate, which excludes any layover."
            ),
        ),
    ] = None
    duration: Annotated[
        float | None,
        Field(
            default=None,
            gt=0,
            le=60,
            description=(
                "Optional override for the direct leg's duration. When omitted the corpus median for "
                "that route is used and reported as `duration_source = corpus_median`."
            ),
        ),
    ] = None

    @field_validator("cabin")
    @classmethod
    def _canonical_cabin(cls, value: str) -> str:
        return normalise_cabin(value)

    @field_validator("budget", "max_duration_hours", "duration")
    @classmethod
    def _finite(cls, value: float | None) -> float | None:
        return None if value is None else ensure_finite(value, "amount")

    @field_validator("airlines")
    @classmethod
    def _clean_airlines(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for item in value:
            name = str(item).strip()
            if name and name not in cleaned:
                cleaned.append(name)
        return cleaned or None

    def model_post_init(self, __context: object) -> None:
        if self.source_city.strip().lower() == self.destination_city.strip().lower():
            raise ValueError("source_city and destination_city must differ")


class RankingComponent(BaseModel):
    """One additive term of the transparent ranking score (lower total = better rank)."""

    name: str
    value: float
    note: str


class RouteCandidate(BaseModel):
    candidate_id: str
    kind: CandidateKind
    airline: str
    source_city: str
    destination_city: str
    via_city: str | None = None
    legs: list[str] = Field(default_factory=list, description="Human-readable legs, e.g. 'Delhi→Mumbai'.")
    stops: int = 0
    duration_hours: float | None = None
    duration_source: Literal["request", "corpus_median", "sum_of_legs", "unknown"] = "unknown"
    duration_excludes_layover: bool = False
    estimated_fare: float
    lower_bound: float | None = None
    upper_bound: float | None = None
    interval_width_inr: float | None = None
    relative_half_width_pct: float | None = Field(
        default=None, description="(upper − lower) / 2 / estimate, in percent: model uncertainty."
    )
    budget_status: BudgetStatus = "unknown"
    headroom_inr: float | None = None
    within_duration_limit: bool | None = None
    preferred_airline: bool = False
    rank: int = 0
    score: float = Field(default=0.0, description="Lower is better; see `ranking_components`.")
    ranking_components: list[RankingComponent] = Field(default_factory=list)
    explanation: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    bookable: bool = False
    data_quality: DataQuality = "estimated"


class RouteOptimizeResponse(BaseModel):
    success: bool = True
    request_id: str
    generated_at: datetime
    source_city: str
    destination_city: str
    cabin: str
    days_left: int
    supported: bool = Field(
        description="False when the requested direct route is not in the trained corpus and no "
        "supported two-leg alternative exists."
    )
    unsupported_reason: str | None = None
    direct_supported: bool = False
    direct_estimate: FareEstimate | None = None
    budget: float | None = None
    feasibility: Feasibility
    candidates: list[RouteCandidate] = Field(default_factory=list)
    recommended_candidate_id: str | None = None
    recommendation: str
    ranking_method: str
    limitations: list[str] = Field(default_factory=list)
    model: ModelRef | None = None
    persisted: bool = False
    persistence_note: str | None = None
    created_at: datetime


class AlternativesResponse(BaseModel):
    """Read-only view of the candidates for one pair (nothing is persisted)."""

    success: bool = True
    request_id: str
    generated_at: datetime
    source_city: str
    destination_city: str
    cabin: str
    days_left: int
    supported: bool
    unsupported_reason: str | None = None
    candidates: list[RouteCandidate] = Field(default_factory=list)
    ranking_method: str
    limitations: list[str] = Field(default_factory=list)
    created_at: datetime
