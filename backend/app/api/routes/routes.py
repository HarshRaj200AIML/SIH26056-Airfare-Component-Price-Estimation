"""Directional routes, cabins and stop categories — all derived from the model schema.

Cabins and stops live here because they are small catalog lookups; the file is named after the
dominant resource it serves.
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from backend.app.schemas.response import (
    CabinItem,
    CabinsResponse,
    RouteItem,
    RoutesResponse,
    StopsResponse,
)

router = APIRouter(prefix="/routes", tags=["catalog"])
cabins_router = APIRouter(prefix="/cabins", tags=["catalog"])
stops_router = APIRouter(prefix="/stops", tags=["catalog"])


@router.get(
    "",
    response_model=RoutesResponse,
    summary="List supported directional routes",
    description="Optionally filter by source and/or destination city.",
)
async def list_routes(
    request: Request,
    source_city: str | None = Query(default=None, description="Filter by origin city."),
    destination_city: str | None = Query(default=None, description="Filter by destination city."),
) -> RoutesResponse:
    routes = [RouteItem(**item) for item in request.app.state.model_service.catalog()["routes"]]
    if source_city:
        routes = [r for r in routes if r.source_city.lower() == source_city.strip().lower()]
    if destination_city:
        routes = [
            r for r in routes if r.destination_city.lower() == destination_city.strip().lower()
        ]
    return RoutesResponse(count=len(routes), routes=sorted(routes, key=lambda r: r.route_id))


@cabins_router.get(
    "",
    response_model=CabinsResponse,
    summary="List supported cabins",
    description="Each cabin carries its own conformal interval width and measured "
    "coverage, because a single global width was miscalibrated.",
)
async def list_cabins(request: Request) -> CabinsResponse:
    cabins = [CabinItem(**item) for item in request.app.state.model_service.catalog()["cabins"]]
    return CabinsResponse(count=len(cabins), cabins=cabins)


@stops_router.get("", response_model=StopsResponse, summary="List supported stop categories")
async def list_stops(request: Request) -> StopsResponse:
    stops = list(request.app.state.model_service.catalog()["stops"])
    return StopsResponse(count=len(stops), stops=stops)
