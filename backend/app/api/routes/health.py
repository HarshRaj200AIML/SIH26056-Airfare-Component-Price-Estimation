"""Liveness, health and readiness endpoints.

* ``/`` and ``/health`` describe the process and its dependencies and always answer 200, because a
  degraded service still needs to be observable.
* ``/ready`` is strict: 503 unless the model is loaded and (when persistence is enabled) the database
  answers a probe.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from backend.app.schemas.response import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])
STARTED_AT = time.monotonic()


def uptime_seconds() -> float:
    return round(time.monotonic() - STARTED_AT, 2)


def _database_status(request: Request) -> dict[str, Any]:
    settings = request.app.state.settings
    if not settings.persistence_enabled:
        return {"status": "disabled", "required": False}
    payload = request.app.state.database.check()
    payload["required"] = True
    return payload


@router.get(
    "/", summary="Service banner", description="Basic service identity and documentation links."
)
async def root(request: Request) -> dict[str, Any]:
    settings = request.app.state.settings
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "api_prefix": settings.api_v1_prefix,
        "documentation": {"swagger": "/docs", "redoc": "/redoc", "openapi": "/openapi.json"},
        "disclaimer": "Estimates come from a historical model; they are not live airline fares.",
        "uptime_seconds": uptime_seconds(),
    }


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Process health",
    description="Always 200 while the process is alive. Reports model and database status.",
)
async def health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    model_status = request.app.state.model_service.status_payload()
    database_status = _database_status(request)
    degraded = not model_status.get("loaded", False)
    if database_status.get("status") == "unavailable":
        degraded = True
    return HealthResponse(
        status="degraded" if degraded else "ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        uptime_seconds=uptime_seconds(),
        model=model_status,
        database=database_status,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Readiness",
    description="200 only when the model and required dependencies work.",
    responses={503: {"description": "A required dependency is unavailable."}},
)
async def ready(request: Request):
    model_status = request.app.state.model_service.status_payload()
    database_status = _database_status(request)

    checks = {"model": model_status, "database": database_status}
    model_ok = bool(model_status.get("loaded"))
    database_ok = database_status.get("status") in {"ok", "disabled"}
    is_ready = model_ok and database_ok

    if is_ready:
        message = "Service is ready to serve predictions."
    elif not model_ok:
        message = "Model is not loaded; predictions are unavailable."
    else:
        message = "Database is unreachable; prediction history is unavailable."

    payload = ReadinessResponse(ready=is_ready, checks=checks, message=message)
    return JSONResponse(status_code=200 if is_ready else 503, content=payload.model_dump())
