"""Phase 19 explanation endpoints.

No model path, environment value or stack trace is returned here. The heavy work is CPU-bound SHAP
evaluation, so each handler runs it in the threadpool rather than on the event loop. Every POST path
is covered by the existing per-IP rate limiter.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool

from backend.app.core.logging import request_id_var
from backend.app.core.middleware import require_api_key
from backend.app.schemas.explanation import (
    ExplanationAnswerResponse,
    ExplanationBatchRequest,
    ExplanationBatchResponse,
    ExplanationFeaturesResponse,
    ExplanationHealthResponse,
    ExplanationQuestionRequest,
    PredictionExplanationResponse,
)
from backend.app.schemas.prediction import ExplanationRequest

router = APIRouter(prefix="/explanations", tags=["explanations"])

ERRORS = {
    401: {"description": "API key required for bulk explanation (configured deployments only)."},
    422: {"description": "Validation failed or the batch exceeds the configured limit."},
    429: {"description": "Rate limit exceeded."},
    503: {"description": "Model or explanation engine unavailable."},
}


@router.post(
    "/predict",
    response_model=PredictionExplanationResponse,
    summary="Explain one fare estimate",
    description=(
        "Runs the original served model and SHAP TreeExplainer on the same encoded row. Returns the "
        "prediction, empirical interval, baseline, ranked rupee contributions, an explicit additivity "
        "check and deterministic prose. Feature effects are not causal."
    ),
    responses=ERRORS,
)
async def explain_prediction(
    request: Request, payload: ExplanationRequest
) -> PredictionExplanationResponse:
    service = request.app.state.prediction_explanation_service
    return await run_in_threadpool(service.explain, payload, payload.top_k, request_id_var.get())


@router.post(
    "/ask",
    response_model=ExplanationAnswerResponse,
    summary="Ask a grounded question about one explanation",
    description=(
        "The explanation is recomputed server-side from the supplied prediction inputs; the client "
        "cannot inject contributions. Answers are deterministic and limited to the computed SHAP "
        "data and documented limitations. No external AI service is called."
    ),
    responses=ERRORS,
)
async def ask_explanation(
    request: Request, payload: ExplanationQuestionRequest
) -> ExplanationAnswerResponse:
    service = request.app.state.prediction_explanation_service
    return await run_in_threadpool(
        service.ask, payload, payload.question, payload.top_k, request_id_var.get()
    )


@router.post(
    "/batch",
    response_model=ExplanationBatchResponse,
    summary="Explain a bounded list of predictions",
    description=(
        "Preserves input order. Per-row validation or explanation failures are returned in the "
        "matching item instead of discarding the accepted rows. The row and time limits are "
        "configuration values, reported by GET /explanations/health."
    ),
    responses=ERRORS,
    dependencies=[Depends(require_api_key)],
)
async def explain_batch(
    request: Request, payload: ExplanationBatchRequest
) -> ExplanationBatchResponse:
    service = request.app.state.prediction_explanation_service
    return await run_in_threadpool(
        service.explain_batch, payload.items, payload.top_k, request_id_var.get()
    )


@router.get(
    "/features",
    response_model=ExplanationFeaturesResponse,
    summary="Model features, descriptions and explanation limitations",
    description=(
        "Reads the loaded model's own schema. Derived flags are labelled as derived; the response "
        "never contains a filesystem path or an environment value."
    ),
    responses=ERRORS,
)
async def explanation_features(request: Request) -> ExplanationFeaturesResponse:
    service = request.app.state.prediction_explanation_service
    return await run_in_threadpool(service.features)


@router.get(
    "/health",
    response_model=ExplanationHealthResponse,
    summary="Explanation engine availability",
    description=(
        "Reports whether the model and TreeExplainer are ready, the SHAP version, cache size and "
        "configured batch limits. No internal path or infrastructure detail is exposed."
    ),
)
async def explanation_health(request: Request) -> ExplanationHealthResponse:
    service = request.app.state.prediction_explanation_service
    return await run_in_threadpool(service.health)
