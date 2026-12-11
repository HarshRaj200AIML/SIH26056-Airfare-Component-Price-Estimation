"""Response schemas for the read-only Phase 26 temporal-intelligence endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Stats(BaseModel):
    """One fare sample's descriptive summary. No field is an estimate or a forecast."""

    model_config = ConfigDict(extra="allow")

    n: int = Field(ge=0, description="Observed rows in this sample")
    mean: float | None = None
    median: float | None = None
    min: float | None = None
    max: float | None = None
    std: float | None = Field(default=None, description="Sample standard deviation (ddof=1)")
    p25: float | None = None
    p50: float | None = None
    p75: float | None = None
    p90: float | None = None
    iqr: float | None = None
    outlier_count: int = 0
    outlier_pct: float | None = None
    trimmed_n: int = 0
    trimmed_mean: float | None = None
    trimmed_median: float | None = None
    insufficient: bool = False


class GroupStats(Stats):
    group: str | None = None
    evidence_status: str | None = None


class Capability(BaseModel):
    historical_distribution: str
    booking_window_analysis: str
    route_and_airline_comparison: str
    true_time_series_forecasting: str
    code: str = Field(description="Machine-readable capability statement")
    reason: str


class OverviewResponse(BaseModel):
    evidence_version: str
    active_model: dict[str, Any]
    dataset: dict[str, Any]
    coverage: dict[str, Any]
    capability: Capability
    note: str


class FareDistributionResponse(BaseModel):
    overall: Stats
    by_cabin: list[dict[str, Any]]
    by_airline: list[dict[str, Any]]
    by_route: list[dict[str, Any]]
    by_stops: list[dict[str, Any]]
    by_duration: list[dict[str, Any]]
    unit: str
    note: str
    applied_filter: dict[str, str | None] = Field(default_factory=dict)


class BookingWindowBucket(Stats):
    bucket: str
    label: str
    min_days: int
    max_days: int
    share_pct: float


class BookingWindowsResponse(BaseModel):
    buckets: list[BookingWindowBucket]
    adjacent_overlap: list[dict[str, Any]]
    observed_range: dict[str, int | None]
    summary: dict[str, Any]
    by_cabin: list[dict[str, Any]]
    by_airline: list[dict[str, Any]]
    unit: str
    selected: dict[str, Any] | None = None
    applied_filter: dict[str, str | None] = Field(default_factory=dict)


class RouteRow(Stats):
    route_id: str
    source_city: str
    destination_city: str
    cabins: list[dict[str, Any]]
    airlines: list[dict[str, Any]]
    airline_count: int
    booking_window: list[dict[str, Any]]
    reliability: dict[str, Any] | None = None
    evidence_status: str | None = None


class RouteListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[RouteRow]
    note: str
    sort: str
    order: str


class RouteDetailResponse(RouteRow):
    available: bool = True
    note: str


class AirlineRow(Stats):
    airline: str
    routes_served: int
    cabins: list[dict[str, Any]]
    comparison: str
    booking_window: list[dict[str, Any]]
    reliability: dict[str, Any] | None = None


class AirlineListResponse(BaseModel):
    total: int
    items: list[AirlineRow]
    comparison_note: str
    reference_median_by_cabin: dict[str, float]
    applied_filter: dict[str, str | None] = Field(default_factory=dict)


class CabinListResponse(BaseModel):
    items: list[dict[str, Any]]
    note: str


class ExperimentRow(BaseModel):
    model_config = ConfigDict(extra="allow")

    experiment_id: str
    model_name: str
    status: str
    status_active_model: str
    family: str | None = None


class ExperimentsResponse(BaseModel):
    generated_utc: str | None = None
    seed: int | None = None
    sample_rows: int | None = None
    total: int
    items: list[ExperimentRow]
    active_model: str
    promotion_policy: str


class ForecastResearchResponse(BaseModel):
    generated_utc: str | None = None
    capability: Capability
    target: str
    why_no_time_series: list[str]
    protocol: dict[str, str]
    experiments: list[dict[str, Any]]
    calibration: dict[str, Any]
    decision: dict[str, Any]
    active_model_note: str


class LimitationItem(BaseModel):
    id: str
    title: str
    detail: str


class DataLimitationsResponse(BaseModel):
    evidence_version: str
    capability: Capability
    items: list[LimitationItem]
    notice: str

