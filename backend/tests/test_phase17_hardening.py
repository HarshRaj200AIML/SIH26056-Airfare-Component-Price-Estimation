"""Phase 17 hardening tests: interactive documentation exposure.

The behaviour under test is production-only. ``/docs``, ``/redoc`` and ``/openapi.json`` enumerate
every route, payload and error shape, so production hides them unless ``EXPOSE_API_DOCS`` opts in.
Development keeps them: Swagger is how the local workflow is exercised.

The app object is queried without the lifespan context, so no model is loaded and no database is
touched; only the FastAPI documentation routes are exercised.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.tests.conftest import make_settings

PRODUCTION_KEY = "phase17-hardening-test-key-0123456789"


def _client(tmp_path: Path, **overrides) -> tuple[TestClient, object]:
    settings = make_settings(tmp_path, persistence_enabled=False, **overrides)
    return TestClient(create_app(settings)), settings


def test_development_serves_api_docs(tmp_path: Path) -> None:
    client, settings = _client(tmp_path)
    assert settings.docs_enabled is True
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_production_hides_api_docs_by_default(tmp_path: Path) -> None:
    client, settings = _client(
        tmp_path, environment="production", api_key=PRODUCTION_KEY
    )
    assert settings.docs_enabled is False
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_production_can_opt_in_to_api_docs(tmp_path: Path) -> None:
    client, settings = _client(
        tmp_path,
        environment="production",
        api_key=PRODUCTION_KEY,
        expose_api_docs=True,
    )
    assert settings.docs_enabled is True
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_production_still_refuses_to_start_without_api_key(tmp_path: Path) -> None:
    """Unchanged fail-closed behaviour: hiding docs must not become the only protection."""

    with pytest.raises(ValueError, match="API_KEY is required"):
        make_settings(tmp_path, environment="production", persistence_enabled=False)
