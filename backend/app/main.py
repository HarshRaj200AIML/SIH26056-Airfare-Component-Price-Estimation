"""FastAPI application factory.

Run locally:
    uvicorn backend.app.main:app --reload

The model is loaded once during the lifespan and reused for every request. A load failure does not
crash the process: the API starts degraded so ``/health`` can explain what is wrong.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import (
    advice,
    airlines,
    health,
    history,
    model_info,
    prediction,
    routes,
)
from backend.app.core.config import Settings, get_settings
from backend.app.core.exceptions import ModelUnavailableError, register_exception_handlers
from backend.app.core.logging import configure_logging, get_logger
from backend.app.core.middleware import (
    BodySizeLimitMiddleware,
    RateLimitMiddleware,
    RequestContextMiddleware,
)
from backend.app.database.connection import Database
from backend.app.services.advice_service import AdviceService
from backend.app.services.explanation_service import ExplanationService
from backend.app.services.model_service import ModelService
from backend.app.services.prediction_service import PredictionService

DESCRIPTION = """
Fare estimation API for SIH 2026 problem statement SIH26056.

**What it does:** predicts a domestic airfare (INR) from cabin, airline, origin, destination,
duration, stops and the booking window (`days_left`), and returns a conformal prediction interval
calibrated per cabin.

**What it does not do:** it is not a live pricing feed. The training corpus has no departure date and
no booking timestamp, so no weekday, seasonal, holiday or future-date effect is modelled, and no
chronological accuracy is claimed.

Known weakness: the Hyderabad–Bangalore route and premium (Business) fares carry materially higher
error than the rest of the corpus; see `GET /api/v1/model-info`.
"""

TAGS_METADATA = [
    {"name": "health", "description": "Liveness, health and readiness probes."},
    {"name": "prediction", "description": "Fare estimation and SHAP explanations."},
    {"name": "advice", "description": "Buy-now vs wait advice from the estimate and its interval."},
    {"name": "catalog", "description": "Supported airlines, routes, cabins and stop categories."},
    {"name": "history", "description": "Paginated prediction history (PostgreSQL)."},
    {"name": "model", "description": "Model card: metrics, features, limitations."},
]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json)
    log = get_logger("app")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        log.info(
            "startup_begin service=%s version=%s environment=%s",
            settings.app_name,
            settings.app_version,
            settings.environment,
        )

        model = ModelService(settings)
        app.state.model_service = model
        try:
            model.load()
        except ModelUnavailableError as exc:  # start degraded, never crash-loop
            log.error("model_unavailable_at_startup reason=%s", exc.details.get("reason"))

        database = Database(settings)
        app.state.database = database
        app.state.settings = settings

        explanation = (
            ExplanationService(model.predictor, settings.explanation_cache_size)
            if model.ready
            else None
        )
        app.state.explanation_service = explanation
        app.state.prediction_service = PredictionService(settings, model, database, explanation)
        app.state.advice_service = AdviceService(settings, model, database)

        log.info(
            "startup_complete model_status=%s version_match=%s persistence_enabled=%s",
            model.status,
            model.version_match,
            settings.persistence_enabled,
        )
        try:
            yield
        finally:
            database.dispose()
            log.info("shutdown_complete")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=DESCRIPTION,
        openapi_tags=TAGS_METADATA,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
        contact={"name": "SIH26056 Airfare Component"},
        license_info={"name": "CC0-1.0 (dataset); project code per repository licence"},
    )
    app.state.settings = settings

    # --- middleware (last added = outermost) --------------------------------
    # RequestContext must wrap the limiters so their early responses still carry a request id and
    # an access-log line; CORS stays outermost so preflight requests are answered first.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.add_middleware(
        RateLimitMiddleware,
        limit_per_minute=settings.rate_limit_per_minute,
        protected_prefixes=(
            f"{settings.api_v1_prefix}/predict",
            f"{settings.api_v1_prefix}/advice",
        ),
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-API-Key", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )

    register_exception_handlers(app)

    # --- routes -------------------------------------------------------------
    app.include_router(health.router)
    prefix = settings.api_v1_prefix
    for module in (prediction, advice, airlines, routes, history, model_info):
        app.include_router(module.router, prefix=prefix)
    app.include_router(routes.cabins_router, prefix=prefix)
    app.include_router(routes.stops_router, prefix=prefix)

    return app


app = create_app()
