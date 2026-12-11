"""Phase 23 data-intelligence endpoints: providers, ingestion, observations, fare history.

All endpoints share the Phase 4 conventions: the optional shared API key, the standard error
envelope, bounded pagination and typed response models. Heavy work (file parsing, SQL) runs in the
threadpool so the event loop is never blocked.

Nothing here returns a credential. The authorized-provider status names the *missing environment
variables*, never a configured value.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi import Path as PathParam
from fastapi.concurrency import run_in_threadpool

from backend.app.core.config import Settings
from backend.app.core.middleware import require_api_key
from backend.app.schemas.data_intelligence import (
    IngestionImportResponse,
    IngestionJobOut,
    IngestionJobsResponse,
    IngestionPreviewResponse,
    IngestionReportResponse,
    ObservationsResponse,
    ProvidersResponse,
    QualitySummaryResponse,
    RouteFareHistoryResponse,
)
from backend.app.services.alert_service import owner_key_for

router = APIRouter(
    prefix="/data-intelligence", tags=["data-intelligence"], dependencies=[Depends(require_api_key)]
)

ERRORS = {
    401: {"description": "API key required (configured deployments only)."},
    404: {"description": "No ingestion job with that id in this owner scope."},
    413: {"description": "The file exceeds the configured upload size limit."},
    422: {"description": "The file, schema or query parameters could not be validated."},
    429: {"description": "Rate limit exceeded."},
    503: {"description": "Observation persistence, or the authorized provider, is unavailable."},
}


def _owner(request: Request) -> str:
    settings: Settings = request.app.state.settings
    return owner_key_for(settings.api_key)


def _service(request: Request):
    return request.app.state.ingestion_service


@router.get(
    "/providers",
    response_model=ProvidersResponse,
    summary="Data source status",
    description=(
        "File adapters (CSV/XLSX) are always available. The authorized provider adapter is "
        "disabled until an operator supplies a real endpoint, credentials and permission, and this "
        "endpoint says so explicitly instead of implying a live feed exists."
    ),
    responses=ERRORS,
)
async def providers(request: Request) -> ProvidersResponse:
    return ProvidersResponse(**_service(request).providers())


@router.get(
    "/quality",
    response_model=QualitySummaryResponse,
    summary="Data-quality summary",
    description=(
        "Stored observation counts by status, provider and cabin, plus the row-level rejection and "
        "warning codes from the most recent ingestion jobs. Outliers are warnings, never deletions."
    ),
    responses=ERRORS,
)
async def quality(request: Request) -> QualitySummaryResponse:
    service = _service(request)
    payload = await run_in_threadpool(service.quality_summary, _owner(request))
    return QualitySummaryResponse(**payload)


@router.get(
    "/ingestions",
    response_model=IngestionJobsResponse,
    summary="Ingestion history",
    description="Newest first, owner-scoped. A preview job never reports imported rows.",
    responses=ERRORS,
)
async def ingestions(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> IngestionJobsResponse:
    service = _service(request)
    payload = await run_in_threadpool(
        service.jobs, _owner(request), limit=limit, offset=offset
    )
    return IngestionJobsResponse(**payload)


@router.post(
    "/ingestions/preview",
    response_model=IngestionPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate a file without importing it",
    description=(
        "Parses and validates every row, detects duplicates, and returns the row-level report. "
        "**No observation is written.** The job is recorded with status `preview` for audit."
    ),
    responses=ERRORS,
)
async def preview(
    request: Request,
    file: Annotated[UploadFile, File(description="A .csv or .xlsx fare observation file")],
    provider: Annotated[str | None, Form(max_length=32)] = None,
) -> IngestionPreviewResponse:
    content = await file.read()
    service = _service(request)
    payload = await run_in_threadpool(
        service.preview,
        filename=file.filename or "",
        content=content,
        content_type=file.content_type,
        provider_id=provider,
        owner_key=_owner(request),
    )
    return IngestionPreviewResponse(**payload)


@router.post(
    "/ingestions",
    response_model=IngestionImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Validate and import a file",
    description=(
        "Runs the same validation as the preview, then stores every accepted and warning row. "
        "Rejected and duplicate rows are reported with their file row numbers and are not stored. "
        "The insert is retried a bounded number of times; the unique dedup fingerprint makes a "
        "retry safe."
    ),
    responses=ERRORS,
)
async def ingest(
    request: Request,
    file: Annotated[UploadFile, File(description="A .csv or .xlsx fare observation file")],
    provider: Annotated[str | None, Form(max_length=32)] = None,
) -> IngestionImportResponse:
    content = await file.read()
    service = _service(request)
    payload = await run_in_threadpool(
        service.import_file,
        filename=file.filename or "",
        content=content,
        content_type=file.content_type,
        provider_id=provider,
        owner_key=_owner(request),
    )
    return IngestionImportResponse(**payload)


@router.post(
    "/ingestions/provider",
    response_model=IngestionImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import from the authorized provider (disabled unless configured)",
    description=(
        "Refused with 503 `PROVIDER_NOT_CONFIGURED` unless an operator has set a provider name, "
        "endpoint and credentials. No airline API is invented or scraped."
    ),
    responses=ERRORS,
)
async def import_from_provider(request: Request) -> IngestionImportResponse:
    service = _service(request)
    payload = await run_in_threadpool(service.import_from_provider, owner_key=_owner(request))
    return IngestionImportResponse(**payload)


@router.get(
    "/ingestions/{job_id}",
    response_model=IngestionJobOut,
    summary="Ingestion job status",
    description="Counts, retry count and terminal status for one job in this owner scope.",
    responses=ERRORS,
)
async def job(
    request: Request,
    job_id: Annotated[str, PathParam(min_length=8, max_length=64)],
) -> IngestionJobOut:
    service = _service(request)
    payload = await run_in_threadpool(service.job, job_id, _owner(request))
    return IngestionJobOut(**payload)


@router.get(
    "/ingestions/{job_id}/report",
    response_model=IngestionReportResponse,
    summary="Row-level validation report for one job",
    description="Every rejection and warning, traceable to the source row of the uploaded file.",
    responses=ERRORS,
)
async def report(
    request: Request,
    job_id: Annotated[str, PathParam(min_length=8, max_length=64)],
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> IngestionReportResponse:
    service = _service(request)
    payload = await run_in_threadpool(
        service.report, job_id, _owner(request), limit=limit, offset=offset
    )
    return IngestionReportResponse(**payload)


@router.get(
    "/observations",
    response_model=ObservationsResponse,
    summary="Search stored fare observations",
    description=(
        "Filterable by route, airline, cabin, provider, quality status, observation window and fare. "
        "Every item is tagged `is_live: false`; these are imported historical records."
    ),
    responses=ERRORS,
)
async def observations(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    origin: Annotated[str | None, Query(max_length=64)] = None,
    destination: Annotated[str | None, Query(max_length=64)] = None,
    airline: Annotated[str | None, Query(max_length=64)] = None,
    cabin_class: Annotated[Literal["Economy", "Business"] | None, Query()] = None,
    provider: Annotated[str | None, Query(max_length=32)] = None,
    quality_status: Annotated[Literal["accepted", "warning"] | None, Query()] = None,
    job_id: Annotated[str | None, Query(max_length=64)] = None,
    observed_from: Annotated[str | None, Query(max_length=40)] = None,
    observed_to: Annotated[str | None, Query(max_length=40)] = None,
    min_fare: Annotated[float | None, Query(ge=0)] = None,
    max_fare: Annotated[float | None, Query(ge=0)] = None,
) -> ObservationsResponse:
    from datetime import UTC, datetime

    def _parse(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)

    service = _service(request)
    payload = await run_in_threadpool(
        service.observations,
        limit=limit,
        offset=offset,
        origin=origin,
        destination=destination,
        airline=airline,
        cabin_class=cabin_class,
        provider=provider,
        quality_status=quality_status,
        job_id=job_id,
        observed_from=_parse(observed_from),
        observed_to=_parse(observed_to),
        min_fare=min_fare,
        max_fare=max_fare,
    )
    return ObservationsResponse(**payload)


@router.get(
    "/fare-history",
    response_model=RouteFareHistoryResponse,
    summary="Route-wise fare history",
    description=(
        "Chronological imported observations for one directional route, plus monthly medians. "
        "Aggregates are suppressed when the route's observations span several currencies."
    ),
    responses=ERRORS,
)
async def fare_history(
    request: Request,
    origin: Annotated[str, Query(min_length=1, max_length=64)],
    destination: Annotated[str, Query(min_length=1, max_length=64)],
    cabin_class: Annotated[Literal["Economy", "Business"] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> RouteFareHistoryResponse:
    service = _service(request)
    payload = await run_in_threadpool(
        service.fare_history,
        origin=origin,
        destination=destination,
        cabin_class=cabin_class,
        limit=limit,
    )
    return RouteFareHistoryResponse(**payload)
