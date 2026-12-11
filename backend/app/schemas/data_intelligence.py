"""Response contracts for the Phase 23 data-intelligence API.

Every observation carries ``is_live: false`` and ``data_classification: imported_historical`` so an
imported record can never be mistaken for a current price. Counts always add up: total rows equal
accepted + warning + rejected + duplicate.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ProviderKind = Literal["file_upload", "authorized_api"]
JobStatus = Literal["preview", "completed", "completed_with_rejections", "failed"]
RowStatus = Literal["accepted", "warning", "rejected", "duplicate"]


class ProviderStatusOut(BaseModel):
    provider_id: str
    label: str
    kind: ProviderKind
    available: bool
    configured: bool
    reason: str
    required_credentials: list[str] = Field(default_factory=list)
    live_data: bool


class ProvidersResponse(BaseModel):
    providers: list[ProviderStatusOut]
    live_data_available: bool
    file_import_available: bool
    message: str
    disclaimer: str


class IngestionCounts(BaseModel):
    total_rows: int
    blank_rows: int = 0
    accepted_rows: int
    warning_rows: int
    rejected_rows: int
    duplicate_rows: int
    inserted_rows: int
    error_counts: dict[str, int] = Field(default_factory=dict)


class IngestionJobOut(BaseModel):
    job_id: str
    status: JobStatus
    provider: str
    provider_kind: ProviderKind
    filename: str
    file_format: str
    size_bytes: int
    counts: IngestionCounts
    attempt_count: int
    error_message: str | None = None
    created_at: str | None = None
    completed_at: str | None = None


class MappingOut(BaseModel):
    mapping: dict[str, str | None]
    detected: list[str]
    missing: list[str]
    extra: list[str]
    conversions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PreviewRowOut(BaseModel):
    row_number: int
    source_row: int
    source_provider: str
    source_reference: str | None = None
    origin: str
    destination: str
    airline: str
    cabin_class: str
    observed_fare: float | None = None
    currency: str
    observation_timestamp_utc: str | None = None
    departure_datetime_utc: str | None = None
    quality_status: RowStatus
    issue_count: int


class IngestionIssueOut(BaseModel):
    row_number: int
    source_row: int
    severity: Literal["rejected", "warning"]
    code: str
    field: str | None = None
    message: str


class IngestionPreviewResponse(BaseModel):
    job: IngestionJobOut | None = None
    preview_only: bool
    inserted_rows: int
    attempt_count: int
    filename: str
    file_format: str
    size_bytes: int
    encoding: str | None = None
    sheet_name: str | None = None
    columns: list[str]
    mapping: MappingOut
    preview: list[PreviewRowOut]
    preview_truncated: bool
    validation: IngestionCounts
    issues: list[IngestionIssueOut]
    issues_truncated: bool
    file_warnings: list[str] = Field(default_factory=list)
    catalogue_checks_available: bool
    data_classification: str
    disclaimer: str


class IngestionImportResponse(BaseModel):
    job: IngestionJobOut | None = None
    preview_only: bool
    inserted_rows: int
    attempt_count: int
    validation: IngestionCounts
    data_classification: str
    disclaimer: str


class IngestionJobsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[IngestionJobOut]


class IngestionReportResponse(BaseModel):
    job: IngestionJobOut
    total: int
    limit: int
    offset: int
    issues: list[IngestionIssueOut]
    data_classification: str
    disclaimer: str


class ObservationOut(BaseModel):
    observation_id: str
    source_provider: str
    source_reference: str | None = None
    origin: str
    destination: str
    airline: str
    cabin_class: str
    observed_fare: float
    currency: str
    observation_timestamp_utc: str | None = None
    collection_timestamp_utc: str | None = None
    departure_datetime_utc: str | None = None
    booking_datetime_utc: str | None = None
    stops: int | None = None
    flight_duration_hours: float | None = None
    data_quality_status: Literal["accepted", "warning"]
    provenance_metadata: dict[str, Any] | None = None
    is_live: bool
    data_classification: str
    created_at: str | None = None


class ObservationsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ObservationOut]
    disclaimer: str


class FarePointOut(BaseModel):
    observation_id: str
    observed_at: str | None = None
    departure_datetime_utc: str | None = None
    fare: float
    currency: str
    airline: str
    cabin_class: str
    source_provider: str
    data_quality_status: str
    stops: int | None = None


class FareMonthOut(BaseModel):
    period: str
    observations: int
    median_fare: float
    min_fare: float
    max_fare: float


class FareSummaryOut(BaseModel):
    observations: int
    min_fare: float
    median_fare: float
    max_fare: float
    currency: str
    first_observed_at: str | None = None
    last_observed_at: str | None = None


class RouteFareHistoryResponse(BaseModel):
    origin: str
    destination: str
    cabin_class: str | None = None
    points: list[FarePointOut]
    monthly: list[FareMonthOut]
    summary: FareSummaryOut | None = None
    mixed_currency: bool
    currencies: list[str]
    limited_to: int
    note: str
    data_classification: str
    disclaimer: str


class QualityCheckOut(BaseModel):
    code: str
    label: str
    severity: Literal["rejected", "warning"]


class ObservationQualityOut(BaseModel):
    total_observations: int
    by_status: dict[str, int] = Field(default_factory=dict)
    by_provider: dict[str, int] = Field(default_factory=dict)
    by_cabin: dict[str, int] = Field(default_factory=dict)
    route_count: int
    airline_count: int
    latest_observed_at: str | None = None
    earliest_observed_at: str | None = None


class IngestionQualityOut(BaseModel):
    jobs_total: int
    jobs_considered: int
    rejected_by_code: dict[str, int] = Field(default_factory=dict)
    warnings_by_code: dict[str, int] = Field(default_factory=dict)


class QualitySummaryResponse(BaseModel):
    observations: ObservationQualityOut
    ingestion: IngestionQualityOut
    checks: list[QualityCheckOut]
    data_classification: str
    disclaimer: str
