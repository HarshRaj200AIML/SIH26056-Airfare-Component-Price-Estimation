"""Smart Fare Calendar endpoint.

Compares one itinerary across booking windows (`days_left`). The response is a *scenario* comparison
of model estimates, never a date calendar: the corpus has no departure date, so `date_effects_available`
is literally false in the body.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from backend.app.core.logging import request_id_var
from backend.app.schemas.fare_calendar import FareCalendarRequest, FareCalendarResponse

router = APIRouter(prefix="/fare-calendar", tags=["calendar"])

ERRORS = {
    422: {
        "description": (
            "Validation failed (unknown airline/route, out-of-support duration, days_left outside "
            "1–49, duplicated window, more than 31 windows, source equals destination)."
        )
    },
    429: {"description": "Rate limit exceeded."},
    503: {"description": "Model unavailable."},
}


@router.post(
    "",
    response_model=FareCalendarResponse,
    status_code=status.HTTP_200_OK,
    summary="Compare booking windows",
    description=(
        "Returns one model estimate and conformal interval per booking window, ranked by estimate, "
        "with the lowest window summarised.\n\n"
        "**The axis is `days_left`, not a date.** The training corpus has no departure date and no "
        "booking timestamp, so weekday, season, holiday and festival effects are not modelled "
        "(`date_effects_available: false`). Only `days_left` changes between windows; every other "
        "input is identical, and each row equals the `/predict` response for that window exactly.\n\n"
        "The lowest estimate is a comparison result, not a guarantee that booking then is cheapest, "
        "and no fare-drop probability is produced."
    ),
    responses=ERRORS,
)
async def compare_windows(
    request: Request, payload: FareCalendarRequest
) -> FareCalendarResponse:
    service = request.app.state.fare_calendar_service
    return service.build(payload, request_id_var.get())
