"""Configuration for the Phase 4 API, sourced entirely from environment variables / .env."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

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
    expected_model_version: str = "phase3-v1.0.0"
    explanation_cache_size: int = 256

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

    @field_validator("model_dir", "reports_dir", mode="before")
    @classmethod
    def _resolve_path(cls, value: Any) -> Any:
        if value in (None, ""):
            return value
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
