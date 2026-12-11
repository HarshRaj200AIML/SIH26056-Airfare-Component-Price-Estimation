"""Phase 15 emissions endpoints.

Pure arithmetic over documented factors: no model call, no flight data, no claim of a measured
emission. CO2 and CO2e are returned separately.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from backend.app.core.exceptions import UnsupportedRequestError
from backend.app.core.logging import request_id_var
from backend.app.schemas.eco import (
    EcoCompareRequest,
    EcoCompareResponse,
    EcoEstimateRequest,
    EcoEstimateResponse,
    EcoMethodologyResponse,
)

router = APIRouter(prefix="/eco", tags=["eco"])

ERRORS = {
    422: {"description": "Unsupported city, identical origin and destination, or invalid amount."},
    503: {"description": "Model catalog unavailable."},
}


@router.post(
    "/estimate",
    response_model=EcoEstimateResponse,
    status_code=status.HTTP_200_OK,
    summary="Estimate CO2 and CO2e for one route",
    description=(
        "Distance × passengers × cabin multiplier × (1 + 0.07 · stops) × documented short-haul "
        "factor. CO2 and CO2e (radiative forcing included) are reported separately; this is a "
        "route-level approximation, not a measured emission."
    ),
    responses=ERRORS,
)
async def estimate(request: Request, payload: EcoEstimateRequest) -> EcoEstimateResponse:
    try:
        return request.app.state.eco_service.estimate(payload, request_id_var.get())
    except ValueError as exc:
        raise UnsupportedRequestError(str(exc)) from exc


@router.post(
    "/compare",
    response_model=EcoCompareResponse,
    summary="Compare routes by estimated emissions",
    description="Ranks 2–10 supported routes by estimated CO2e per passenger. Distance and cabin "
    "only: it is not a recommendation to fly.",
    responses=ERRORS,
)
async def compare(request: Request, payload: EcoCompareRequest) -> EcoCompareResponse:
    try:
        return request.app.state.eco_service.compare(payload, request_id_var.get())
    except ValueError as exc:
        raise UnsupportedRequestError(str(exc)) from exc


@router.get(
    "/methodology",
    response_model=EcoMethodologyResponse,
    summary="Emission methodology and its assumptions",
    description="Factor source, version, units, cabin multipliers, distance method, assumptions and "
    "limitations — the same text the estimates carry.",
)
async def methodology(request: Request) -> EcoMethodologyResponse:
    return request.app.state.eco_service.methodology()
