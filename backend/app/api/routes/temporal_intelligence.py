"""Read-only Phase 26 temporal-intelligence endpoints.

Ten reads over precomputed, recorded evidence. No endpoint trains, predicts, mutates or accepts a
file path: the aggregations are built by ``backend/scripts/phase26/run_phase26.py`` and served from
``artifacts/phase_26``. Statistics describe recorded fares; the capability block states that genuine
chronological forecasting is unsupported by this corpus.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Request

from backend.app.schemas.temporal_intelligence import (
    AirlineListResponse,
    BookingWindowsResponse,
    CabinListResponse,
    DataLimitationsResponse,
    ExperimentsResponse,
    FareDistributionResponse,
    ForecastResearchResponse,
    OverviewResponse,
    RouteDetailResponse,
    RouteListResponse,
)
from backend.app.services.temporal_intelligence_service import (
    AIRLINE_SORTS,
    ROUTE_SORTS,
    TemporalEvidenceUnavailable,
)

router = APIRouter(prefix="/temporal-intelligence", tags=["temporal-intelligence"])

ERRORS = {
    404: {"description": "The requested cabin, airline or directional route is not recorded."},
    422: {"description": "Invalid filter combination or sort field."},
    503: {"description": "The Phase 26 evidence artifact is unavailable."},
}

CityName = Annotated[str, Path(min_length=2, max_length=40, pattern=r"^[A-Za-z][A-Za-z ]*$")]


def _service(request: Request):
    return request.app.state.temporal_intelligence_service


def _call(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except TemporalEvidenceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown value: {exc.args[0]}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/overview",
    response_model=OverviewResponse,
    summary="Historical coverage, active model identity and forecasting capability",
    description=(
        "Recorded observation count, route/airline/cabin and booking-window coverage, the active "
        "Phase 3 model identity and the capability statement "
        "TRUE_TIME_SERIES_FORECASTING_NOT_SUPPORTED_BY_CURRENT_DATA."
    ),
    responses=ERRORS,
)
async def overview(request: Request) -> OverviewResponse:
    return OverviewResponse(**_call(_service(request).overview))


@router.get(
    "/fare-distribution",
    response_model=FareDistributionResponse,
    summary="Recorded fare distribution overall and by cabin, airline, route, stops and duration",
    description=(
        "Descriptive statistics of recorded fares with the IQR outlier count and a 1st–99th "
        "percentile trimmed summary. Outliers are reported, never removed."
    ),
    responses=ERRORS,
)
async def fare_distribution(
    request: Request,
    cabin: Annotated[str | None, Query(max_length=20)] = None,
) -> FareDistributionResponse:
    return FareDistributionResponse(**_call(_service(request).fare_distribution, cabin))


@router.get(
    "/booking-windows",
    response_model=BookingWindowsResponse,
    summary="Fare statistics per days_left bucket",
    description=(
        "Median, P25–P75, sample count and spread per booking-window bucket, plus cabin and airline "
        "breakdowns. days_left is a booking window, not a date; no trend over time is implied."
    ),
    responses=ERRORS,
)
async def booking_windows(
    request: Request,
    cabin: Annotated[str | None, Query(max_length=20)] = None,
    airline: Annotated[str | None, Query(max_length=60)] = None,
) -> BookingWindowsResponse:
    return BookingWindowsResponse(**_call(_service(request).booking_windows, cabin, airline))


@router.get(
    "/routes",
    response_model=RouteListResponse,
    summary="Directional route historical fare table",
    description=(
        "Recorded fare statistics per directional route with sample sufficiency and the Phase 25 "
        "reliability evidence where available. Historical medians are not current prices."
    ),
    responses=ERRORS,
)
async def routes(
    request: Request,
    search: Annotated[str | None, Query(max_length=60)] = None,
    sort: str = "mae",
    order: str = "desc",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RouteListResponse:
    if sort not in ROUTE_SORTS:
        raise HTTPException(status_code=422, detail=f"sort must be one of {sorted(ROUTE_SORTS)}")
    if order not in {"asc", "desc"}:
        raise HTTPException(status_code=422, detail="order must be asc or desc")
    return RouteListResponse(**_call(
        _service(request).routes, search=search, sort=sort, order=order,
        limit=limit, offset=offset))


@router.get(
    "/routes/{source}/{destination}",
    response_model=RouteDetailResponse,
    summary="One directional route's recorded distribution and reliability",
    responses=ERRORS,
)
async def route_detail(request: Request, source: CityName, destination: CityName,
                       ) -> RouteDetailResponse:
    result = _call(_service(request).route_detail, source, destination)
    if result is None:
        raise HTTPException(status_code=404,
                            detail=f"Route {source}-{destination} is not recorded")
    return RouteDetailResponse(**result)


@router.get(
    "/airlines",
    response_model=AirlineListResponse,
    summary="Airline-level recorded fare intelligence",
    description=(
        "Median and spread by airline with cabin breakdown, routes served, booking-window medians "
        "and Phase 25 evidence. Comparison labels describe recorded distributions, not service "
        "quality or a general claim that a carrier is cheaper."
    ),
    responses=ERRORS,
)
async def airlines(
    request: Request,
    cabin: Annotated[str | None, Query(max_length=20)] = None,
    sort: str = "n",
    order: str = "desc",
) -> AirlineListResponse:
    if sort not in AIRLINE_SORTS:
        raise HTTPException(status_code=422,
                            detail=f"sort must be one of {sorted(AIRLINE_SORTS)}")
    if order not in {"asc", "desc"}:
        raise HTTPException(status_code=422, detail="order must be asc or desc")
    return AirlineListResponse(**_call(
        _service(request).airlines, cabin=cabin, sort=sort, order=order))


@router.get(
    "/cabins",
    response_model=CabinListResponse,
    summary="Cabin-level recorded distribution",
    responses=ERRORS,
)
async def cabins(request: Request) -> CabinListResponse:
    return CabinListResponse(**_call(_service(request).cabins))


@router.get(
    "/forecast-research",
    response_model=ForecastResearchResponse,
    summary="Phase 26 forecasting research status and calibration",
    description=(
        "What was tested, why no genuine time-series forecast is possible from this corpus, the "
        "validation/test protocol and the no-promotion decision."
    ),
    responses=ERRORS,
)
async def forecast_research(request: Request) -> ForecastResearchResponse:
    return ForecastResearchResponse(**_call(_service(request).forecast_research))


@router.get(
    "/data-limitations",
    response_model=DataLimitationsResponse,
    summary="Documented data limitations, including the missing timestamps",
    responses=ERRORS,
)
async def data_limitations(request: Request) -> DataLimitationsResponse:
    return DataLimitationsResponse(**_call(_service(request).data_limitations))


@router.get(
    "/experiments",
    response_model=ExperimentsResponse,
    summary="Bounded list of recorded Phase 26 experiments",
    description=(
        "Model name, configuration summary, sample counts, validation/test metrics and the "
        "experimental_not_active status. No artifact is loaded by this endpoint."
    ),
    responses=ERRORS,
)
async def experiments(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ExperimentsResponse:
    return ExperimentsResponse(**_call(_service(request).experiments,
                                       limit=limit, offset=offset))
