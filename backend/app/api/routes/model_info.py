"""Model information for the frontend's 'about this model' panel.

Returns metrics, features, interval methodology and limitations. Filesystem paths, environment
variables and secrets are never included.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from backend.app.schemas.response import ModelInfoResponse

router = APIRouter(prefix="/model-info", tags=["model"])


@router.get(
    "",
    response_model=ModelInfoResponse,
    summary="Model card",
    description="Version, dataset summary, features, metrics, interval method and known "
    "limitations of the served model.",
    responses={503: {"description": "Model not loaded."}},
)
async def model_info(request: Request) -> ModelInfoResponse:
    return ModelInfoResponse(**request.app.state.model_service.model_info())
