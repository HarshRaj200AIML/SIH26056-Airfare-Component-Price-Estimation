"""Test fixtures: real app instances with a real (SQLite) database and real migrations.

Why SQLite: no PostgreSQL server exists in this sandbox. The schema, ORM and Alembic migration are
dialect-neutral, and the migration is executed here for real, so the SQL path is exercised — the
PostgreSQL-specific behaviour (server, pooling, advisory lock) is documented as unverified.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"

VALID_PAYLOAD = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
}


def run_migrations(database_url: str) -> None:
    """Execute `alembic upgrade head` against the given URL (same code path as deployment)."""
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    try:
        command.upgrade(cfg, "head")
    finally:
        os.environ.pop("ALEMBIC_DATABASE_URL", None)


def make_settings(tmp_path: Path, **overrides) -> Settings:
    url = f"sqlite:///{tmp_path / 'airfare_test.db'}"
    base = {
        "database_url": url,
        "persistence_enabled": True,
        "rate_limit_per_minute": 0,  # disabled unless a test opts in
        "log_level": "WARNING",
        "api_key": None,
    }
    base.update(overrides)
    return Settings(**base)


@pytest.fixture(scope="session")
def db_settings(tmp_path_factory) -> Settings:
    tmp_path = tmp_path_factory.mktemp("db")
    settings = make_settings(tmp_path)
    run_migrations(settings.database_url)
    return settings


@pytest.fixture(scope="session")
def client(db_settings) -> TestClient:
    app = create_app(db_settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def payload() -> dict:
    return dict(VALID_PAYLOAD)


@pytest.fixture
def isolated_client(tmp_path):
    """A fresh app + database per test, for cases that must not share state."""
    settings = make_settings(tmp_path)
    run_migrations(settings.database_url)
    with TestClient(create_app(settings)) as test_client:
        yield test_client, settings


@pytest.fixture
def no_db_client(tmp_path):
    """Persistence enabled but the database is unreachable (port 1 refuses instantly)."""
    settings = make_settings(
        tmp_path,
        database_url="postgresql+psycopg2://nobody:nobody@127.0.0.1:1/airfare",
        db_connect_timeout=1,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client, settings


@pytest.fixture
def no_model_client(tmp_path):
    """Model directory that does not exist: the API must start degraded, not crash."""
    settings = make_settings(
        tmp_path, model_dir=tmp_path / "missing-model", persistence_enabled=False
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client, settings


@pytest.fixture
def rate_limited_client(tmp_path):
    settings = make_settings(tmp_path, rate_limit_per_minute=2)
    with TestClient(create_app(settings)) as test_client:
        yield test_client
