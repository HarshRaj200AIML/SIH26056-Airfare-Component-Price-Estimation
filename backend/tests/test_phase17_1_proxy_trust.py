"""Phase 17.1: client identity behind a reverse proxy, and its effect on rate limiting.

The Phase 17 finding was that uvicorn's ``--forwarded-allow-ips`` default (127.0.0.1) means that
behind the ``web``/``edge`` containers every request appears to come from the proxy, so the per-IP
limiter collapses to one bucket. The remediation moves that decision into the application
(``backend/app/core/client_ip.py``) against an explicit ``TRUSTED_PROXY_IPS`` list, and the API's
uvicorn command now passes ``--no-proxy-headers`` so there is exactly one owner of the trust decision.

These tests exercise the resolver directly and the middleware through a real app. No reverse proxy
was started: the forwarded chain is supplied as a header with a chosen TCP peer, which is precisely
the input uvicorn/Starlette would hand the middleware.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core.client_ip import (
    MAX_FORWARDED_HOPS,
    parse_trusted_proxies,
    resolve_client_ip,
)
from backend.app.core.config import Settings
from backend.app.core.middleware import RateLimitMiddleware
from backend.app.main import create_app
from backend.tests.conftest import VALID_PAYLOAD, make_settings

PROXY = "10.0.0.1"
TRUSTED = parse_trusted_proxies([PROXY])


def _app(tmp_path: Path, limit: int = 2, trusted: list[str] | None = None) -> TestClient:
    settings = make_settings(
        tmp_path,
        persistence_enabled=False,
        rate_limit_per_minute=limit,
        trusted_proxy_ips=trusted if trusted is not None else [PROXY],
    )
    return TestClient(create_app(settings), client=(PROXY, 5000))


# --------------------------------------------------------------------------- 1. direct client
def test_direct_client_is_the_tcp_peer_and_header_is_ignored() -> None:
    # No trusted proxy configured: a header claiming another address must not change identity.
    assert resolve_client_ip("203.0.113.7", None, ()) == "203.0.113.7"
    assert resolve_client_ip("203.0.113.7", "198.51.100.9", ()) == "203.0.113.7"


# --------------------------------------------------------------------------- 2. trusted proxy
def test_trusted_proxy_resolves_forwarded_client() -> None:
    assert resolve_client_ip(PROXY, "198.51.100.9", TRUSTED) == "198.51.100.9"
    # Two-hop chain (edge -> web -> api): the right-most untrusted hop is the client.
    chain = "198.51.100.9, 10.0.0.2"
    assert resolve_client_ip(PROXY, chain, parse_trusted_proxies(["10.0.0.0/8"])) == "198.51.100.9"


# --------------------------------------------------------------------------- 3. untrusted proxy
def test_untrusted_peer_cannot_claim_a_forwarded_identity() -> None:
    assert resolve_client_ip("192.0.2.50", "198.51.100.9", TRUSTED) == "192.0.2.50"


# --------------------------------------------------------------------------- 4. spoofed header
def test_spoofed_prefix_cannot_choose_the_bucket() -> None:
    """A client that prepends its own X-Forwarded-For entry is resolved to its real address."""
    spoofed = "1.2.3.4, 198.51.100.9"  # 1.2.3.4 is attacker-supplied; 198.51.100.9 was appended
    assert resolve_client_ip(PROXY, spoofed, TRUSTED) == "198.51.100.9"
    # Even a fully attacker-controlled-looking chain resolves to the nearest untrusted hop.
    assert resolve_client_ip(PROXY, "9.9.9.9", TRUSTED) == "9.9.9.9"


# --------------------------------------------------------------------------- 5. independent buckets
def test_each_client_behind_the_proxy_gets_its_own_bucket(tmp_path: Path) -> None:
    with _app(tmp_path, limit=1) as client:
        first = client.post(
            "/api/v1/predict", json=VALID_PAYLOAD, headers={"X-Forwarded-For": "198.51.100.9"}
        )
        assert first.status_code == 200
        # Same client, one request over the limit.
        assert (
            client.post(
                "/api/v1/predict", json=VALID_PAYLOAD, headers={"X-Forwarded-For": "198.51.100.9"}
            ).status_code
            == 429
        )
        # A different client is not affected by the first client's exhausted bucket.
        assert (
            client.post(
                "/api/v1/predict", json=VALID_PAYLOAD, headers={"X-Forwarded-For": "203.0.113.20"}
            ).status_code
            == 200
        )


# --------------------------------------------------------------------------- 6. threshold behaviour
def test_threshold_and_retry_after_are_reported(tmp_path: Path) -> None:
    with _app(tmp_path, limit=2) as client:
        for _ in range(2):
            assert client.post("/api/v1/predict", json=VALID_PAYLOAD).status_code == 200
        limited = client.post("/api/v1/predict", json=VALID_PAYLOAD)
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"
        assert int(limited.headers["Retry-After"]) >= 1
        # The limiter is scoped: an unprotected path is still served.
        assert client.get("/health").status_code == 200


def test_spoofed_header_variations_share_one_bucket_without_trust(tmp_path: Path) -> None:
    """With no trusted proxy, rotating X-Forwarded-For must not reset the limit."""
    settings = make_settings(
        tmp_path, persistence_enabled=False, rate_limit_per_minute=1, trusted_proxy_ips=[]
    )
    with TestClient(create_app(settings), client=("192.0.2.50", 5000)) as client:
        assert (
            client.post(
                "/api/v1/predict", json=VALID_PAYLOAD, headers={"X-Forwarded-For": "1.1.1.1"}
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/predict", json=VALID_PAYLOAD, headers={"X-Forwarded-For": "2.2.2.2"}
            ).status_code
            == 429
        )


# --------------------------------------------------------------------------- 7. malformed headers
def test_missing_and_malformed_forwarded_headers_fall_back_to_the_peer() -> None:
    assert resolve_client_ip(PROXY, None, TRUSTED) == PROXY
    assert resolve_client_ip(PROXY, "   ", TRUSTED) == PROXY
    assert resolve_client_ip(PROXY, "not-an-ip", TRUSTED) == PROXY
    assert resolve_client_ip(PROXY, "198.51.100.9, garbage", TRUSTED) == PROXY
    assert resolve_client_ip(PROXY, "", TRUSTED) == PROXY
    assert resolve_client_ip(None, "198.51.100.9", TRUSTED) == "unknown"
    # An oversized chain is truncated to the right-most hops rather than trusted wholesale.
    long_chain = ", ".join(f"203.0.113.{i}" for i in range(1, MAX_FORWARDED_HOPS + 6))
    resolved = resolve_client_ip(PROXY, long_chain, TRUSTED)
    assert resolved == f"203.0.113.{MAX_FORWARDED_HOPS + 5}"


def test_all_trusted_chain_reports_the_left_most_hop() -> None:
    """An internal caller (proxy to proxy, no real client) resolves deterministically."""
    assert resolve_client_ip(PROXY, "10.0.0.2", parse_trusted_proxies(["10.0.0.0/8"])) == "10.0.0.2"


# --------------------------------------------------------------------------- 8. configuration
def test_production_configuration_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    for bad in ("*", "0.0.0.0/0", "::/0", "not-an-address", "10.0.0.1/99"):
        with pytest.raises(ValueError):
            Settings(trusted_proxy_ips=[bad], persistence_enabled=False)

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("API_KEY", "k" * 32)
    monkeypatch.setenv("TRUSTED_PROXY_IPS", "172.16.0.0/12")
    settings = Settings(persistence_enabled=False)
    assert settings.is_production
    assert len(settings.trusted_proxy_networks) == 1

    monkeypatch.setenv("TRUSTED_PROXY_IPS", "*")
    with pytest.raises(ValueError):
        Settings(persistence_enabled=False)


def test_bucket_table_is_bounded() -> None:
    middleware = RateLimitMiddleware(
        app=lambda scope, receive, send: None,  # type: ignore[arg-type]
        limit_per_minute=1,
        protected_prefixes=("/",),
        max_buckets=2,
    )
    now = time.monotonic()
    middleware._hits["stale-1"].append(now - 120)
    middleware._hits["stale-2"].append(now - 120)
    middleware._hits["fresh"].append(now)
    middleware._prune(now)
    assert set(middleware._hits) == {"fresh"}
