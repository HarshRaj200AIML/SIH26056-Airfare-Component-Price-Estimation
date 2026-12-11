"""FastAPI application factory.

Run locally:
    uvicorn backend.app.main:app --reload

The model is loaded once during the lifespan and reused for every request. A load failure does not
crash the process: the API starts degraded so ``/health`` can explain what is wrong.
"""

from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import (
    advice,
    airlines,
    alerts,
    anomaly,
    batch,
    data_intelligence,
    eco,
    explanations,
    fare_calendar,
    health,
    history,
    model_evaluation,
    model_info,
    model_research,
    prediction,
    reliability,
    route_optimizer,
    routes,
    temporal_intelligence,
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
from backend.app.services.alert_service import AlertService, owner_key_for
from backend.app.services.anomaly_service import AnomalyService
from backend.app.services.batch_service import BatchPredictionService
from backend.app.services.eco_service import EcoService
from backend.app.services.explanation_service import ExplanationService
from backend.app.services.fare_calendar_service import FareCalendarService
from backend.app.services.ingestion_service import IngestionService
from backend.app.services.model_evaluation_service import ModelEvaluationService
from backend.app.services.model_research_service import ModelResearchService
from backend.app.services.model_service import ModelService
from backend.app.services.prediction_explanation import PredictionExplanationService
from backend.app.services.prediction_service import PredictionService
from backend.app.services.reliability_service import ReliabilityService
from backend.app.services.route_optimizer_service import RouteOptimizerService
from backend.app.services.temporal_intelligence_service import TemporalIntelligenceService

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
    {
        "name": "calendar",
        "description": (
            "Booking-window comparison: the same itinerary across days_left values, ranked by "
            "model estimate. Not a date calendar — no date effects are modelled."
        ),
    },
    {"name": "catalog", "description": "Supported airlines, routes, cabins and stop categories."},
    {
        "name": "routes",
        "description": (
            "Route and budget optimization across supported directional routes. Connecting options "
            "are two independent model estimates, never a bookable itinerary."
        ),
    },
    {
        "name": "anomalies",
        "description": (
            "Statistical fare anomaly detection against context-matched reference groups. Not fraud "
            "detection and not a probability."
        ),
    },
    {
        "name": "alerts",
        "description": (
            "Owner-scoped price alerts. Model-estimate alerts work without any external provider; "
            "observed-fare alerts stay inactive until a verified observation source exists."
        ),
    },
    {
        "name": "eco",
        "description": (
            "Route-level CO2 and CO2e estimates from documented short-haul factors, with their "
            "assumptions and limitations."
        ),
    },
    {
        "name": "batch",
        "description": (
            "CSV/XLSX dataset upload, row-level validation, column mapping and batch prediction "
            "with the same trained model as /predict. Jobs are in-memory and transient."
        ),
    },
    {
        "name": "explanations",
        "description": (
            "Phase 19 model interpretability: reconciled SHAP attributions, deterministic prose and "
            "a grounded question-answering layer. Not causal explanations and not live fares."
        ),
    },
    {"name": "history", "description": "Paginated prediction history (PostgreSQL)."},
    {"name": "model", "description": "Model card: metrics, features, limitations."},
    {
        "name": "model-evaluation",
        "description": (
            "Read-only Phase 20 experiment dashboard: five models, selection guards, segment "
            "errors and residual evidence. No model is loaded or trained for these endpoints."
        ),
    },
    {
        "name": "model-research",
        "description": (
            "Read-only Phase 24 research evidence: bounded hyperparameter screening, per-family "
            "finalists, validation-only ensembles and one post-freeze test evaluation. No candidate "
            "is promoted; the Phase 3 model remains active."
        ),
    },
    {
        "name": "reliability",
        "description": (
            "Read-only Phase 25 route reliability, conformal calibration study, input "
            "out-of-distribution profile and confidence categories. Categories are historical "
            "evidence descriptors, not probabilities; the Phase 3 model remains active."
        ),
    },
    {
        "name": "data-intelligence",
        "description": (
            "Phase 23 fare observations: CSV/XLSX ingest, row-level validation, duplicate "
            "detection, provenance and route fare history. Imported records are historical "
            "observations, never live prices; no authorized provider is configured by default."
        ),
    },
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
        reliability = ReliabilityService(
            settings.phase25_artifacts_dir, settings.phase25_calibration_dir
        )
        app.state.reliability_service = reliability
        app.state.temporal_intelligence_service = TemporalIntelligenceService(
            settings.phase26_artifacts_dir
        )
        app.state.prediction_service = PredictionService(
            settings, model, database, explanation, reliability
        )
        app.state.prediction_explanation_service = PredictionExplanationService(
            settings, model, explanation
        )
        app.state.advice_service = AdviceService(settings, model, database)
        app.state.fare_calendar_service = FareCalendarService(settings, model)
        app.state.route_optimizer_service = RouteOptimizerService(settings, model, database)
        app.state.anomaly_service = AnomalyService(settings, model, database)
        app.state.alert_service = AlertService(settings, model, database)
        app.state.eco_service = EcoService(settings, model, database)
        app.state.batch_service = BatchPredictionService(settings, model)
        app.state.ingestion_service = IngestionService(settings, database, model)
        app.state.model_evaluation_service = ModelEvaluationService(settings.phase20_artifacts_dir)
        app.state.model_research_service = ModelResearchService(settings.phase24_artifacts_dir)

        # Optional in-process poller (off by default). One worker may run it; a deployment that
        # schedules evaluations externally must not, so it is opt-in and bounded per cycle.
        stop_poller = threading.Event()
        poller: threading.Thread | None = None
        if settings.alerts_scheduler_enabled and settings.persistence_enabled:

            def _poll_alerts() -> None:
                owner = owner_key_for(settings.api_key)
                while not stop_poller.wait(settings.alerts_poll_seconds):
                    try:
                        app.state.alert_service.evaluate_all(owner)
                    except Exception:
                        log.exception("alert_poller_cycle_failed")

            poller = threading.Thread(target=_poll_alerts, name="alert-poller", daemon=True)
            poller.start()
            log.info("alert_poller_started interval_seconds=%s", settings.alerts_poll_seconds)

        log.info(
            "startup_complete model_status=%s version_match=%s persistence_enabled=%s",
            model.status,
            model.version_match,
            settings.persistence_enabled,
        )
        try:
            yield
        finally:
            stop_poller.set()
            if poller is not None:
                poller.join(timeout=2)
            database.dispose()
            log.info("shutdown_complete")

    # Interactive docs describe every route and schema, so production serves them only when an
    # operator sets EXPOSE_API_DOCS=true. Development keeps them, which is where they are used.
    docs_enabled = settings.docs_enabled
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=DESCRIPTION,
        openapi_tags=TAGS_METADATA,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
        contact={"name": "SIH26056 Airfare Component"},
        license_info={"name": "CC0-1.0 (dataset); project code per repository licence"},
    )
    app.state.settings = settings
    prefix = settings.api_v1_prefix

    # The dataset upload is the one endpoint allowed a body larger than the global cap. The extra
    # headroom covers the multipart boundaries; the file itself is measured again after parsing.
    body_limits = {
        f"{prefix}/batch-predictions/upload": settings.batch_max_upload_bytes + 64 * 1024,
        # Unlimited mode streams the upload to disk and never buffers it, so it carries no body cap.
        f"{prefix}/batch-predictions/upload-unlimited": None,
        f"{prefix}/data-intelligence/ingestions/preview": (
            settings.ingestion_max_upload_bytes + 64 * 1024
        ),
        f"{prefix}/data-intelligence/ingestions": settings.ingestion_max_upload_bytes + 64 * 1024,
    }

    # --- middleware (last added = outermost) --------------------------------
    # RequestContext must wrap the limiters so their early responses still carry a request id and
    # an access-log line; CORS stays outermost so preflight requests are answered first.
    app.add_middleware(
        BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes, path_limits=body_limits
    )
    trusted_proxies = settings.trusted_proxy_networks
    app.add_middleware(
        RateLimitMiddleware,
        limit_per_minute=settings.rate_limit_per_minute,
        trusted_proxies=trusted_proxies,
        protected_prefixes=(
            f"{settings.api_v1_prefix}/predict",
            f"{settings.api_v1_prefix}/advice",
            f"{settings.api_v1_prefix}/fare-calendar",
            f"{settings.api_v1_prefix}/routes/optimize",
            f"{settings.api_v1_prefix}/anomalies/detect",
            f"{settings.api_v1_prefix}/eco/estimate",
            f"{settings.api_v1_prefix}/eco/compare",
            f"{settings.api_v1_prefix}/batch-predictions",
            f"{settings.api_v1_prefix}/explanations",
            f"{settings.api_v1_prefix}/model-evaluation",
            f"{settings.api_v1_prefix}/model-research",
            f"{settings.api_v1_prefix}/reliability",
            f"{settings.api_v1_prefix}/data-intelligence",
        ),
    )
    app.add_middleware(RequestContextMiddleware, trusted_proxies=trusted_proxies)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-API-Key", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )

    register_exception_handlers(app)

    # --- routes -------------------------------------------------------------
    app.include_router(health.router)
    for module in (prediction, advice, fare_calendar, airlines, routes, history, model_info):
        app.include_router(module.router, prefix=prefix)
    app.include_router(routes.cabins_router, prefix=prefix)
    app.include_router(routes.stops_router, prefix=prefix)
    for module in (route_optimizer, anomaly, alerts, eco):
        app.include_router(module.router, prefix=prefix)
    app.include_router(alerts.notifications_router, prefix=prefix)
    app.include_router(batch.router, prefix=prefix)
    app.include_router(explanations.router, prefix=prefix)
    app.include_router(model_evaluation.router, prefix=prefix)
    app.include_router(model_research.router, prefix=prefix)
    app.include_router(reliability.router, prefix=prefix)
    app.include_router(data_intelligence.router, prefix=prefix)
    app.include_router(temporal_intelligence.router, prefix=prefix)

    return app


app = create_app()
