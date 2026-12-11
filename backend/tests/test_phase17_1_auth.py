"""Phase 17.1: authentication/authorisation behaviour that Phase 17 documented but did not pin.

Scope: the shared API key that protects the stored prediction history and the derived alert
ownership scope. This is a **single-tenant, shared-key** model — a valid key reads every stored row.
No user accounts, tenancy or per-row authorisation is claimed or implemented here.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.alert_service import LOCAL_OWNER, owner_key_for
from backend.tests.conftest import make_settings, run_migrations

KEY = "phase17-1-auth-test-key-0123456789abcdef"


def _client(tmp_path: Path, key: str = KEY) -> TestClient:
    settings = make_settings(tmp_path, api_key=key)
    run_migrations(settings.database_url)
    return TestClient(create_app(settings))


def test_blank_and_whitespace_keys_are_rejected(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        for header in ("", "   ", " phase17-1-auth-test-key-0123456789abcdef"):
            response = client.get("/api/v1/predictions", headers={"X-API-Key": header})
            assert response.status_code == 401, header
            assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_header_name_is_case_insensitive_and_exact_value_is_accepted(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        assert client.get("/api/v1/predictions", headers={"x-api-key": KEY}).status_code == 200
        assert client.get("/api/v1/predictions", headers={"X-API-Key": KEY}).status_code == 200
        assert (
            client.get("/api/v1/predictions", headers={"X-API-Key": KEY.upper()}).status_code == 401
        )


def test_401_body_never_contains_the_configured_key(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        response = client.get("/api/v1/predictions", headers={"X-API-Key": "guess"})
        assert response.status_code == 401
        assert KEY not in response.text


def test_unprotected_endpoints_do_not_require_a_key(tmp_path: Path) -> None:
    """The key guards stored data, not the pricing calculators."""
    with _client(tmp_path) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/airlines").status_code in {200, 404}


def test_alert_owner_scope_is_key_derived_and_never_the_key() -> None:
    first = owner_key_for(KEY)
    assert first == owner_key_for(KEY), "ownership scope must be stable across restarts"
    assert first != owner_key_for("another-key") 
    assert KEY not in first
    assert len(first) == 64
    assert owner_key_for(None) == LOCAL_OWNER
    assert owner_key_for("") == LOCAL_OWNER


def test_every_request_gets_a_request_id_even_when_rejected(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        unauthorised = client.get("/api/v1/predictions")
        assert unauthorised.headers.get("X-Request-ID")
        echoed = client.get("/health", headers={"X-Request-ID": "phase17-1-trace"})
        assert echoed.headers.get("X-Request-ID") == "phase17-1-trace"
