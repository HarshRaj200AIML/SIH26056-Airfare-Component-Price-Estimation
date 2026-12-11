"""Read-only Phase 25 route-reliability endpoints.

Seven recorded-evidence reads and one per-route detail. Nothing here loads a model, trains or
writes; the confidence category is produced by the documented deterministic rules, never by a
random or fabricated percentage.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request

from backend.app.schemas.reliability import (
    AirlineListResponse,
    CabinListResponse,
    CalibrationResponse,
    OodStatusResponse,
    ReliabilityOverviewResponse,
    RouteDetailResponse,
    RouteListResponse,
    SegmentListResponse,
)

router = APIRouter(prefix="/reliability", tags=["reliability"])

ERRORS = {
    404: {"description": "The route is not a supported directional route."},
    422: {"description": "Unknown segment dimension or sort field."},
    503: {"description": "The Phase 25 reliability evidence is unavailable."},
}

Dimension = Literal[
    "source", "destination", "route", "airline", "cabin",
    "route_airline", "route_cabin", "route_airline_cabin",
]


def _service(request: Request):
    return request.app.state.reliability_service


@router.get(
    "/overview",
    response_model=ReliabilityOverviewResponse,
    summary="Route reliability coverage, calibration status and OOD summary",
    description=(
        "Counts of evaluated routes by evidence sufficiency, the weak segments, the calibration "
        "status and the training-distribution profile summary. Categories are reliability "
        "descriptors, not probabilities; the Phase 3 Random Forest remains the active model."
    ),
    responses=ERRORS,
)
async def overview(request: Request) -> ReliabilityOverviewResponse:
    return ReliabilityOverviewResponse(**_service(request).overview())


@router.get(
    "/routes",
    response_model=RouteListResponse,
    summary="Directional route reliability table",
    description="Test-split error statistics per route with the sample-sufficiency flag.",
    responses=ERRORS,
)
async def routes(
    request: Request,
    search: Annotated[str | None, Query(max_length=60)] = None,
    sort: Annotated[
        Literal["n", "mae", "rmse", "bias", "coverage_pct", "route"], Query()
    ] = "mae",
    order: Literal["asc", "desc"] = "desc",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RouteListResponse:
    return RouteListResponse(**_service(request).routes(
        search=search, sort=sort, order=order, limit=limit, offset=offset))


@router.get(
    "/routes/{source}/{destination}",
    response_model=RouteDetailResponse,
    summary="One directional route, by cabin and by airline",
    responses=ERRORS,
)
async def route_detail(request: Request, source: str, destination: str) -> RouteDetailResponse:
    return RouteDetailResponse(**_service(request).route_detail(source, destination))


@router.get(
    "/airlines",
    response_model=AirlineListResponse,
    summary="Airline-level reliability",
    responses=ERRORS,
)
async def airlines(request: Request) -> AirlineListResponse:
    return AirlineListResponse(**_service(request).airlines())


@router.get(
    "/cabins",
    response_model=CabinListResponse,
    summary="Cabin-level reliability and conformal half-widths",
    responses=ERRORS,
)
async def cabins(request: Request) -> CabinListResponse:
    return CabinListResponse(**_service(request).cabins())


@router.get(
    "/calibration",
    response_model=CalibrationResponse,
    summary="Phase 25 conformal calibration study (80/90/95 %)",
    description=(
        "Widths calibrated on validation residuals with coverage measured on the untouched test "
        "split, compared with the recorded Phase 3 artifact."
    ),
    responses=ERRORS,
)
async def calibration(request: Request) -> CalibrationResponse:
    return CalibrationResponse(**_service(request).calibration())


@router.get(
    "/ood-status",
    response_model=OodStatusResponse,
    summary="Training-distribution profile used for input OOD detection",
    responses=ERRORS,
)
async def ood_status(request: Request) -> OodStatusResponse:
    return OodStatusResponse(**_service(request).ood_status())


@router.get(
    "/segments",
    response_model=SegmentListResponse,
    summary="Segment reliability across the eight configured dimensions",
    responses=ERRORS,
)
async def segments(
    request: Request,
    dimension: Dimension = "route",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SegmentListResponse:
    return SegmentListResponse(**_service(request).segments(dimension, limit, offset))
