"""Phase 12 route and budget optimizer endpoints.

``GET /api/v1/routes`` already serves the catalog (airlines, routes, cabins, stops), so this module
adds the two operations that did not exist and deliberately does **not** duplicate it:

* ``POST /api/v1/routes/optimize``  — ranked, budget-aware candidates for one pair, persisted;
* ``GET  /api/v1/routes/alternatives`` — the same candidate comparison, read-only.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from backend.app.core.config import Settings
from backend.app.core.logging import request_id_var
from backend.app.schemas.route_optimizer import (
    AlternativesResponse,
    RouteOptimizeRequest,
    RouteOptimizeResponse,
)

router = APIRouter(prefix="/routes", tags=["routes"])

ERRORS = {
    422: {"description": "Unknown city, unknown carrier, or malformed amount."},
    429: {"description": "Rate limit exceeded."},
    503: {"description": "Model unavailable."},
}


@router.post(
    "/optimize",
    response_model=RouteOptimizeResponse,
    status_code=status.HTTP_200_OK,
    summary="Optimize a route against a budget",
    description=(
        "Prices a supported directional route for every relevant carrier with the **existing** "
        "Phase 3 model, adds theoretical two-leg candidates through supported hubs, and ranks them "
        "with a fully documented additive score.\n\n"
        "A direct candidate is one model estimate on a route the model was trained on. A connecting "
        "candidate is the **sum of two independent estimates**: no schedule, layover, carrier "
        "agreement or through-ticket price exists in this dataset, so it is returned as "
        "`theoretical_connecting` with `bookable: false` and a warning.\n\n"
        "When the pair is not in the corpus and no two supported legs share a hub, the response is "
        "`supported: false` with a reason — never a fabricated estimate."
    ),
    responses=ERRORS,
)
async def optimize_route(request: Request, payload: RouteOptimizeRequest) -> RouteOptimizeResponse:
    return request.app.state.route_optimizer_service.optimize(payload, request_id_var.get())


@router.get(
    "/alternatives",
    response_model=AlternativesResponse,
    summary="Compare alternative route candidates (read-only)",
    description=(
        "Same candidate generation and ranking as `/routes/optimize`, without a budget and without "
        "persisting anything. Useful for exploring a pair before committing to a plan."
    ),
    responses=ERRORS,
)
async def list_alternatives(
    request: Request,
    source_city: Annotated[str, Query(min_length=1, max_length=64)],
    destination_city: Annotated[str, Query(min_length=1, max_length=64)],
    cabin: Annotated[str, Query(max_length=16)] = "Economy",
    days_left: Annotated[int, Query(ge=1, le=49)] = 15,
    airline: Annotated[list[str] | None, Query(description="Repeat for each carrier.")] = None,
) -> AlternativesResponse:
    service = request.app.state.route_optimizer_service
    return service.alternatives(
        source_city=source_city,
        destination_city=destination_city,
        cabin=cabin,
        days_left=days_left,
        airlines=airline,
        request_id=request_id_var.get(),
    )


def settings_of(request: Request) -> Settings:  # pragma: no cover - convenience for tests
    return request.app.state.settings
