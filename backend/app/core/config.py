"""Configuration for the Phase 4 API, sourced entirely from environment variables / .env."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from backend.app.core.client_ip import parse_trusted_proxies

# backend/app/core/config.py -> repo root
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime settings. Every field maps to an upper-case environment variable."""

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        # Pydantic echoes the invalid input in validation errors, and this object holds DATABASE_URL
        # with its password. Startup tracebacks go to the platform log stream, so keep values out.
        hide_input_in_errors=True,
    )

    # --- application -------------------------------------------------------
    app_name: str = "SIH26056 Airfare Price Estimation API"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    environment: str = "development"
    log_level: str = "INFO"
    log_json: bool = False

    # --- model -------------------------------------------------------------
    model_dir: Path = REPO_ROOT / "models" / "phase3"
    reports_dir: Path = REPO_ROOT / "reports" / "phase3"
    # Read-only Phase 21 dashboard evidence. No model artifact is loaded from this directory.
    phase20_artifacts_dir: Path = REPO_ROOT / "artifacts" / "phase_20"
    # Read-only Phase 24 research evidence. Experimental candidates only; no model is loaded.
    phase24_artifacts_dir: Path = REPO_ROOT / "artifacts" / "phase_24"
    # Read-only Phase 25 reliability evidence and its conformal calibration study.
    phase25_artifacts_dir: Path = REPO_ROOT / "artifacts" / "phase_25"
    phase25_calibration_dir: Path = REPO_ROOT / "models" / "phase25" / "calibration"
    # Read-only Phase 26 temporal-intelligence evidence. Aggregates only; no model is loaded.
    phase26_artifacts_dir: Path = REPO_ROOT / "artifacts" / "phase_26"
    expected_model_version: str = "phase3-v1.0.0"
    explanation_cache_size: int = 256
    # Optional corpus used for context-specific baselines (route durations, anomaly reference groups).
    # Absent is a supported state: the dependent features answer `insufficient_evidence`.
    reference_dataset_path: Path | None = None

    # --- database ----------------------------------------------------------
    database_url: str = "postgresql+psycopg2://airfare:airfare@localhost:5432/airfare"
    persistence_enabled: bool = True
    db_echo: bool = False
    db_pool_pre_ping: bool = True
    db_connect_timeout: int = 5

    # --- security ----------------------------------------------------------
    # NoDecode stops pydantic-settings from JSON-decoding the raw env value first: the deployments
    # pass a comma-separated list (docker-compose default), which would otherwise raise SettingsError
    # before the validator below ever runs and crash the container at import time.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
        ]
    )
    api_key: str | None = None
    rate_limit_per_minute: int = 120
    max_request_bytes: int = 32_768
    # Swagger, ReDoc and the OpenAPI schema enumerate every route and payload shape. They stay on
    # for local development; production hides them unless an operator explicitly opts in with
    # EXPOSE_API_DOCS=true. ``None`` means "decide from ENVIRONMENT".
    expose_api_docs: bool | None = None
    # Reverse proxies whose X-Forwarded-For chain may be believed, as a comma-separated list
    # of IP addresses or CIDR blocks (e.g. "172.16.0.0/12"). Empty by default: with no
    # configured proxy the TCP peer address is the client and a client-supplied header is
    # ignored. A wildcard is rejected outright, because trusting every peer would make the
    # per-IP rate limiter spoofable with one header value.
    trusted_proxy_ips: Annotated[list[str], NoDecode] = Field(default_factory=list)

    # --- Phase 14 smart alerts -------------------------------------------------
    # The in-process polling loop is opt-in: a single worker may evaluate due alerts, a deployment
    # that already schedules evaluations externally must not run both.
    alerts_scheduler_enabled: bool = False
    alerts_poll_seconds: int = 900
    alerts_max_per_cycle: int = 50
    alerts_max_failures: int = 5
    alert_default_cooldown_minutes: int = 360
    # Email delivery exists as a provider, but it is disabled unless an operator configures a
    # sender. No SMTP host, user or password is ever invented or defaulted.
    alert_email_enabled: bool = False
    alert_email_from: str | None = None

    # --- Phase 18 batch dataset upload ---------------------------------------
    # Every limit is configurable but never absent: an upload always has a size, row, column and
    # time bound. The retention window and the job cap bound the in-memory dataset store too.
    # Raised from 5 MiB to 500 MiB on request: the encoded/parsed bytes are still bounded, and the
    # row, column, cell and wall-clock caps below remain the effective protection against a huge file.
    batch_max_upload_bytes: int = 500 * 1024 * 1024
    # A row costs about 20 ms of single-row serving, so the row cap and the 1800 s processing cap
    # are kept in step; a file larger than this is scored with artifacts/phase_26/bulk_predict.py.
    batch_max_rows: int = 50_000
    batch_max_columns: int = 40
    batch_max_cell_chars: int = 512
    batch_preview_rows: int = 10
    batch_max_jobs: int = 10
    batch_retention_minutes: int = 30
    batch_max_processing_seconds: int = 1800
    batch_max_errors_returned: int = 200

    # --- Phase 19 prediction explanations ------------------------------------
    # A single explanation is cheap after the explainer is built; a batch is bounded in both rows
    # and wall-clock time so SHAP work cannot occupy a worker indefinitely.
    explanation_max_batch_rows: int = 10
    explanation_max_batch_seconds: int = 30

    # --- Phase 23 airfare observations --------------------------------------
    # An ingestion file is parsed with the same hardened, in-memory reader as the Phase 18 upload;
    # these limits are the ingestion-specific bound and are never absent. ``ingestion_max_attempts``
    # is the *total* number of insert attempts, so a transient database error cannot loop forever.
    ingestion_max_upload_bytes: int = 5 * 1024 * 1024
    ingestion_max_rows: int = 2000
    ingestion_max_columns: int = 40
    ingestion_max_cell_chars: int = 512
    ingestion_preview_rows: int = 10
    ingestion_max_issues_returned: int = 200
    ingestion_max_attempts: int = 3
    ingestion_retry_base_delay_seconds: float = 0.05
    #: A provider record observed more than this many hours in the future is rejected as a clock or
    #: timezone defect, not silently accepted as "the latest fare"."
    ingestion_future_tolerance_hours: int = 1
    #: Minimum rows in a route+cabin group before an outlier check is attempted at all.
    ingestion_outlier_min_group: int = 30
    #: Modified z-score above which a fare is *flagged* (never dropped) as an outlier.
    ingestion_outlier_z_threshold: float = 3.5
    # An authorized provider adapter stays disabled unless an operator supplies a real endpoint,
    # credentials and permission. Nothing is invented or defaulted here.
    fare_provider_name: str | None = None
    fare_provider_api_endpoint: str | None = None
    fare_provider_api_key: str | None = None
    fare_provider_api_timeout_seconds: int = 10

    @field_validator(
        "model_dir", "reports_dir", "phase20_artifacts_dir", "phase24_artifacts_dir",
        "phase25_artifacts_dir", "phase25_calibration_dir", "phase26_artifacts_dir",
        "reference_dataset_path",
        mode="before",
    )
    @classmethod
    def _resolve_path(cls, value: Any) -> Any:
        if value in (None, ""):
            return None if value == "" else value
        path = Path(value).expanduser()
        return path if path.is_absolute() else (REPO_ROOT / path)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: Any) -> Any:
        """Accept a comma-separated string as well as a JSON list."""
        if isinstance(value, str):
            text = value.strip()
            if not text:
                return []
            if text.startswith("["):
                # NoDecode hands over the raw string, so a JSON list has to be decoded here.
                return json.loads(text)
            return [origin.strip() for origin in text.split(",") if origin.strip()]
        return value

    @field_validator("trusted_proxy_ips", mode="before")
    @classmethod
    def _split_trusted_proxies(cls, value: Any) -> Any:
        """Accept a comma-separated string and reject anything that is not a network.

        Validated here rather than at request time: a typo must fail the boot, not quietly
        disable proxy trust on a deployment that believes it is configured.
        """
        if isinstance(value, str):
            value = [entry.strip() for entry in value.split(",") if entry.strip()]
        if value is None:
            return []
        parse_trusted_proxies(value)  # raises ValueError naming the offending entry
        return list(value)

    @model_validator(mode="after")
    def _require_api_key_in_production(self) -> Settings:
        """Refuse to start in production without the history API key.

        ``require_api_key`` opens the history endpoints when no key is configured, which is fine for
        local demos but silently publishes stored predictions on a public host. docker-compose
        defaults API_KEY to empty, so a forgotten secret would have produced an exposed deployment
        instead of a failed boot. Fail fast with a message an operator can act on (never echoing the
        value).
        """
        if self.is_production and not (self.api_key or "").strip():
            raise ValueError(
                "API_KEY is required when ENVIRONMENT=production: without it the prediction history "
                "endpoints are publicly readable. Set API_KEY to a long random value "
                "(e.g. `openssl rand -hex 32`) in the deployment environment."
            )
        return self

    @field_validator("log_level")
    @classmethod
    def _upper_level(cls, value: str) -> str:
        level = str(value).upper()
        if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("log_level must be one of DEBUG/INFO/WARNING/ERROR/CRITICAL")
        return level

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"production", "prod"}

    @property
    def trusted_proxy_networks(self) -> tuple[Any, ...]:
        """Parsed forms of ``trusted_proxy_ips`` for the request middleware."""
        return parse_trusted_proxies(self.trusted_proxy_ips)

    @property
    def docs_enabled(self) -> bool:
        """Whether /docs, /redoc and /openapi.json are served."""
        if self.expose_api_docs is not None:
            return self.expose_api_docs
        return not self.is_production


@lru_cache
def get_settings() -> Settings:
    return Settings()
