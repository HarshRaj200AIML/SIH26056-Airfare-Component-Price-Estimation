"""HTTP middleware: request correlation, access logging, body-size cap, rate limiting, API key.

Middleware answers its own errors as JSON instead of raising: with Starlette's layering, exceptions
raised inside middleware do not reach the ``@app.exception_handler`` registrations.
"""

from __future__ import annotations

import secrets
import time
import uuid
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from backend.app.core.config import Settings
from backend.app.core.exceptions import UnauthorizedError, error_body
from backend.app.core.logging import get_logger, request_id_var

log = get_logger("middleware")

REQUEST_ID_HEADER = "X-Request-ID"


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns or propagates a request id, logs one access line, and echoes the id back."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint):
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        except Exception:
            log.exception("unhandled_middleware_exception path=%s", request.url.path)
            return JSONResponse(
                status_code=500,
                content=error_body(
                    "INTERNAL_ERROR", "An unexpected error occurred while processing the request."
                ),
                headers={REQUEST_ID_HEADER: request_id},
            )
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            log.info(
                "request method=%s path=%s status=%s duration_ms=%.2f client=%s",
                request.method,
                request.url.path,
                status_code,
                elapsed_ms,
                request.client.host if request.client else "-",
            )
            request_id_var.reset(token)


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Rejects oversized bodies before they are parsed (declared Content-Length only)."""

    def __init__(self, app: ASGIApp, max_bytes: int):
        super().__init__(app)
        self.max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint):
        length = request.headers.get("content-length")
        if length is not None:
            try:
                declared = int(length)
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content=error_body(
                        "INVALID_CONTENT_LENGTH", "Malformed Content-Length header."
                    ),
                )
            if declared > self.max_bytes:
                log.warning(
                    "payload_too_large declared_bytes=%s limit=%s", declared, self.max_bytes
                )
                return JSONResponse(
                    status_code=413,
                    content=error_body(
                        "PAYLOAD_TOO_LARGE",
                        "The request body exceeds the configured size limit.",
                        {"limit_bytes": self.max_bytes, "received_bytes": declared},
                    ),
                )
        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window limiter per client IP over selected path prefixes.

    State is in-process, so the effective limit multiplies by the worker count. Documented in
    SECURITY_REPORT.md; a shared store is Phase 5 work.
    """

    def __init__(self, app: ASGIApp, limit_per_minute: int, protected_prefixes: tuple[str, ...]):
        super().__init__(app)
        self.limit = limit_per_minute
        self.window = 60.0
        self.prefixes = protected_prefixes
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint):
        if self.limit <= 0 or not request.url.path.startswith(self.prefixes):
            return await call_next(request)

        client = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = self._hits[client]
        while bucket and now - bucket[0] > self.window:
            bucket.popleft()
        if len(bucket) >= self.limit:
            retry_after = max(1, int(self.window - (now - bucket[0])))
            log.warning("rate_limited client=%s path=%s", client, request.url.path)
            return JSONResponse(
                status_code=429,
                content=error_body(
                    "RATE_LIMITED",
                    "Too many requests. Please retry shortly.",
                    {"limit_per_minute": self.limit, "retry_after_seconds": retry_after},
                ),
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)
        return await call_next(request)


async def require_api_key(request: Request) -> None:
    """Dependency for history endpoints: enforce the shared key when one is configured."""
    settings: Settings = request.app.state.settings
    if not settings.api_key:
        return  # prototype mode: no key configured, access is open (documented limitation)
    # Constant-time compare: a plain != leaks key prefix information through response timing.
    provided = request.headers.get("X-API-Key") or ""
    if not secrets.compare_digest(provided, settings.api_key):
        raise UnauthorizedError(
            "A valid API key is required for this endpoint.", {"header": "X-API-Key"}
        )
