"""Application exceptions and the handlers that turn them into safe HTTP responses.

Rules enforced here:
* clients never see a stack trace or an internal path;
* every error body has the same shape, so the frontend can render one component;
* unexpected errors are logged with the traceback but answered generically.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.core.logging import get_logger, request_id_var

log = get_logger("errors")

DISCLAIMER = (
    "This value is a model estimate derived from historical dataset patterns. It is not a live "
    "airline quotation and does not reflect current inventory, taxes or availability."
)


class AppError(Exception):
    """Base class for errors we deliberately surface to clients."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: str = "INTERNAL_ERROR"
    message: str = "An unexpected error occurred."

    def __init__(self, message: str | None = None, details: dict[str, Any] | None = None):
        self.message = message or self.message
        self.details = details or {}
        super().__init__(self.message)


class ModelUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "MODEL_UNAVAILABLE"
    message = "The prediction model is not available."


class EvaluationDataUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "EVALUATION_DATA_UNAVAILABLE"
    message = "The model-evaluation evidence is unavailable."


class ResearchDataUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "RESEARCH_DATA_UNAVAILABLE"
    message = "The Phase 24 model-research evidence is unavailable."


class ReliabilityDataUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "RELIABILITY_DATA_UNAVAILABLE"
    message = "The Phase 25 reliability evidence is unavailable."


class DatabaseUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "DATABASE_UNAVAILABLE"
    message = "The prediction history database is currently unavailable."


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "NOT_FOUND"
    message = "The requested resource does not exist."


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "UNAUTHORIZED"
    message = "A valid API key is required for this endpoint."


class UnsupportedRequestError(AppError):
    """The request is well-formed but outside what this system can honestly compute."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "UNSUPPORTED_REQUEST"
    message = "The request is outside the verified coverage of this service."


class PayloadTooLargeError(AppError):
    status_code = 413  # avoid the deprecated starlette constant name
    code = "PAYLOAD_TOO_LARGE"
    message = "The request body exceeds the configured size limit."


class RateLimitError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "RATE_LIMITED"
    message = "Too many requests. Please retry shortly."


def error_body(
    code: str, message: str, details: dict[str, Any] | None = None, status_text: str = "error"
) -> dict[str, Any]:
    return {
        "success": False,
        "error": {"code": code, "message": message, "details": details or {}},
        "status": status_text,
        "request_id": request_id_var.get(),
    }


def register_exception_handlers(app: FastAPI) -> None:
    # Imported lazily: keeps the ML package out of the import path of pure-HTTP tests.
    from src.inference.predict import PredictionError

    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        log.warning("app_error code=%s message=%s", exc.code, exc.message)
        return JSONResponse(
            status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.details)
        )

    @app.exception_handler(PredictionError)
    async def _prediction_error(_: Request, exc: PredictionError) -> JSONResponse:
        """Phase 3 validation failures become 422 with the original machine-readable code."""
        log.info("validation_failure code=%s message=%s", exc.code, exc.message)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_body(exc.code, exc.message, exc.details, status_text="validation_error"),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = {
            "fields": [
                {
                    "field": ".".join(str(p) for p in err.get("loc", []) if p != "body"),
                    "message": err.get("msg", "invalid value"),
                    "type": err.get("type", "value_error"),
                }
                for err in exc.errors()
            ]
        }
        log.info("schema_validation_failure fields=%s", [f["field"] for f in details["fields"]])
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_body(
                "VALIDATION_ERROR",
                "The request payload failed schema validation.",
                details,
                status_text="validation_error",
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 401: "UNAUTHORIZED"}.get(
            exc.status_code, "HTTP_ERROR"
        )
        return JSONResponse(
            status_code=exc.status_code, content=error_body(code, str(exc.detail), None)
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled_exception type=%s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_body(
                "INTERNAL_ERROR", "An unexpected error occurred while processing the request."
            ),
        )
