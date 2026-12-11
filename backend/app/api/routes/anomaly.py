"""Phase 13 anomaly detection endpoints.

Detection is a statistical comparison with a context-matched reference group. It is **not** fraud
detection, and the API says so in the response itself.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from backend.app.core.config import Settings
from backend.app.core.exceptions import DatabaseUnavailableError
from backend.app.core.logging import request_id_var
from backend.app.schemas.anomaly import (
    AnomalyDetectRequest,
    AnomalyDetection,
    AnomalyHistoryResponse,
    AnomalyRecordOut,
    AnomalySummaryResponse,
)

router = APIRouter(prefix="/anomalies", tags=["anomalies"])

ERRORS = {
    422: {"description": "Unknown airline/city, out-of-support value, or non-positive fare."},
    429: {"description": "Rate limit exceeded."},
    503: {"description": "Model or database unavailable."},
}


def _require_persistence(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    if not settings.persistence_enabled:
        raise DatabaseUnavailableError(
            "Anomaly history is disabled on this deployment.", {"persistence_enabled": False}
        )
    return settings


@router.post(
    "/detect",
    response_model=AnomalyDetection,
    status_code=status.HTTP_200_OK,
    summary="Score a fare against its reference group",
    description=(
        "Computes a modified z-score (0.6745 · (x − median) / MAD) for the supplied fare against "
        "`route · airline · cabin`, falling back to broader groups only when the specific one has "
        "fewer than 30 rows.\n\n"
        "The score is a distance from a median, **not a probability**, and a flag is **not** evidence "
        "of fraud, error or manipulation. With insufficient evidence the answer is "
        "`insufficient_evidence` and nothing is stored."
    ),
    responses=ERRORS,
)
async def detect(request: Request, payload: AnomalyDetectRequest) -> AnomalyDetection:
    return request.app.state.anomaly_service.detect(payload, request_id_var.get())


@router.get(
    "/history",
    response_model=AnomalyHistoryResponse,
    summary="Stored anomaly detections",
    description="Newest first, filterable by airline, route, cabin and classification.",
)
async def history(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=200)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
    airline: Annotated[str | None, Query(max_length=64)] = None,
    source_city: Annotated[str | None, Query(max_length=64)] = None,
    destination_city: Annotated[str | None, Query(max_length=64)] = None,
    cabin: Annotated[str | None, Query(max_length=16)] = None,
    classification: Annotated[str | None, Query(max_length=24)] = None,
) -> AnomalyHistoryResponse:
    _require_persistence(request)
    rows, total = request.app.state.anomaly_service.history(
        limit=limit,
        offset=offset,
        airline=airline,
        source_city=source_city,
        destination_city=destination_city,
        cabin=cabin,
        classification=classification,
    )
    return AnomalyHistoryResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[AnomalyRecordOut.model_validate(row) for row in rows],
    )


@router.get(
    "/summary",
    response_model=AnomalySummaryResponse,
    summary="Aggregate of stored detections",
)
async def summary(request: Request) -> AnomalySummaryResponse:
    _require_persistence(request)
    return request.app.state.anomaly_service.summary()
