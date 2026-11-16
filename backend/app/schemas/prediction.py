"""Request contracts for the prediction endpoints.

Category membership, support ranges and cross-field rules that depend on the *trained model* are
enforced by the Phase 3 predictor (single source of truth, driven by feature_schema.json). Pydantic
enforces transport-level rules here: required fields, types, sign, finiteness and payload shape.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.utils.validators import (
    ensure_finite,
    normalise_cabin,
    normalise_slot,
    normalise_stops,
)

EXAMPLE = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
}


class PredictionRequest(BaseModel):
    """One fare-estimation request. Field names match the Phase 3 model inputs exactly."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [EXAMPLE]},
    )

    airline: Annotated[
        str,
        Field(
            min_length=1,
            max_length=64,
            description="Carrier name, e.g. 'IndiGo'.",
            examples=["IndiGo"],
        ),
    ]
    source_city: Annotated[
        str,
        Field(
            min_length=1,
            max_length=64,
            description="Origin city, e.g. 'Delhi'.",
            examples=["Delhi"],
        ),
    ]
    destination_city: Annotated[
        str,
        Field(
            min_length=1,
            max_length=64,
            description="Destination city, e.g. 'Mumbai'.",
            examples=["Mumbai"],
        ),
    ]
    duration: Annotated[
        float,
        Field(gt=0, le=60, description="Scheduled flight duration in hours.", examples=[2.17]),
    ]
    stops: Annotated[
        str,
        Field(
            min_length=1,
            max_length=20,
            description="Stop category: zero | one | two_or_more.",
            examples=["zero"],
        ),
    ]
    days_left: Annotated[
        int,
        Field(
            ge=1,
            le=365,
            description="Days between booking and departure " "(the model supports 1–49).",
            examples=[15],
        ),
    ]
    cabin: Annotated[
        str,
        Field(
            min_length=1,
            max_length=32,
            description="Cabin class: Economy | Business.",
            examples=["Economy"],
        ),
    ]
    departure_slot: Annotated[
        str | None,
        Field(
            default=None,
            max_length=32,
            description="Optional day-part of departure (Early_Morning, Morning, Afternoon, "
            "Evening, Night, Late_Night). Defaults to Morning.",
        ),
    ] = None
    arrival_slot: Annotated[
        str | None,
        Field(
            default=None,
            max_length=32,
            description="Optional day-part of arrival. Defaults to Afternoon.",
        ),
    ] = None

    @field_validator("duration")
    @classmethod
    def _finite_duration(cls, value: float) -> float:
        return ensure_finite(value, "duration")

    @field_validator("stops")
    @classmethod
    def _canonical_stops(cls, value: str) -> str:
        return normalise_stops(value)

    @field_validator("cabin")
    @classmethod
    def _canonical_cabin(cls, value: str) -> str:
        return normalise_cabin(value)

    @field_validator("departure_slot", "arrival_slot")
    @classmethod
    def _canonical_slot(cls, value: str | None) -> str | None:
        return normalise_slot(value)

    @model_validator(mode="after")
    def _cities_differ(self) -> PredictionRequest:
        if self.source_city.strip().lower() == self.destination_city.strip().lower():
            raise ValueError("source_city and destination_city must differ")
        return self

    def to_payload(self) -> dict[str, Any]:
        """Dict in the shape the Phase 3 predictor consumes (omits unset optional fields)."""
        return {key: value for key, value in self.model_dump().items() if value is not None}


class ExplanationRequest(PredictionRequest):
    """Prediction request plus how many attributions to return."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [{**EXAMPLE, "top_k": 8}]},
    )

    top_k: Annotated[
        int,
        Field(default=8, ge=1, le=20, description="Number of top contributing features to return."),
    ] = 8
