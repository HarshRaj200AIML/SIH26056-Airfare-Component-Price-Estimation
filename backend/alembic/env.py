"""Alembic environment.

The URL resolution order is: ``ALEMBIC_DATABASE_URL`` (used by tests) → ``sqlalchemy.url`` set
programmatically → the application ``Settings`` (``DATABASE_URL``). No credentials live in this file.
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool, text

# make the repository root importable when alembic runs from backend/
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.database.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _resolve_url() -> str:
    env_url = os.environ.get("ALEMBIC_DATABASE_URL")
    if env_url:
        return env_url
    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        return configured
    from backend.app.core.config import get_settings

    return get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(
        url=_resolve_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _resolve_url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)

    with connectable.connect() as connection:
        # Advisory lock keeps concurrent deploys from racing (PostgreSQL only).
        #
        # The lock statement starts an implicit SQLAlchemy 2.x transaction. If it is left open,
        # Alembic assumes the *caller* owns the transaction and never commits, so every migration
        # would be rolled back when the connection closes (verified: no table, no alembic_version).
        # The lock is session-scoped, so ending the transaction here keeps it while handing a clean
        # transaction boundary to Alembic.
        locked = connection.dialect.name == "postgresql"
        if locked:
            connection.execute(text("SELECT pg_advisory_lock(92026056)"))
            connection.commit()
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
        if locked:
            connection.execute(text("SELECT pg_advisory_unlock(92026056)"))
            connection.commit()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
