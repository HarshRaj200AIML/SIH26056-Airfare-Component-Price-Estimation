"""Read-only Phase 21 model-evaluation dashboard endpoints.

These handlers never load a model, deserialise a candidate artifact or run training. They read the
immutable Phase 20 evidence through a cached service and return bounded, typed views.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request

from backend.app.schemas.model_evaluation import (
    AirlineResponse,
    CabinResponse,
    ComparisonResponse,
    ExperimentsResponse,
    LimitationsResponse,
    ModelsResponse,
    OverviewResponse,
    ResidualResponse,
    RouteResponse,
)

router = APIRouter(prefix="/model-evaluation", tags=["model-evaluation"])

ERRORS = {
    422: {"description": "Invalid filter, sort key or pagination parameter."},
    503: {"description": "The recorded Phase 20 evaluation evidence is unavailable."},
}

Candidate = Literal["rf_tuned", "extra_trees", "gradient_boosting", "hist_gradient_boosting"]
RouteSort = Literal["route", "samples", "baseline_mae", "candidate_mae", "difference", "better"]
AirlineSort = Literal["airline", "samples", "baseline_mae", "candidate_mae", "difference", "better"]
Order = Literal["asc", "desc"]


def _service(request: Request):
    return request.app.state.model_evaluation_service


@router.get(
    "/overview",
    response_model=OverviewResponse,
    summary="Active model, best test candidate and selection status",
    description=(
        "Reads selection.json, model_comparison.csv and canonical_candidates.json. The active model "
        "is the model recorded as selected in Phase 20; the best aggregate test candidate is shown "
        "separately and is never labelled approved."
    ),
    responses=ERRORS,
)
async def overview(request: Request) -> OverviewResponse:
    return OverviewResponse(**_service(request).overview())


@router.get(
    "/models",
    response_model=ModelsResponse,
    summary="All five evaluated models with active/experimental status",
    responses=ERRORS,
)
async def models(request: Request) -> ModelsResponse:
    return ModelsResponse(**_service(request).models())


@router.get(
    "/comparison",
    response_model=ComparisonResponse,
    summary="Metric definitions and five-model comparison values",
    responses=ERRORS,
)
async def comparison(request: Request) -> ComparisonResponse:
    return ComparisonResponse(**_service(request).comparison())


@router.get(
    "/routes",
    response_model=RouteResponse,
    summary="Paginated, searchable, sortable route-level evaluation",
    description=(
        "Uses only the recorded Phase 20 route segments. The candidate defaults to "
        "HistGradientBoosting, the best aggregate test candidate. A row is marked as a documented "
        "weak segment when it is Hyderabad–Bangalore."
    ),
    responses=ERRORS,
)
async def routes(
    request: Request,
    candidate: Candidate = "hist_gradient_boosting",
    search: Annotated[str | None, Query(max_length=100)] = None,
    sort: RouteSort = "difference",
    order: Order = "desc",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RouteResponse:
    return RouteResponse(
        **_service(request).routes(candidate, search, sort, order, limit, offset)
    )


@router.get(
    "/airlines",
    response_model=AirlineResponse,
    summary="Airline-level evaluation with sample-size warnings",
    responses=ERRORS,
)
async def airlines(
    request: Request,
    candidate: Candidate = "hist_gradient_boosting",
    search: Annotated[str | None, Query(max_length=100)] = None,
    sort: AirlineSort = "difference",
    order: Order = "desc",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AirlineResponse:
    return AirlineResponse(
        **_service(request).airlines(candidate, search, sort, order, limit, offset)
    )


@router.get(
    "/cabins",
    response_model=CabinResponse,
    summary="Cabin-level evaluation, including the Economy regression",
    responses=ERRORS,
)
async def cabins(
    request: Request,
    candidate: Candidate = "hist_gradient_boosting",
    limit: Annotated[int, Query(ge=1, le=20)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CabinResponse:
    return CabinResponse(**_service(request).cabins(candidate, limit, offset))


@router.get(
    "/residuals",
    response_model=ResidualResponse,
    summary="Recorded error percentiles, price deciles and weak segment",
    description=(
        "Returns only persisted aggregate residual evidence. Per-row histograms and actual-vs-"
        "predicted plots are explicitly unavailable rather than fabricated."
    ),
    responses=ERRORS,
)
async def residuals(request: Request) -> ResidualResponse:
    return ResidualResponse(**_service(request).residuals())


@router.get(
    "/experiments",
    response_model=ExperimentsResponse,
    summary="Recorded Phase 20 experiment history",
    description=(
        "Training configuration, CV strategy, seed, budget, durations, artifact size and latency "
        "copied from Phase 20 metadata. This is not live training history."
    ),
    responses=ERRORS,
)
async def experiments(request: Request) -> ExperimentsResponse:
    return ExperimentsResponse(**_service(request).experiments())


@router.get(
    "/limitations",
    response_model=LimitationsResponse,
    summary="Dataset and evaluation limitations",
    responses=ERRORS,
)
async def limitations(request: Request) -> LimitationsResponse:
    return LimitationsResponse(**_service(request).limitations())
