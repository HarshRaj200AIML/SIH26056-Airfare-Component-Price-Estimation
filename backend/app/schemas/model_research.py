"""Typed contracts for the read-only Phase 24 model-research endpoints.

Every number here is copied from a recorded Phase 24 artifact. Nothing is recomputed, simulated or
promoted: the payloads carry ``status_active_model`` so a client cannot mistake a candidate for the
active Phase 3 model.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class ExperimentItem(BaseModel):
    experiment_id: str
    candidate_id: str | None = None
    model_family: str
    stage: str
    status: str
    val_mae: float | None = None
    test_mae: float | None = None
    fit_seconds: float | None = None
    artifact_saved: bool | None = None


class ModelSnapshot(BaseModel):
    experiment_id: str | None = None
    model_label: str | None = None
    model_family: str | None = None
    validation: dict[str, Any] | None = None
    test: dict[str, Any] | None = None


class Improvement(BaseModel):
    validation_mae_delta_inr: float | None = None
    validation_mae_pct: float | None = None
    test_mae_delta_inr: float | None = None
    test_mae_pct: float | None = None
    note: str | None = None


class OverviewResponse(BaseModel):
    success: bool = True
    source: Literal["phase_24"] = "phase_24"
    generated_utc: str | None = None
    status_active_model: str
    promotion: str
    active_model_unchanged: dict[str, Any]
    frozen: ModelSnapshot
    baseline: ModelSnapshot
    improvement: Improvement
    optional_libraries: dict[str, dict[str, Any]]
    optimization: dict[str, Any]
    experiments_completed: int
    experiments_failed: int
    comparison_available: bool
    segments_available: bool
    hzr_business: dict[str, Any]
    note: str


class ExperimentsResponse(BaseModel):
    success: bool = True
    source: Literal["phase_24"] = "phase_24"
    total: int
    limit: int
    offset: int
    items: list[ExperimentItem]
    note: str


class ExperimentDetailResponse(BaseModel):
    success: bool = True
    source: Literal["phase_24"] = "phase_24"
    experiment_id: str
    item: ExperimentItem
    comparison_row: dict[str, Any] | None = None
    rank_movement: dict[str, Any] | None = None
    note: str


class ComparisonResponse(BaseModel):
    success: bool = True
    source: Literal["phase_24"] = "phase_24"
    count: int
    columns: list[str]
    rows: list[dict[str, Any]]
    ranking_rule: str
    note: str


class SegmentRow(BaseModel):
    group: str
    n: int
    sufficient_sample: bool | None = None
    mae: float | None = None
    rmse: float | None = None
    bias: float | None = None
    mape_pct: float | None = None
    p90_abs_error: float | None = None
    median_actual: float | None = None
    median_predicted: float | None = None


class SegmentsResponse(BaseModel):
    success: bool = True
    source: Literal["phase_24"] = "phase_24"
    dimension: str
    available_dimensions: list[str]
    count: int
    limit: int
    offset: int
    items: list[SegmentRow]
    note: str


class LeaderboardResponse(BaseModel):
    success: bool = True
    source: Literal["phase_24"] = "phase_24"
    generated_utc: str | None = None
    status_active_model: str
    promotion: str
    active_model_unchanged: dict[str, Any]
    frozen: ModelSnapshot
    baseline: ModelSnapshot
    improvement: Improvement
    ranking: list[dict[str, Any]]
    rank_movement: list[dict[str, Any]]
    optimization: dict[str, Any]
    optional_libraries: dict[str, dict[str, Any]]
    hzr_business: dict[str, Any]
    artifacts: dict[str, str]
    note: str
