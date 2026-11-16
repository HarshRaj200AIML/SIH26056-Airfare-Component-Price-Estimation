"""Configuration parsing from environment variables, as deployments actually supply them.

The docker-compose file (and every documented deployment) passes CORS_ORIGINS as a comma-separated
string. pydantic-settings JSON-decodes complex fields *before* validators run, so without NoDecode the
service raised SettingsError at import time — a container that could never boot. These tests pin the
three accepted shapes.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def test_comma_separated_origins_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com,https://admin.example.com")
    settings = Settings()
    assert settings.cors_origins == ["https://app.example.com", "https://admin.example.com"]


def test_json_list_origins_still_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", '["https://one.example.com", "https://two.example.com"]')
    settings = Settings()
    assert settings.cors_origins == ["https://one.example.com", "https://two.example.com"]


def test_empty_origins_string_means_deny_all(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "")
    settings = Settings()
    assert settings.cors_origins == []


def test_production_refuses_to_start_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """A deployment that forgets API_KEY must fail loudly, not publish stored predictions."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("API_KEY", raising=False)
    with pytest.raises(ValidationError) as excinfo:
        Settings()
    message = str(excinfo.value)
    assert "API_KEY is required" in message
    assert "history" in message


def test_production_refuses_blank_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("API_KEY", "   ")
    with pytest.raises(ValidationError):
        Settings()


def test_development_starts_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("API_KEY", raising=False)
    settings = Settings()
    assert settings.api_key is None
    assert not settings.is_production


def test_production_flags_are_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("LOG_JSON", "true")
    monkeypatch.setenv("API_KEY", "k" * 32)
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "60")
    settings = Settings()
    assert settings.environment == "production"
    assert settings.log_json is True
    assert settings.api_key == "k" * 32
    assert settings.rate_limit_per_minute == 60
