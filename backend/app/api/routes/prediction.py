"""Prediction and explanation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from backend.app.core.logging import request_id_var
from backend.app.schemas.prediction import ExplanationRequest, PredictionRequest
from backend.app.schemas.response import ExplanationResponse, PredictionResponse

router = APIRouter(prefix="/predict", tags=["prediction"])

ERRORS = {
    422: {"description": "Validation failed (unknown category, out-of-support value, bad shape)."},
    429: {"description": "Rate limit exceeded."},
    503: {"description": "Model or dependency unavailable."},
}


@router.post(
    "",
    response_model=PredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Estimate an airfare",
    description=(
        "Returns a point estimate in INR plus a conformal prediction interval "
        "calibrated per cabin. Categories and supported ranges come from the "
        "trained model's feature schema."
    ),
    responses=ERRORS,
)
async def create_prediction(request: Request, payload: PredictionRequest) -> PredictionResponse:
    service = request.app.state.prediction_service
    return service.estimate(payload, request_id_var.get())


@router.post(
    "/explain",
    response_model=ExplanationResponse,
    status_code=status.HTTP_200_OK,
    summary="Explain an estimate",
    description=(
        "SHAP attribution for one request. Contributions are additive in rupees and "
        "describe the model's reasoning, not causal effects. Cached per input."
    ),
    responses={**ERRORS, 503: {"description": "Explanation unavailable or model missing."}},
)
async def explain_prediction(request: Request, payload: ExplanationRequest) -> ExplanationResponse:
    service = request.app.state.prediction_service
    return service.explain(payload, request_id_var.get())
