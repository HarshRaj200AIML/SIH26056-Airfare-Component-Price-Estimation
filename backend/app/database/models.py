"""SQLAlchemy models. Dialect-neutral types so the same schema runs on PostgreSQL and SQLite."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Integer, Numeric, SmallInteger, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base shared by the ORM and Alembic's autogenerate."""


class PredictionRecord(Base):
    """One served prediction. No personal data is stored — only the model inputs and outputs."""

    __tablename__ = "prediction_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False)
    airline: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_city: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_city: Mapped[str] = mapped_column(String(64), nullable=False)
    duration_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    stops: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    days_left: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cabin: Mapped[str] = mapped_column(String(16), nullable=False)
    predicted_fare: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lower_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    upper_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    latency_ms: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<PredictionRecord id={self.id} route={self.source_city}-{self.destination_city} "
            f"fare={self.predicted_fare}>"
        )
