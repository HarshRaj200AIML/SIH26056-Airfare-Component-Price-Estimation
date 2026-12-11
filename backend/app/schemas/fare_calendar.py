"""Contracts for the Smart Fare Calendar.

The calendar varies exactly one input — `days_left` — and nothing else. It is therefore *not* a date
calendar: the corpus has no departure date, so the axis is "days before departure" and the response
says so in two mandatory fields (`axis`, `date_effects_available`) that a UI cannot drop without
breaking its own type.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.schemas.prediction import PredictionRequest
from backend.app.schemas.response import FareEstimate, ModelRef

SUPPORTED_DAYS_LEFT_MIN = 1
SUPPORTED_DAYS_LEFT_MAX = 49
MAX_WINDOWS = 31

CALENDAR_EXAMPLE = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "cabin": "Economy",
    "days_left": [1, 7, 14, 21, 28, 35, 42, 49],
}


class FareCalendarRequest(PredictionRequest):
    """One itinerary, compared across booking windows.

    Everything except `days_left` is inherited from `PredictionRequest`, so duration support, stop and
    cabin normalisation and the same-city rule are the predictor's, not a second copy. Only the axis
    changes: a scalar `days_left` becomes a bounded, de-duplicated list.
    """

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [CALENDAR_EXAMPLE]},
    )

    days_left: Annotated[
        list[int] | None,
        Field(
            default=None,
            min_length=1,
            max_length=MAX_WINDOWS,
            description=(
                f"Booking windows to compare, in days before departure ({SUPPORTED_DAYS_LEFT_MIN}–"
                f"{SUPPORTED_DAYS_LEFT_MAX}), at most {MAX_WINDOWS} values. Omit for the default "
                "set (1, 7, 14, 21, 28, 35, 42, 49)."
            ),
            examples=[[1, 7, 14, 21, 28]],
        ),
    ] = None

    @field_validator("days_left")
    @classmethod
    def _validate_windows(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        out_of_range = [
            day
            for day in value
            if day < SUPPORTED_DAYS_LEFT_MIN or day > SUPPORTED_DAYS_LEFT_MAX
        ]
        if out_of_range:
            raise ValueError(
                f"days_left values must be between {SUPPORTED_DAYS_LEFT_MIN} and "
                f"{SUPPORTED_DAYS_LEFT_MAX}; got {sorted(set(out_of_range))}"
            )
        duplicates = sorted({day for day in value if value.count(day) > 1})
        if duplicates:
            raise ValueError(f"days_left values must be unique; duplicated {duplicates}")
        return sorted(value)

    def itinerary_payload(self) -> dict[str, object]:
        """The single-window payload, exactly as `/predict` receives it."""
        payload: dict[str, object] = {
            "airline": self.airline,
            "source_city": self.source_city,
            "destination_city": self.destination_city,
            "duration": self.duration,
            "stops": self.stops,
            "cabin": self.cabin,
        }
        if self.departure_slot is not None:
            payload["departure_slot"] = self.departure_slot
        if self.arrival_slot is not None:
            payload["arrival_slot"] = self.arrival_slot
        return payload


class CalendarWindow(BaseModel):
    """One booking window: the model's estimate and its own conformal interval."""

    days_left: int = Field(description="Days between booking and departure (scenario axis).")
    estimated_fare: float = Field(description="Model point estimate in INR.")
    lower_bound: float | None = Field(default=None, description="Conformal lower bound (INR).")
    upper_bound: float | None = Field(default=None, description="Conformal upper bound (INR).")
    interval_nominal_coverage: float | None = None
    interval_empirical_coverage_pct: float | None = None
    confidence: Literal["low", "medium", "high", "unknown"] = Field(
        description="Interval-width confidence for this window (see model_limitations.md)."
    )
    rank: int = Field(description="1 = lowest model estimate. Ties break on smaller days_left.")
    label: Literal["lowest", "highest", "typical", "only"] = Field(
        description="Presentation label; never an instruction about when to book."
    )
    is_lowest: bool = False
    is_highest: bool = False
    difference_from_lowest_inr: float = Field(
        default=0.0, description="This estimate minus the lowest estimate (0 for the lowest)."
    )
    difference_from_lowest_pct: float | None = Field(
        default=None, description="The same difference as a percentage of the lowest estimate."
    )
    overlaps_lowest_interval: bool = Field(
        default=False,
        description=(
            "True when this window's interval intersects the lowest window's interval, i.e. the "
            "ranking between them is inside the model's own error."
        ),
    )


class CalendarSummary(BaseModel):
    lowest: CalendarWindow | None = Field(
        default=None, description="Window with the lowest model estimate."
    )
    highest: CalendarWindow | None = Field(default=None)
    windows_compared: int
    span_inr: float | None = Field(
        default=None, description="Highest estimate minus lowest estimate."
    )
    span_pct: float | None = Field(
        default=None, description="Span as a percentage of the lowest estimate."
    )
    meaningful_difference: bool = Field(
        default=False,
        description=(
            "True only when the lowest window's interval does not overlap any other window and the "
            "span is at least the documented threshold; otherwise the ranking is within model error."
        ),
    )
    indistinguishable_from_lowest: list[int] = Field(
        default_factory=list,
        description="days_left values whose interval overlaps the lowest window's interval.",
    )
    ranking_method: str = Field(
        default="ascending model estimate; ties broken by smaller days_left"
    )
    comparison_note: str = Field(description="Plain-language, non-promissory comparison summary.")


class CalendarProvenance(BaseModel):
    source: Literal["model_estimate"] = "model_estimate"
    observed: Literal[False] = False
    model_version: str
    confidence: Literal["low", "medium", "high", "unknown"]
    generated_at: datetime
    limitations: list[str]


class FareCalendarResponse(BaseModel):
    success: bool = True
    request_id: str
    generated_at: datetime
    axis: Literal["days_left"] = Field(
        default="days_left",
        description="Always 'days_left': this is a booking-window axis, never a calendar date.",
    )
    date_effects_available: Literal[False] = Field(
        default=False,
        description=(
            "False because the corpus has no departure date or booking timestamp, so weekday, "
            "month, season and holiday effects are not modelled."
        ),
    )
    basis: Literal["scenario"] = "scenario"
    currency: Literal["INR"] = "INR"
    itinerary: dict[str, object] = Field(
        description="Resolved itinerary the model received (airline, route, cabin, stops, duration)."
    )
    supported_days_left: dict[str, int] = Field(
        description="Booking window the model was trained on, e.g. {'min': 1, 'max': 49}."
    )
    windows: list[CalendarWindow]
    summary: CalendarSummary
    comparison_point: FareEstimate | None = Field(
        default=None,
        description=(
            "The lowest window's estimate in the shared `FareEstimate` shape, so clients can reuse "
            "existing rendering. Still a model estimate, never an observed fare."
        ),
    )
    model: ModelRef
    methodology: str
    limitations: list[str]
    provenance: CalendarProvenance
    created_at: datetime
