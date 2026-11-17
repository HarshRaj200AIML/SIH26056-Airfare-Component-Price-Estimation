"""Contracts for the Buy Now vs Wait advisor.

`AdviceRequest` extends `PredictionRequest`, so the model's own input validation (categories, support
ranges, stops/cabin normalisation, identical-city check) is reused rather than re-implemented. That is
deliberate: two validation paths would drift, and the advisor must never accept an itinerary the
predictor would reject.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.schemas.prediction import PredictionRequest
from backend.app.schemas.response import FareEstimate, ModelRef
from backend.app.utils.validators import ensure_finite

RiskPreference = Literal["low", "medium", "high"]
Decision = Literal["book", "wait", "insufficient_evidence"]
Confidence = Literal["low", "medium", "high", "unknown"]
Position = Literal["below", "inside", "above"]

ADVICE_EXAMPLE = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
    "quoted_fare": 4100.0,
    "max_budget": 5000.0,
    "risk_preference": "medium",
}


class AdviceRequest(PredictionRequest):
    """An itinerary plus the fare you were quoted and (optionally) your budget."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [ADVICE_EXAMPLE]},
    )

    quoted_fare: Annotated[
        float | None,
        Field(
            default=None,
            gt=0,
            le=1_000_000,
            description=(
                "Fare you were quoted, in INR. Optional: without it the API returns the estimate "
                "and its interval, and the decision is INSUFFICIENT_EVIDENCE."
            ),
            examples=[4100.0],
        ),
    ] = None

    max_budget: Annotated[
        float | None,
        Field(
            default=None,
            gt=0,
            le=1_000_000,
            description="Maximum you are willing to pay, in INR. Optional.",
            examples=[5000.0],
        ),
    ] = None

    risk_preference: Annotated[
        RiskPreference,
        Field(
            default="medium",
            description=(
                "How much deviation from the model's expectation you need before acting. 'low' "
                "widens the tolerance band (cautious), 'high' narrows it. It never changes the "
                "model's interval."
            ),
        ),
    ] = "medium"

    @field_validator("quoted_fare", "max_budget")
    @classmethod
    def _finite_money(cls, value: float | None) -> float | None:
        return None if value is None else ensure_finite(value, "fare")


class QuoteComparison(BaseModel):
    quoted_fare: float = Field(description="The fare you supplied, in INR.")
    delta_inr: float = Field(
        description="Quoted fare minus the model estimate (positive = dearer)."
    )
    delta_pct: float = Field(description="The same difference as a percentage of the estimate.")
    position: Position = Field(
        description="Where the quote sits relative to the model's (risk-adjusted) tolerance band."
    )
    within_interval: bool = Field(
        description="True when the quote lies inside the model's conformal interval."
    )
    lower_bound: float | None = Field(default=None, description="Model interval lower bound.")
    upper_bound: float | None = Field(default=None, description="Model interval upper bound.")


class SavingsRange(BaseModel):
    """A possible overpayment, expressed as a range against the model's own band."""

    low_inr: float = Field(description="Quoted fare minus the interval's upper bound, in INR.")
    high_inr: float = Field(description="Quoted fare minus the model's point estimate, in INR.")
    note: str = Field(
        default=(
            "A possible overpayment against the model estimate, not a guaranteed saving: the model "
            "does not forecast fares, so a cheaper price cannot be promised."
        )
    )


class BudgetCheck(BaseModel):
    max_budget: float | None = None
    within_budget: bool | None = Field(
        default=None, description="Whether the quoted fare fits the budget; null when not supplied."
    )
    headroom_inr: float | None = Field(
        default=None, description="Budget minus quoted fare (negative when over budget)."
    )


class AdviceProvenance(BaseModel):
    source: Literal["model_estimate"] = "model_estimate"
    observed: bool = Field(
        default=False, description="True only for real price observations; always false here."
    )
    model_version: str
    confidence: Confidence
    generated_at: datetime
    limitations: list[str]


class AdviceResponse(BaseModel):
    success: bool = True
    request_id: str
    generated_at: datetime
    decision: Decision
    reason_code: str = Field(
        description=(
            "Machine-readable rule that fired: no_quote, interval_too_wide, budget_below_estimate, "
            "over_budget, quote_below_band, quote_above_band, quote_within_band, "
            "interval_unavailable."
        )
    )
    confidence: Confidence
    prediction: FareEstimate
    model: ModelRef
    quote_comparison: QuoteComparison | None = None
    potential_savings: SavingsRange | None = Field(
        default=None,
        description="Only present when the quote is above the interval: a range, never a promise.",
    )
    budget: BudgetCheck = Field(default_factory=BudgetCheck)
    rationale: str
    key_factors: list[str] = Field(
        default_factory=list,
        description="Evidence that drove the decision (quote position, band width, budget, risk).",
    )
    limitations: list[str] = Field(default_factory=list)
    provenance: AdviceProvenance
    persisted: bool = Field(
        default=False, description="Whether the scenario and recommendation were stored."
    )
    scenario_id: str | None = None
    recommendation_id: int | None = None
    created_at: datetime
