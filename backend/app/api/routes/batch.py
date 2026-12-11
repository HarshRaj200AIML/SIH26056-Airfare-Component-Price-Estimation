"""Phase 18 batch dataset endpoints.

The whole feature is synchronous and honest about it: an upload is validated in the request that
receives it, and prediction is a single bounded call that returns when it is done. There is no queue,
no worker and no "processing" state that is not real.

Every job is owner-scoped through ``owner_key_for``, and a missing, expired or foreign job returns one
identical 404 so job ids cannot be probed.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import time
from pathlib import Path as FilePath
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi import (
    Path as PathParam,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from backend.app.core.config import Settings
from backend.app.core.exceptions import NotFoundError, UnsupportedRequestError
from backend.app.core.logging import request_id_var
from backend.app.core.middleware import require_api_key
from backend.app.schemas.batch import (
    BatchActionRequest,
    BatchLimits,
    DatasetInfo,
    ErrorsResponse,
    PredictionSummary,
    ResultsResponse,
    UnlimitedUploadResponse,
    UploadResponse,
)
from backend.app.schemas.explanation import (
    BatchRowExplanationRequest,
    BatchRowExplanationsResponse,
)
from backend.app.services.alert_service import owner_key_for
from backend.app.services.batch_bulk import score_csv

router = APIRouter(
    prefix="/batch-predictions", tags=["batch"], dependencies=[Depends(require_api_key)]
)

ERRORS = {
    401: {"description": "API key required (configured deployments only)."},
    404: {"description": "No batch job with that id in this owner scope."},
    413: {"description": "The file exceeds the configured upload size limit."},
    422: {"description": "The file or the row data could not be validated."},
    503: {"description": "The prediction model is unavailable."},
}

DOWNLOAD_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def _owner(request: Request) -> str:
    settings: Settings = request.app.state.settings
    return owner_key_for(settings.api_key)


def _attachment(payload: bytes, filename: str, media_type: str) -> Response:
    # The filename is built from a sanitised stem, so it never needs escaping here.
    return Response(
        content=payload,
        media_type=media_type,
        headers={
            **DOWNLOAD_HEADERS,
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get(
    "/limits",
    response_model=BatchLimits,
    summary="The configured upload limits",
    description="Shown before a file is chosen so the client can reject an oversized file early.",
)
async def limits(request: Request) -> BatchLimits:
    return request.app.state.batch_service.limits()


@router.get(
    "/template",
    summary="Download an empty dataset template",
    description=(
        "Columns come from the loaded model's own schema. The two sample rows use categories that "
        "exist in the trained corpus; replace them with your own data."
    ),
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}},
)
async def template(request: Request) -> Response:
    payload = await run_in_threadpool(request.app.state.batch_service.template_csv)
    return _attachment(payload, "batch_prediction_template.csv", "text/csv; charset=utf-8")


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload, parse, map and validate a CSV or XLSX dataset",
    description=(
        "The file is parsed from memory — it is never written to disk. Columns are matched to the "
        "model's documented inputs, and **every** data row is classified as valid, warning or "
        "invalid with its reasons. A fare column in the file is never used as a model input."
    ),
    responses=ERRORS,
)
async def upload(
    request: Request,
    file: Annotated[UploadFile, File(description="A .csv or .xlsx dataset")],
) -> UploadResponse:
    content = await file.read()
    service = request.app.state.batch_service
    return await run_in_threadpool(
        service.upload, file.filename or "", content, file.content_type, _owner(request)
    )


@router.get("/{job_id}", response_model=DatasetInfo, summary="Job metadata", responses=ERRORS)
async def job_info(
    request: Request, job_id: Annotated[str, PathParam(min_length=8, max_length=64)]
) -> DatasetInfo:
    return request.app.state.batch_service.job_info(job_id, _owner(request))


@router.get(
    "/{job_id}/preview",
    response_model=UploadResponse,
    summary="Parsed preview, mapping and validation summary",
    responses=ERRORS,
)
async def preview(
    request: Request, job_id: Annotated[str, PathParam(min_length=8, max_length=64)]
) -> UploadResponse:
    return request.app.state.batch_service.preview(job_id, _owner(request))


@router.post(
    "/{job_id}/validate",
    response_model=UploadResponse,
    summary="Re-run validation, optionally with a corrected column mapping",
    description="Sending a mapping replaces the detected one; fare-like columns are rejected.",
    responses=ERRORS,
)
async def validate(
    request: Request,
    job_id: Annotated[str, PathParam(min_length=8, max_length=64)],
    payload: BatchActionRequest | None = None,
) -> UploadResponse:
    service = request.app.state.batch_service
    return await run_in_threadpool(service.revalidate, job_id, _owner(request), payload)


@router.post(
    "/{job_id}/predict",
    response_model=PredictionSummary,
    summary="Predict every valid row with the trained model",
    description=(
        "Runs the same predictor as `POST /api/v1/predict`, in file order, with a per-row interval. "
        "Invalid rows are skipped and stay in the report. The call is synchronous and bounded by "
        "the configured processing time limit; repeated calls return the stored result."
    ),
    responses=ERRORS,
)
async def predict(
    request: Request,
    job_id: Annotated[str, PathParam(min_length=8, max_length=64)],
    payload: BatchActionRequest | None = None,
) -> PredictionSummary:
    service = request.app.state.batch_service
    return await run_in_threadpool(service.predict, job_id, _owner(request), payload)


@router.get(
    "/{job_id}/results",
    response_model=ResultsResponse,
    summary="Paginated, searchable, sortable results",
    description=(
        "Statistics and the distribution are computed from real predictions only. Search matches "
        "row numbers and input values; sort is restricted to an allowlist."
    ),
    responses=ERRORS,
)
async def results(
    request: Request,
    job_id: Annotated[str, PathParam(min_length=8, max_length=64)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    query: Annotated[str | None, Query(max_length=120)] = None,
    sort: Annotated[str, Query(max_length=32)] = "row_number",
    order: Literal["asc", "desc"] = "asc",
) -> ResultsResponse:
    return request.app.state.batch_service.results(
        job_id,
        _owner(request),
        limit=limit,
        offset=offset,
        query=query,
        sort=sort,
        order=order,
    )


@router.get(
    "/{job_id}/errors",
    response_model=ErrorsResponse,
    summary="Invalid rows and failed predictions, with reasons",
    responses=ERRORS,
)
async def errors(
    request: Request,
    job_id: Annotated[str, PathParam(min_length=8, max_length=64)],
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ErrorsResponse:
    return request.app.state.batch_service.errors(
        job_id, _owner(request), limit=limit, offset=offset
    )


@router.get(
    "/{job_id}/download/csv",
    summary="Download results as CSV",
    responses={**ERRORS, 200: {"content": {"text/csv": {}}}},
)
async def download_csv(
    request: Request, job_id: Annotated[str, PathParam(min_length=8, max_length=64)]
) -> Response:
    payload, filename, media_type = await run_in_threadpool(
        request.app.state.batch_service.export, job_id, _owner(request), "csv"
    )
    return _attachment(payload, filename, media_type)


@router.get(
    "/{job_id}/download/xlsx",
    summary="Download results as XLSX",
    description=(
        "Three sheets: Predictions, Invalid rows and Metadata. Text cells are guarded against "
        "spreadsheet formula injection."
    ),
    responses={**ERRORS, 200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}},
)
async def download_xlsx(
    request: Request, job_id: Annotated[str, PathParam(min_length=8, max_length=64)]
) -> Response:
    payload, filename, media_type = await run_in_threadpool(
        request.app.state.batch_service.export, job_id, _owner(request), "xlsx"
    )
    return _attachment(payload, filename, media_type)


@router.get(
    "/{job_id}/download/errors",
    summary="Download the invalid/failed rows as CSV",
    responses={**ERRORS, 200: {"content": {"text/csv": {}}}},
)
async def download_errors(
    request: Request, job_id: Annotated[str, PathParam(min_length=8, max_length=64)]
) -> Response:
    payload, filename, media_type = await run_in_threadpool(
        request.app.state.batch_service.export, job_id, _owner(request), "errors"
    )
    return _attachment(payload, filename, media_type)


@router.post(
    "/{job_id}/explanations",
    response_model=BatchRowExplanationsResponse,
    summary="Explain selected rows of a predicted batch job",
    description=(
        "Computed on request only: a normal batch prediction pays no SHAP cost. Row numbers are "
        "processed in the requested order, and an unpredicted or missing row is returned with a "
        "reason instead of being dropped. The number of rows is bounded by "
        "EXPLANATION_MAX_BATCH_ROWS."
    ),
    responses=ERRORS,
)
async def explain_rows(
    request: Request,
    job_id: Annotated[str, PathParam(min_length=8, max_length=64)],
    payload: BatchRowExplanationRequest,
) -> BatchRowExplanationsResponse:
    settings: Settings = request.app.state.settings
    limit = settings.explanation_max_batch_rows
    if len(payload.row_numbers) > limit:
        raise UnsupportedRequestError(
            f"At most {limit} rows can be explained in one request.",
            {"limit": limit, "requested": len(payload.row_numbers)},
        )
    rows = await run_in_threadpool(
        request.app.state.batch_service.explanation_rows,
        job_id,
        _owner(request),
        payload.row_numbers,
    )
    return await run_in_threadpool(
        request.app.state.prediction_explanation_service.explain_batch_rows,
        job_id,
        rows,
        payload.top_k,
        request_id_var.get(),
    )


@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a job and its in-memory dataset",
    responses=ERRORS,
)
async def delete(
    request: Request, job_id: Annotated[str, PathParam(min_length=8, max_length=64)]
) -> None:
    await run_in_threadpool(
        request.app.state.batch_service.delete, job_id, _owner(request)
    )


# --------------------------------------------------------------- unlimited upload
UNLIMITED_RETENTION_MINUTES = 120
UNLIMITED_CHUNK_BYTES = 4 * 1024 * 1024


def _unlimited_jobs(request: Request) -> dict[str, dict[str, Any]]:
    """The in-process registry of unlimited-mode result files."""
    jobs = getattr(request.app.state, "batch_unlimited_jobs", None)
    if jobs is None:
        jobs = {}
        request.app.state.batch_unlimited_jobs = jobs
    return jobs


def _purge_unlimited(jobs: dict[str, dict[str, Any]]) -> None:
    now = time.time()
    for job_id, job in list(jobs.items()):
        if job["expires_at"] <= now:
            shutil.rmtree(job["directory"], ignore_errors=True)
            jobs.pop(job_id, None)


@router.post(
    "/upload-unlimited",
    response_model=UnlimitedUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a CSV with no row or size limit",
    description=(
        "The upload is streamed to a temporary file and scored in chunks with the same validation "
        "and trained model as the interactive flow, so memory stays bounded and neither the file "
        "size nor the row count is capped. The response is a summary plus a link to the full results "
        "CSV; there is no paginated preview for a file this size."
    ),
    responses=ERRORS,
)
async def upload_unlimited(
    request: Request,
    file: Annotated[UploadFile, File(description="A .csv dataset of any size")],
) -> UnlimitedUploadResponse:
    name = FilePath(file.filename or "dataset.csv").name
    if FilePath(name).suffix.lower() != ".csv":
        raise UnsupportedRequestError(
            "Unlimited mode reads .csv files. Save the workbook as .csv and upload again.",
            {"supported": [".csv"]},
        )

    settings: Settings = request.app.state.settings
    predictor = request.app.state.model_service.ensure_ready()
    jobs = _unlimited_jobs(request)
    _purge_unlimited(jobs)

    job_id = uuid4().hex
    directory = FilePath(tempfile.mkdtemp(prefix=f"batch_unlimited_{job_id[:8]}_"))
    source = directory / "input.csv"
    size = 0
    with source.open("wb") as handle:
        while True:
            block = await file.read(UNLIMITED_CHUNK_BYTES)
            if not block:
                break
            size += len(block)
            await run_in_threadpool(handle.write, block)

    results_path = directory / "results.csv"
    summary = await run_in_threadpool(score_csv, source, results_path, settings, predictor)
    jobs[job_id] = {
        "owner": _owner(request),
        "filename": name,
        "size_bytes": size,
        "directory": directory,
        "results": results_path,
        "expires_at": time.time() + UNLIMITED_RETENTION_MINUTES * 60,
    }
    return UnlimitedUploadResponse(
        job_id=job_id,
        filename=name,
        size_bytes=size,
        columns=summary["columns"],
        rows_total=summary["rows_total"],
        predicted_rows=summary["predicted_rows"],
        invalid_rows=summary["invalid_rows"],
        failed_rows=summary["failed_rows"],
        mean_fare=summary["mean_fare"],
        min_fare=summary["min_fare"],
        max_fare=summary["max_fare"],
        duration_seconds=summary["duration_seconds"],
        error_counts=summary["error_counts"],
        file_warnings=summary["file_warnings"],
        download_url=f"{settings.api_v1_prefix}/batch-predictions/{job_id}/download/unlimited",
        retention_note=(
            f"Results stay on disk for {UNLIMITED_RETENTION_MINUTES} minutes; the temporary folder "
            "is removed on a later unlimited upload or when the server restarts."
        ),
    )


@router.get(
    "/{job_id}/download/unlimited",
    summary="Download the results CSV of an unlimited-mode upload",
    responses=ERRORS,
)
async def download_unlimited(
    request: Request, job_id: Annotated[str, PathParam(min_length=8, max_length=64)]
) -> FileResponse:
    jobs = _unlimited_jobs(request)
    _purge_unlimited(jobs)
    job = jobs.get(job_id)
    if job is None or job["owner"] != _owner(request):
        raise NotFoundError("No batch job with that id in this owner scope.")
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", FilePath(job["filename"]).stem).strip("._") or "batch"
    return FileResponse(
        job["results"],
        media_type="text/csv; charset=utf-8",
        filename=f"{stem}_predictions.csv",
        headers=DOWNLOAD_HEADERS,
    )
