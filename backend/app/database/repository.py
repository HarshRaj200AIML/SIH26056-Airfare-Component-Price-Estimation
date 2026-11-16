"""Repository layer — the only place that issues queries, always parameterised through the ORM."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.exceptions import DatabaseUnavailableError
from backend.app.database.models import PredictionRecord


def _decimal(value: float | None, places: str = "0.01") -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(round(value, 2))).quantize(Decimal(places))


class PredictionRepository:
    """Persistence for served predictions."""

    def __init__(self, session: Session):
        self.session = session

    # ------------------------------------------------------------------ writes
    def create(
        self,
        *,
        request_id: str,
        inputs: dict[str, Any],
        prediction: dict[str, Any],
        model_version: str,
        latency_ms: float,
    ) -> PredictionRecord:
        record = PredictionRecord(
            request_id=request_id,
            airline=inputs["airline"],
            source_city=inputs["source_city"],
            destination_city=inputs["destination_city"],
            duration_hours=Decimal(str(round(float(inputs["duration"]), 2))),
            stops=int(inputs["stops"]),
            days_left=int(inputs["days_left"]),
            cabin=inputs["cabin"],
            predicted_fare=_decimal(prediction["estimated_fare"]) or Decimal("0.00"),
            lower_bound=_decimal(prediction.get("lower_bound")),
            upper_bound=_decimal(prediction.get("upper_bound")),
            model_version=model_version,
            latency_ms=Decimal(str(round(latency_ms, 3))),
            created_at=datetime.now(UTC),
        )
        try:
            self.session.add(record)
            self.session.flush()
            return record
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise DatabaseUnavailableError(
                "The prediction could not be saved to history.", {"reason": type(exc).__name__}
            ) from exc

    # ------------------------------------------------------------------- reads
    def get(self, record_id: int) -> PredictionRecord | None:
        try:
            return self.session.get(PredictionRecord, record_id)
        except SQLAlchemyError as exc:
            raise DatabaseUnavailableError(details={"reason": type(exc).__name__}) from exc

    def list(self, limit: int = 50, offset: int = 0) -> tuple[list[PredictionRecord], int]:
        try:
            total = int(
                self.session.scalar(select(func.count()).select_from(PredictionRecord)) or 0
            )
            rows = self.session.scalars(
                select(PredictionRecord)
                .order_by(PredictionRecord.created_at.desc(), PredictionRecord.id.desc())
                .limit(limit)
                .offset(offset)
            ).all()
            return list(rows), total
        except SQLAlchemyError as exc:
            raise DatabaseUnavailableError(details={"reason": type(exc).__name__}) from exc
