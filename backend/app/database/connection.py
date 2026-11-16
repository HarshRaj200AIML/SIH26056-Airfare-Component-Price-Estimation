"""Engine/session management and a cheap connectivity probe.

The database is treated as an *optional dependency at request time* (a write failure must not deny a
prediction) but a *required dependency at readiness time* (when persistence is enabled).
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings
from backend.app.core.logging import get_logger

log = get_logger("database")


class Database:
    """Owns one engine and hands out short-lived sessions."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.url = settings.database_url
        self._engine: Engine | None = None
        self._session_factory: sessionmaker[Session] | None = None

    # ------------------------------------------------------------------ engine
    @property
    def engine(self) -> Engine:
        if self._engine is None:
            kwargs: dict[str, Any] = {
                "echo": self.settings.db_echo,
                "future": True,
                "pool_pre_ping": self.settings.db_pool_pre_ping,
            }
            if self.url.startswith("sqlite"):
                kwargs["connect_args"] = {"check_same_thread": False}
            else:
                kwargs["connect_args"] = {
                    "connect_timeout": self.settings.db_connect_timeout,
                    "application_name": "airfare-api",
                }
                kwargs["pool_size"] = 5
                kwargs["max_overflow"] = 5
                kwargs["pool_recycle"] = 1800
                kwargs["pool_timeout"] = 5
            self._engine = create_engine(self.url, **kwargs)
            log.info("database_engine_created dialect=%s", self._engine.dialect.name)
        return self._engine

    @property
    def session_factory(self) -> sessionmaker[Session]:
        if self._session_factory is None:
            self._session_factory = sessionmaker(
                bind=self.engine, autoflush=False, expire_on_commit=False
            )
        return self._session_factory

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # ------------------------------------------------------------------ health
    def check(self) -> dict[str, Any]:
        """SELECT 1 with timing; never raises."""
        started = time.perf_counter()
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return {
                "status": "ok",
                "dialect": self.engine.dialect.name,
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            }
        except SQLAlchemyError as exc:
            log.warning("database_check_failed error=%s", type(exc).__name__)
            return {
                "status": "unavailable",
                "dialect": self._dialect_name(),
                "error": type(exc).__name__,
            }
        except Exception as exc:
            log.warning("database_check_failed_unexpected error=%s", type(exc).__name__)
            return {
                "status": "unavailable",
                "dialect": self._dialect_name(),
                "error": type(exc).__name__,
            }

    def _dialect_name(self) -> str:
        try:
            return self.engine.dialect.name
        except Exception:
            return "unknown"

    def dispose(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            log.info("database_engine_disposed")
        self._engine = None
        self._session_factory = None
