"""Contracts for Phase 15 emissions intelligence.

The estimate is a **route-level approximation**:

    distance = great-circle(city centres) × 1.08 routing uplift
    kg CO2  = distance_km × passengers × class factor × CO2 factor
    kg CO2e = the same with the radiative-forcing-inclusive factor

CO2 and CO2e are reported separately and never conflated. Nothing here is a measured emission.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.utils.validators import ensure_finite, normalise_cabin

CabinName = Literal["Economy", "Business"]
DataQuality = Literal["approximate", "estimated", "operational"]

ESTIMATE_EXAMPLE = {
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "cabin": "Economy",
    "passengers": 1,
}

COMPARE_EXAMPLE = {
    "routes": [
        {"source_city": "Delhi", "destination_city": "Mumbai"},
        {"source_city": "Delhi", "destination_city": "Bangalore"},
    ],
    "cabin": "Economy",
    "passengers": 1,
}


class EcoRouteInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_city: Annotated[str, Field(min_length=1, max_length=64)]
    destination_city: Annotated[str, Field(min_length=1, max_length=64)]
    cabin: Annotated[CabinName, Field(default="Economy")] = "Economy"
    passengers: Annotated[int, Field(default=1, ge=1, le=9)] = 1
    stops: Annotated[int, Field(default=0, ge=0, le=3)] = 0

    @field_validator("cabin", mode="before")
    @classmethod
    def _cabin(cls, value: str) -> str:
        return normalise_cabin(value)

    def model_post_init(self, __context: object) -> None:
        if self.source_city.strip().lower() == self.destination_city.strip().lower():
            raise ValueError("source_city and destination_city must differ")


class EcoEstimateRequest(EcoRouteInput):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [ESTIMATE_EXAMPLE]},
    )


class EcoCompareRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [COMPARE_EXAMPLE]},
    )

    routes: Annotated[list[EcoRouteInput], Field(min_length=2, max_length=10)]
    cabin: Annotated[CabinName, Field(default="Economy")] = "Economy"
    passengers: Annotated[int, Field(default=1, ge=1, le=9)] = 1


class EcoAssumption(BaseModel):
    topic: str
    statement: str


class EcoEstimateResponse(BaseModel):
    success: bool = True
    request_id: str
    generated_at: datetime
    source_city: str
    destination_city: str
    cabin: str
    passengers: int
    stops: int
    distance_km: float
    distance_method: str
    distance_uplift_factor: float
    co2_kg_per_passenger: float
    co2e_kg_per_passenger: float
    co2_kg_total: float
    co2e_kg_total: float
    grams_co2e_per_passenger_km: float
    cabin_multiplier: float
    co2_factor_kg_per_pkm: float
    co2e_factor_kg_per_pkm: float
    factor_source: str
    factor_version: str
    methodology_version: str
    data_quality: DataQuality = "approximate"
    confidence: Literal["low", "medium"] = "low"
    assumptions: list[EcoAssumption] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    persisted: bool = False
    created_at: datetime


class EcoComparisonRow(BaseModel):
    source_city: str
    destination_city: str
    cabin: str
    distance_km: float
    co2e_kg_per_passenger: float
    co2_kg_per_passenger: float
    rank: int
    difference_vs_lowest_kg: float
    difference_vs_lowest_pct: float | None


class EcoCompareResponse(BaseModel):
    success: bool = True
    request_id: str
    generated_at: datetime
    cabin: str
    passengers: int
    rows: list[EcoComparisonRow]
    lowest: EcoComparisonRow | None
    lowest_note: str
    methodology_version: str
    factor_source: str
    factor_version: str
    assumptions: list[EcoAssumption] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    created_at: datetime


class EcoMethodologyResponse(BaseModel):
    methodology_version: str
    factor_source: str
    factor_version: str
    units: dict[str, str]
    co2_factor_kg_per_pkm: float
    co2e_factor_kg_per_pkm: float
    cabin_multipliers: dict[str, float]
    distance_method: str
    distance_uplift_factor: float
    per_stop_uplift: float
    city_reference_points: dict[str, dict[str, float]]
    assumptions: list[EcoAssumption]
    limitations: list[str]
    co2_vs_co2e: str
    formula: str
