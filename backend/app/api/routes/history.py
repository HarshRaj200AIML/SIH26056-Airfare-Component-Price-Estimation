"""Prediction history (PostgreSQL). Guarded by an optional shared API key."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from backend.app.core.config import Settings
from backend.app.core.exceptions import DatabaseUnavailableError
from backend.app.core.middleware import require_api_key
from backend.app.schemas.response import PaginatedPredictions, PredictionRecordOut

router = APIRouter(prefix="/predictions", tags=["history"], dependencies=[Depends(require_api_key)])

ERRORS = {
    401: {"description": "API key required (configured deployments only)."},
    404: {"description": "No prediction with that id."},
    503: {"description": "Prediction history database unavailable."},
}


def _settings(request: Request) -> Settings:
    return request.app.state.settings


@router.get(
    "",
    response_model=PaginatedPredictions,
    summary="List prediction history",
    description=(
        "Newest first, paginated. Single-tenant prototype: every caller sees the "
        "whole history, guarded only by the optional shared API key."
    ),
    responses=ERRORS,
)
async def list_predictions(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200, description="Page size."),
    offset: int = Query(default=0, ge=0, description="Rows to skip."),
) -> PaginatedPredictions:
    settings = _settings(request)
    if not settings.persistence_enabled:
        raise DatabaseUnavailableError(
            "Prediction history is disabled on this deployment.", {"persistence_enabled": False}
        )
    rows, total = request.app.state.prediction_service.history(limit=limit, offset=offset)
    return PaginatedPredictions(
        total=total,
        limit=limit,
        offset=offset,
        items=[PredictionRecordOut.model_validate(row) for row in rows],
    )


@router.get(
    "/{prediction_id}",
    response_model=PredictionRecordOut,
    summary="Get one prediction",
    responses=ERRORS,
)
async def get_prediction(request: Request, prediction_id: int) -> PredictionRecordOut:
    settings = _settings(request)
    if not settings.persistence_enabled:
        raise DatabaseUnavailableError(
            "Prediction history is disabled on this deployment.", {"persistence_enabled": False}
        )
    record = request.app.state.prediction_service.history_item(prediction_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"No prediction with id {prediction_id}."
        )
    return PredictionRecordOut.model_validate(record)
