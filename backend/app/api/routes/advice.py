"""Buy Now vs Wait advisor endpoint.

Public like `/predict` (no API key): the response contains no user-scoped data, and the recommendation
is derived from the itinerary the caller already supplied. Alert endpoints, which *are* user-scoped,
stay behind `X-API-Key`.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from backend.app.core.logging import request_id_var
from backend.app.schemas.advice import AdviceRequest, AdviceResponse

router = APIRouter(prefix="/advice", tags=["advice"])

ERRORS = {
    422: {
        "description": (
            "Validation failed (unknown airline/route, out-of-support value, bad shape, "
            "source equals destination)."
        )
    },
    429: {"description": "Rate limit exceeded."},
    503: {"description": "Model unavailable."},
}


@router.post(
    "",
    response_model=AdviceResponse,
    status_code=status.HTTP_200_OK,
    summary="Buy now or wait?",
    description=(
        "Compares the fare you were quoted with the model's estimate and its conformal interval, "
        "and returns BOOK, WAIT or INSUFFICIENT_EVIDENCE with the rule that fired.\n\n"
        "This is **not** a fare forecast: the corpus has no departure date or booking timestamp, so "
        "the service cannot say prices will rise or fall. `wait` means the quote is poor value "
        "against the model's expectation for this itinerary. When the quote lies inside the model's "
        "interval, the honest answer is INSUFFICIENT_EVIDENCE."
    ),
    responses=ERRORS,
)
async def create_advice(request: Request, payload: AdviceRequest) -> AdviceResponse:
    service = request.app.state.advice_service
    return service.recommend(payload, request_id_var.get())
