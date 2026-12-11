"""HTTP middleware: request correlation, access logging, body-size cap, rate limiting, API key.

Middleware answers its own errors as JSON instead of raising: with Starlette's layering, exceptions
raised inside middleware do not reach the ``@app.exception_handler`` registrations.
"""

from __future__ import annotations

import secrets
import time
import uuid
from collections import defaultdict, deque
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from backend.app.core.client_ip import resolve_client_ip
from backend.app.core.config import Settings
from backend.app.core.exceptions import UnauthorizedError, error_body
from backend.app.core.logging import get_logger, request_id_var

log = get_logger("middleware")

REQUEST_ID_HEADER = "X-Request-ID"


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns or propagates a request id, logs one access line, and echoes the id back."""

    def __init__(self, app: ASGIApp, trusted_proxies: tuple[Any, ...] = ()) -> None:
        super().__init__(app)
        self.trusted_proxies = trusted_proxies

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
                resolve_client_ip(
                    request.client.host if request.client else None,
                    request.headers.get("x-forwarded-for"),
                    self.trusted_proxies,
                ),
            )
            request_id_var.reset(token)


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Rejects oversized bodies before they are parsed (declared Content-Length only).

    A path prefix may carry its own, larger limit. The dataset upload needs that: its configured
    cap is megabytes, while every other endpoint keeps the small global cap.
    """

    def __init__(
        self, app: ASGIApp, max_bytes: int, path_limits: dict[str, int | None] | None = None
    ):
        super().__init__(app)
        self.max_bytes = max_bytes
        self.path_limits = dict(path_limits or {})

    def _limit_for(self, path: str) -> int | None:
        # ``None`` means the path carries no body cap at all (the unlimited batch upload).
        for prefix, limit in self.path_limits.items():
            if path.startswith(prefix):
                return limit
        return self.max_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint):
        limit = self._limit_for(request.url.path)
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
            if limit is not None and declared > limit:
                log.warning("payload_too_large declared_bytes=%s limit=%s", declared, limit)
                return JSONResponse(
                    status_code=413,
                    content=error_body(
                        "PAYLOAD_TOO_LARGE",
                        "The request body exceeds the configured size limit.",
                        {"limit_bytes": limit, "received_bytes": declared},
                    ),
                )
        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window limiter per client IP over selected path prefixes.

    State is in-process, so the effective limit multiplies by the worker count. Documented in
    SECURITY_REPORT.md; a shared store is Phase 5 work.

    The bucket key comes from ``resolve_client_ip``: behind a configured trusted proxy the
    X-Forwarded-For chain is walked from the right, so an appended spoofed prefix cannot
    choose someone else's bucket, and with no trusted proxy the header is ignored entirely.
    """

    def __init__(
        self,
        app: ASGIApp,
        limit_per_minute: int,
        protected_prefixes: tuple[str, ...],
        trusted_proxies: tuple[Any, ...] = (),
        max_buckets: int = 10_000,
    ):
        super().__init__(app)
        self.limit = limit_per_minute
        self.window = 60.0
        self.prefixes = protected_prefixes
        self.trusted_proxies = trusted_proxies
        self.max_buckets = max_buckets
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, now: float) -> None:
        """Drop buckets that have aged out once the table grows past its cap.

        Without this, one bucket per distinct client address accumulates for the life of the
        process — a memory-growth path a public host cannot bound.
        """
        if len(self._hits) <= self.max_buckets:
            return
        stale = [key for key, hits in self._hits.items() if not hits or now - hits[-1] > self.window]
        for key in stale:
            del self._hits[key]

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint):
        if self.limit <= 0 or not request.url.path.startswith(self.prefixes):
            return await call_next(request)

        client = resolve_client_ip(
            request.client.host if request.client else None,
            request.headers.get("x-forwarded-for"),
            self.trusted_proxies,
        )
        now = time.monotonic()
        self._prune(now)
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
