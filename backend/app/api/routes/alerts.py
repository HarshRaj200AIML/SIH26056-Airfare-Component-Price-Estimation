"""Phase 14 smart alert endpoints.

Everything here is owner-scoped: ``owner_key`` is derived from the presented API key (a hash, never
the key itself). When no key is configured the deployment is single-tenant and every request shares
the ``local-single-tenant`` scope — stated plainly rather than implied to be per-user isolation.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from backend.app.core.config import Settings
from backend.app.core.exceptions import NotFoundError
from backend.app.core.logging import request_id_var
from backend.app.core.middleware import require_api_key
from backend.app.schemas.alerts import (
    AlertCreateRequest,
    AlertEvaluation,
    AlertEventsResponse,
    AlertOut,
    AlertsListResponse,
    AlertUpdateRequest,
    EvaluateAllResponse,
    NotificationsListResponse,
)
from backend.app.services.alert_service import owner_key_for

router = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=[Depends(require_api_key)])
notifications_router = APIRouter(
    prefix="/notifications", tags=["alerts"], dependencies=[Depends(require_api_key)]
)

ERRORS = {
    401: {"description": "API key required (configured deployments only)."},
    404: {"description": "No alert with that id in this owner scope."},
    422: {"description": "Validation failed (missing threshold for the chosen type, bad amounts)."},
    503: {"description": "Model or database unavailable."},
}


def _owner(request: Request) -> str:
    settings: Settings = request.app.state.settings
    return owner_key_for(settings.api_key)


@router.post(
    "",
    response_model=AlertOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an alert",
    description=(
        "Four separate types: `predicted_fare_below`, `predicted_fare_above`, `estimate_change` and "
        "`observed_fare_below`. The last one is inactive because no verified observation provider is "
        "configured — a model estimate is never treated as an observed fare."
    ),
    responses=ERRORS,
)
async def create_alert(request: Request, payload: AlertCreateRequest) -> AlertOut:
    return request.app.state.alert_service.create(payload, _owner(request))


@router.get("", response_model=AlertsListResponse, summary="List your alerts")
async def list_alerts(
    request: Request,
    status_filter: Annotated[str | None, Query(alias="status", max_length=12)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AlertsListResponse:
    return request.app.state.alert_service.list(
        _owner(request), status=status_filter, limit=limit, offset=offset
    )


@router.post(
    "/evaluate",
    response_model=EvaluateAllResponse,
    summary="Evaluate every due alert now",
    description=(
        "Bounded sweep over the active alerts whose cooldown window has elapsed. Idempotent: "
        "re-running it cannot duplicate an event or a notification."
    ),
)
async def evaluate_all(request: Request) -> EvaluateAllResponse:
    return request.app.state.alert_service.evaluate_all(_owner(request))


@router.get("/{alert_id}", response_model=AlertOut, summary="Get one alert", responses=ERRORS)
async def get_alert(request: Request, alert_id: str) -> AlertOut:
    alert = request.app.state.alert_service.get(_owner(request), alert_id)
    if alert is None:
        raise NotFoundError(f"No alert with id {alert_id}.", {"alert_id": alert_id})
    return alert


@router.patch(
    "/{alert_id}",
    response_model=AlertOut,
    summary="Update, pause or resume an alert",
    description="Send `status: active` to resume (which also clears the failure counter) or "
    "`status: paused` to stop evaluations.",
    responses=ERRORS,
)
async def update_alert(request: Request, alert_id: str, payload: AlertUpdateRequest) -> AlertOut:
    alert = request.app.state.alert_service.update(_owner(request), alert_id, payload)
    if alert is None:
        raise NotFoundError(f"No alert with id {alert_id}.", {"alert_id": alert_id})
    return alert


@router.delete(
    "/{alert_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an alert",
    description="Deletes the alert, its evaluation events and its notifications (foreign keys use "
    "ON DELETE CASCADE).",
    responses=ERRORS,
)
async def delete_alert(request: Request, alert_id: str) -> None:
    if not request.app.state.alert_service.delete(_owner(request), alert_id):
        raise NotFoundError(f"No alert with id {alert_id}.", {"alert_id": alert_id})


@router.post(
    "/{alert_id}/evaluate",
    response_model=AlertEvaluation,
    summary="Evaluate one alert now",
    responses=ERRORS,
)
async def evaluate_alert(request: Request, alert_id: str) -> AlertEvaluation:
    outcome = request.app.state.alert_service.evaluate(_owner(request), alert_id)
    if outcome is None:
        raise NotFoundError(f"No alert with id {alert_id}.", {"alert_id": alert_id})
    return outcome


@router.get(
    "/{alert_id}/events",
    response_model=AlertEventsResponse,
    summary="Evaluation history for one alert",
    responses=ERRORS,
)
async def alert_events(
    request: Request,
    alert_id: str,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AlertEventsResponse:
    payload = request.app.state.alert_service.events(
        _owner(request), alert_id, limit=limit, offset=offset
    )
    if payload is None:
        raise NotFoundError(f"No alert with id {alert_id}.", {"alert_id": alert_id})
    return payload


@notifications_router.get(
    "",
    response_model=NotificationsListResponse,
    summary="Your in-app notifications",
    description="Provider status is included so the UI can show that email delivery is inactive.",
)
async def list_notifications(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    alert_id: Annotated[str | None, Query(max_length=36)] = None,
) -> NotificationsListResponse:
    _ = request_id_var.get()
    return request.app.state.alert_service.notifications(
        _owner(request), limit=limit, offset=offset, alert_id=alert_id
    )
