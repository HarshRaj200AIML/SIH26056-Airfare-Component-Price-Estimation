"""Typed contracts for the read-only Phase 21 model-evaluation dashboard."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ModelKey = Literal[
    "original_random_forest", "rf_tuned", "extra_trees", "gradient_boosting", "hist_gradient_boosting"
]
CandidateKey = Literal["rf_tuned", "extra_trees", "gradient_boosting", "hist_gradient_boosting"]


class ModelSummary(BaseModel):
    key: str
    name: str
    algorithm: str
    status: Literal["active", "experimental"]
    approved: bool
    cv_mae: float
    cv_mae_std: float | None = None
    validation_mae: float
    validation_rmse: float | None = None
    test_mae: float
    test_rmse: float
    test_r2: float
    test_mdape_pct: float | None = None
    test_p90_abs_error: float | None = None
    test_bias: float | None = None
    fit_seconds: float | None = None
    artifact_bytes: int | None = None
    canonical_prediction: float | None = None


class SelectionGuard(BaseModel):
    key: str
    label: str
    threshold: str
    passed: bool
    evidence: str


class SelectionSummary(BaseModel):
    selected: str
    retain_original: bool
    rationale: str
    baseline: dict[str, Any]
    guards: list[SelectionGuard]
    candidates: list[dict[str, Any]]
    rule: dict[str, Any]
    test_split_used: bool


class OverviewResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    active_model: ModelSummary
    best_test_candidate: ModelSummary
    active_statement: str
    hgb_statement: str
    approved_model_key: str
    evaluated_model_count: int
    candidate_count: int
    experimental_candidate_count: int
    selection: SelectionSummary
    note: str


class ModelsResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    count: int
    models: list[ModelSummary]
    note: str


class ComparisonResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    models: list[ModelSummary]
    metric_definitions: list[dict[str, str]]
    note: str


class RouteRow(BaseModel):
    level: str
    n: int
    baseline_mae: float
    candidate_mae: float
    delta_mae: float
    delta_mae_pct: float
    better: Literal["original", "candidate", "tie"]
    small_sample: bool
    is_documented_weak_segment: bool
    warning: str | None = None


class RouteResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    candidate_key: str
    candidate_name: str
    total: int
    limit: int
    offset: int
    items: list[RouteRow]
    note: str


class AirlineRow(BaseModel):
    level: str
    n: int
    baseline_mae: float
    candidate_mae: float
    delta_mae: float
    delta_mae_pct: float
    better: Literal["original", "candidate", "tie"]
    small_sample: bool
    warning: str | None = None


class AirlineResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    candidate_key: str
    candidate_name: str
    total: int
    limit: int
    offset: int
    items: list[AirlineRow]
    note: str


class CabinRow(BaseModel):
    level: str
    n: int
    baseline_mae: float
    baseline_rmse: float
    baseline_r2: float | None
    candidate_mae: float
    candidate_rmse: float
    candidate_r2: float | None
    delta_mae: float
    delta_mae_pct: float
    better: Literal["original", "candidate", "tie"]
    small_sample: bool


class CabinResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    candidate_key: str
    candidate_name: str
    total: int
    limit: int
    offset: int
    items: list[CabinRow]
    economy_regression_pct: float | None = None
    note: str


class ResidualResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    test_rows: int
    by_model: dict[str, dict[str, Any]]
    error_by_actual_price_decile: list[dict[str, Any]]
    weak_segment: list[dict[str, Any]]
    percentiles: list[dict[str, Any]]
    histogram_available: bool
    histogram_reason: str
    actual_vs_predicted_available: bool
    actual_vs_predicted_reason: str
    note: str


class ExperimentRow(BaseModel):
    model_key: str
    name: str
    status: Literal["active", "experimental"]
    algorithm: str
    training_configuration: dict[str, Any]
    search: dict[str, Any] | None
    cv_strategy: str
    random_seed: int | None
    training_seconds: float | None
    search_seconds: float | None
    cv_seconds: float | None
    artifact_bytes: int | None
    predict_ms_per_1000_rows: float | None
    test_mae: float
    test_rmse: float
    test_r2: float
    result: str


class ExperimentsResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    experiments: list[ExperimentRow]
    note: str


class LimitationsResponse(BaseModel):
    success: bool = True
    source: str = "phase_20"
    dataset: dict[str, Any]
    evaluation: dict[str, Any]
    limitations: list[str]
    source_references: list[str]
    note: str
