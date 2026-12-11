"""Schemas for the Phase 18 batch dataset upload and prediction API.

Every row carries a stable row number, its classification and the reasons behind it, so a report can
always be traced back to the file the user uploaded. Predictions are never invented here: a row only
has a fare when the trained model produced one.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

RowStatus = Literal["valid", "warning", "invalid", "predicted", "prediction_failed"]
JobStatus = Literal["awaiting_prediction", "predicted"]


class BatchLimits(BaseModel):
    """The configured, non-negotiable limits a single upload is measured against."""

    max_upload_bytes: int
    max_rows: int
    max_columns: int
    max_cell_chars: int
    max_processing_seconds: int
    retention_minutes: int
    max_concurrent_jobs: int
    supported_formats: list[str]


class ColumnMappingEntry(BaseModel):
    input_field: str
    column: str | None
    required: bool
    matched: bool
    note: str | None = None


class MappingReport(BaseModel):
    """What the detector matched, what it could not, and what it deliberately left out."""

    mapping: dict[str, str | None]
    detected: list[str]
    missing: list[str]
    extra: list[str]
    ignored_columns: list[str]
    conversions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    actual_fare_column: str | None = None


class RowIssue(BaseModel):
    code: str
    field: str | None = None
    message: str


class RowResult(BaseModel):
    row_number: int
    source_row: int
    status: RowStatus
    inputs: dict[str, Any] = Field(default_factory=dict)
    issues: list[RowIssue] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    predicted_fare: float | None = None
    interval_lower: float | None = None
    interval_upper: float | None = None
    model_version: str | None = None
    actual_fare: float | None = None
    error_pct: float | None = None


class ValidationSummary(BaseModel):
    total_rows: int
    blank_rows: int
    valid_rows: int
    warning_rows: int
    invalid_rows: int
    error_counts: dict[str, int] = Field(default_factory=dict)


class DatasetInfo(BaseModel):
    job_id: str
    status: JobStatus
    filename: str
    size_bytes: int
    file_format: str
    encoding: str | None = None
    sheet_name: str | None = None
    uploaded_at: str
    expires_at: str
    model_version: str | None = None


class UploadResponse(DatasetInfo):
    limits: BatchLimits
    columns: list[str]
    mapping: MappingReport
    mapping_entries: list[ColumnMappingEntry]
    preview: list[dict[str, Any]]
    preview_truncated: bool
    validation: ValidationSummary
    issues: list[RowResult]
    issues_truncated: bool
    file_warnings: list[str] = Field(default_factory=list)
    disclaimer: str
    retention_note: str


class BatchActionRequest(BaseModel):
    """Optional overrides for the validate/predict step."""

    mapping: dict[str, str] | None = None
    include_actual_fare_evaluation: bool = False


class DistributionBucket(BaseModel):
    label: str
    lower: float
    upper: float
    count: int


class PredictionSummary(BaseModel):
    rows_total: int
    valid_rows: int
    invalid_rows: int
    predicted_rows: int
    failed_rows: int
    duration_ms: float
    model_version: str
    mean_fare: float | None = None
    min_fare: float | None = None
    max_fare: float | None = None
    mean_interval_width: float | None = None
    distribution: list[DistributionBucket] = Field(default_factory=list)
    stopped_at_time_limit: bool = False
    max_processing_seconds: int
    already_processed: bool = False
    evaluation_enabled: bool = False


class Pagination(BaseModel):
    total: int
    limit: int
    offset: int
    query: str | None = None
    sort: str
    order: Literal["asc", "desc"]


class ResultsResponse(BaseModel):
    job_id: str
    status: JobStatus
    generated_at: str
    model_version: str | None = None
    disclaimer: str
    interval_note: str
    validation: ValidationSummary
    summary: PredictionSummary | None = None
    pagination: Pagination
    items: list[RowResult]
    evaluation_enabled: bool


class ErrorsResponse(BaseModel):
    job_id: str
    total_rows: int
    invalid_rows: int
    failed_prediction_rows: int
    error_counts: dict[str, int]
    rows: list[RowResult]
    truncated: bool
    file_warnings: list[str]
    message: str


class UnlimitedUploadResponse(BaseModel):
    """The result of an upload with no row or size limit: a summary plus a results download."""

    job_id: str
    filename: str
    size_bytes: int
    columns: list[str]
    rows_total: int
    predicted_rows: int
    invalid_rows: int
    failed_rows: int
    mean_fare: float | None = None
    min_fare: float | None = None
    max_fare: float | None = None
    duration_seconds: float
    error_counts: dict[str, int]
    file_warnings: list[str]
    download_url: str
    retention_note: str
