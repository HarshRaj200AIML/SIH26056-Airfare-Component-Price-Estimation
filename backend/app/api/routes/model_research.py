"""Read-only Phase 24 model-research endpoints.

These handlers never load a candidate artifact, fit a model or write anything. They expose the recorded
Phase 24 evidence: the experiment history, the comparison table, the frozen candidate's segments and the
leaderboard that states plainly that no candidate was promoted.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request

from backend.app.schemas.model_research import (
    ComparisonResponse,
    ExperimentDetailResponse,
    ExperimentsResponse,
    LeaderboardResponse,
    OverviewResponse,
    SegmentsResponse,
)

router = APIRouter(prefix="/model-research", tags=["model-research"])

ERRORS = {
    404: {"description": "The requested experiment id is not recorded."},
    422: {"description": "Unknown stage, family or segment dimension."},
    503: {"description": "The recorded Phase 24 evidence is unavailable."},
}

Stage = Literal["prepare", "baseline", "screen", "final", "ensemble", "frozen", "cv"]
Dimension = Literal["airline", "destination", "route", "source", "cabin",
                    "days_left_group", "duration_group", "price_band"]


def _service(request: Request):
    return request.app.state.model_research_service


@router.get(
    "/overview",
    response_model=OverviewResponse,
    summary="Frozen research candidate, baseline and promotion status",
    description=(
        "Reports the Phase 24 frozen candidate and the Phase 3 baseline re-fit side by side, the "
        "measured improvement and the explicit statement that no candidate was promoted. Optional "
        "libraries that are not installed are returned as NOT AVAILABLE."
    ),
    responses=ERRORS,
)
async def overview(request: Request) -> OverviewResponse:
    return OverviewResponse(**_service(request).overview())


@router.get(
    "/experiments",
    response_model=ExperimentsResponse,
    summary="Recorded Phase 24 experiments with stage filters",
    responses=ERRORS,
)
async def experiments(
    request: Request,
    stage: Stage | None = None,
    family: Annotated[str | None, Query(max_length=60)] = None,
    status: Literal["completed", "failed"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ExperimentsResponse:
    return ExperimentsResponse(
        **_service(request).experiments(stage, family, status, limit, offset)
    )


@router.get(
    "/experiments/{experiment_id}",
    response_model=ExperimentDetailResponse,
    summary="One experiment with its comparison row and screening rank",
    responses=ERRORS,
)
async def experiment(request: Request, experiment_id: str) -> ExperimentDetailResponse:
    return ExperimentDetailResponse(**_service(request).experiment(experiment_id))


@router.get(
    "/comparison",
    response_model=ComparisonResponse,
    summary="Phase 24 comparison table",
    description=(
        "Screening, finalist, ensemble and frozen rows exactly as recorded, including validation "
        "metrics used for selection and the single post-freeze test evaluation."
    ),
    responses=ERRORS,
)
async def comparison(
    request: Request,
    stage: Stage | None = None,
    family: Annotated[str | None, Query(max_length=60)] = None,
) -> ComparisonResponse:
    return ComparisonResponse(**_service(request).comparison(stage, family))


@router.get(
    "/segments",
    response_model=SegmentsResponse,
    summary="Test-split segment metrics of the frozen candidate",
    responses=ERRORS,
)
async def segments(
    request: Request,
    dimension: Dimension = "route",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SegmentsResponse:
    return SegmentsResponse(**_service(request).segments(dimension, limit, offset))


@router.get(
    "/leaderboard",
    response_model=LeaderboardResponse,
    summary="Full Phase 24 leaderboard, rank stability and artifact references",
    responses=ERRORS,
)
async def leaderboard(request: Request) -> LeaderboardResponse:
    return LeaderboardResponse(**_service(request).leaderboard())
