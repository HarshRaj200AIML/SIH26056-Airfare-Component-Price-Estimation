"""Contracts for the Phase 19 explanation module.

Every response is assembled from the trained model's SHAP output. Nothing in these schemas accepts a
client-supplied contribution, baseline or conclusion: the question endpoint recomputes the explanation
server-side so an assistant answer can never be grounded in fabricated facts.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.prediction import PredictionRequest
from backend.app.schemas.response import FareEstimate, FeatureContribution, ModelRef

#: The exact wording required for the Phase 19 explanation surface.
EXPLANATION_DISCLAIMER = (
    "These explanations describe how the trained model produced its estimate. They do not establish "
    "causal airline pricing decisions and do not represent live ticket prices."
)


class ExplanationReconciliation(BaseModel):
    """Additivity check: baseline + shown contributions + omitted contributions = final estimate."""

    method: str = "baseline + sum(contributions) + other_contributions_inr"
    reconstructed_fare: float = Field(description="Arithmetic reconstruction from the SHAP parts.")
    final_prediction: float = Field(description="Point estimate returned by the original predictor.")
    difference_inr: float = Field(description="reconstructed_fare - final_prediction.")
    tolerance_inr: float = Field(description="Documented absolute tolerance for the comparison.")
    status: Literal["reconciled", "rounding_difference", "outside_tolerance"]
    within_tolerance: bool
    detail: str


class HumanExplanation(BaseModel):
    """Deterministic prose rendered from the contribution values, never from a language model."""

    summary: str
    baseline_sentence: str
    strongest_influence: str
    bullets: list[str] = Field(default_factory=list)
    interpretation: str
    caveat: str
    generated_by: Literal["deterministic_template"] = "deterministic_template"
    language: Literal["en"] = "en"


class ExplanationFeature(BaseModel):
    feature: str
    label: str
    kind: Literal["input", "derived"]
    dtype: Literal["numeric", "categorical"]
    description: str
    input_field: str | None = None
    supported_values: list[str] | None = None
    support: dict[str, float] | None = None
    default: Any | None = None


class ExplanationMethodInfo(BaseModel):
    id: str
    name: str
    available: bool
    detail: str


class ExplanationFeaturesResponse(BaseModel):
    success: bool = True
    model_version: str
    feature_count: int
    transformed_feature_count: int
    numeric_features: list[str]
    categorical_features: list[str]
    features: list[ExplanationFeature]
    methods: list[ExplanationMethodInfo]
    reconciliation_tolerance_inr: float
    limitations: list[str]
    disclaimer: str = EXPLANATION_DISCLAIMER


class ExplanationHealthResponse(BaseModel):
    success: bool = True
    available: bool
    model_ready: bool
    explainer_ready: bool
    method: str
    shap_version: str | None
    cached_explanations: int
    max_batch_rows: int
    max_batch_seconds: int
    reconciliation_tolerance_inr: float
    limitations: list[str]


class PredictionExplanationResponse(BaseModel):
    success: bool = True
    request_id: str
    prediction: FareEstimate
    model: ModelRef
    baseline_fare: float
    contributions: list[FeatureContribution]
    other_contributions_inr: float
    contributions_omitted: int
    positive_total_inr: float
    negative_total_inr: float
    net_feature_effect_inr: float
    feature_count_evaluated: int
    transformed_feature_count: int
    method: str
    method_detail: str
    shap_version: str | None
    reconciliation: ExplanationReconciliation
    human: HumanExplanation
    methodology: str
    caveat: str
    explanation_cached: bool
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = EXPLANATION_DISCLAIMER
    created_at: datetime


class ExplanationQuestionRequest(PredictionRequest):
    """A question about one prediction; the explanation is recomputed from these inputs."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "examples": [
                {
                    "airline": "IndiGo",
                    "source_city": "Delhi",
                    "destination_city": "Mumbai",
                    "duration": 2.17,
                    "stops": "zero",
                    "days_left": 15,
                    "cabin": "Economy",
                    "question": "What lowered my fare the most?",
                }
            ]
        },
    )

    question: Annotated[
        str,
        Field(
            min_length=2,
            max_length=400,
            description="A question about this prediction's explanation.",
        ),
    ]
    top_k: Annotated[int, Field(default=8, ge=1, le=20)] = 8


class ExplanationAnswerResponse(BaseModel):
    success: bool = True
    request_id: str
    question: str
    intent: str
    grounded: bool = Field(
        description="True when the answer cites facts from this request's computed SHAP explanation."
    )
    answer: str
    facts_used: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    method: str
    assistant: Literal["deterministic_grounded_rules"] = "deterministic_grounded_rules"
    disclaimer: str = EXPLANATION_DISCLAIMER
    created_at: datetime


class ExplanationErrorInfo(BaseModel):
    code: str
    message: str


class ExplanationBatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: Annotated[
        list[PredictionRequest],
        Field(
            min_length=1,
            description="Prediction inputs. The server enforces the configured row limit.",
        ),
    ]
    top_k: Annotated[int, Field(default=6, ge=1, le=20)] = 6


class ExplanationBatchItem(BaseModel):
    index: int
    success: bool
    explanation: PredictionExplanationResponse | None = None
    error: ExplanationErrorInfo | None = None


class ExplanationBatchResponse(BaseModel):
    success: bool = True
    request_id: str
    count: int
    limit: int
    items: list[ExplanationBatchItem]
    duration_ms: float
    disclaimer: str = EXPLANATION_DISCLAIMER
    created_at: datetime


class BatchRowExplanationRequest(BaseModel):
    """Explanation request for selected rows of an existing Phase 18 job."""

    model_config = ConfigDict(extra="forbid")

    row_numbers: Annotated[
        list[int],
        Field(
            min_length=1,
            description="Row numbers from the uploaded file, in the order they should be explained.",
        ),
    ]
    top_k: Annotated[int, Field(default=6, ge=1, le=20)] = 6


class BatchRowExplanationItem(BaseModel):
    row_number: int
    success: bool
    explanation: PredictionExplanationResponse | None = None
    error: ExplanationErrorInfo | None = None


class BatchRowExplanationsResponse(BaseModel):
    success: bool = True
    request_id: str
    job_id: str
    requested: int
    returned: int
    items: list[BatchRowExplanationItem]
    duration_ms: float
    disclaimer: str = EXPLANATION_DISCLAIMER
    created_at: datetime
