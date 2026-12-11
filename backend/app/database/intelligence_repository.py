"""Repositories for the Phase 12–15 tables (Phase 9 schema, now actually read and written).

Same rules as ``repository.py``: SQLAlchemy expressions only (never string-built SQL), every read of
a user-scoped table filtered by ``owner_key``, and failures translated into the API's
``DatabaseUnavailableError`` so a broken database never leaks a driver message.

Nothing here mutates ``prediction_history``: the new capabilities write their own tables.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.exceptions import DatabaseUnavailableError
from backend.app.database.models import (
    BudgetPlan,
    EcoEstimate,
    FareAlert,
    FareAlertEvent,
    FareAlertNotification,
    FareAnomalyEvent,
    RouteAlternative,
)


def _money(value: float | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(round(float(value), 2))).quantize(Decimal("0.01"))


def _fail(action: str, exc: SQLAlchemyError) -> DatabaseUnavailableError:
    return DatabaseUnavailableError(
        f"The {action} could not be stored.", {"reason": type(exc).__name__}
    )


# --------------------------------------------------------------------------- Phase 12
class RouteRepository:
    def __init__(self, session: Session):
        self.session = session

    def record(
        self,
        *,
        request_id: str,
        payload: Any,
        candidates: Iterable[Any],
        feasibility: str,
    ) -> None:
        candidates = list(candidates)
        first = None
        try:
            for candidate in candidates:
                row = RouteAlternative(
                    request_id=request_id if first is None else f"{request_id}-{candidate.rank}",
                    origin=payload.source_city,
                    destination=payload.destination_city,
                    via_city=candidate.via_city,
                    # The Phase 9 check constraint knows 'direct' | 'connecting' |
                    # 'alternative_airport'; the API's finer label is 'theoretical_connecting',
                    # which persists as 'connecting' with data_quality='estimated'.
                    kind=(
                        "connecting"
                        if candidate.kind == "theoretical_connecting"
                        else candidate.kind
                    ),
                    stops=candidate.stops,
                    duration_hours=_money(candidate.duration_hours),
                    estimated_fare=_money(candidate.estimated_fare) or Decimal("0.00"),
                    lower_bound=_money(candidate.lower_bound),
                    upper_bound=_money(candidate.upper_bound),
                    rank=candidate.rank,
                    data_quality=candidate.data_quality,
                    created_at=datetime.now(UTC),
                )
                self.session.add(row)
                if first is None:
                    first = row
            self.session.flush()
            if payload.budget is None:
                # No budget was supplied, and ``budget_plans.total_budget`` is CHECK > 0: a plan row
                # would have to invent a number, so only the candidates are stored.
                return
            self.session.add(
                BudgetPlan(
                    # ``budget_plans.request_id`` is unique per table, so the route request id is
                    # reused here and linked through the foreign key below.
                    request_id=request_id,
                    origin=payload.source_city,
                    destination=payload.destination_city,
                    total_budget=_money(payload.budget) or Decimal("0.01"),
                    cabin=payload.cabin,
                    max_stops=1,
                    flexibility_days=0,
                    route_request_id=first.request_id if first is not None else None,
                    estimated_fare=_money(candidates[0].estimated_fare) if candidates else None,
                    within_budget=(
                        None
                        if payload.budget is None or not candidates
                        else candidates[0].estimated_fare <= payload.budget
                    ),
                    feasibility=feasibility,
                    created_at=datetime.now(UTC),
                )
            )
            self.session.flush()
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("route plan", exc) from exc


# --------------------------------------------------------------------------- Phase 13
class AnomalyRepository:
    def __init__(self, session: Session):
        self.session = session

    def record(self, *, request_id: str, detail: dict[str, Any]) -> FareAnomalyEvent:
        row = FareAnomalyEvent(
            request_id=request_id,
            airline=detail["airline"],
            source_city=detail["source_city"],
            destination_city=detail["destination_city"],
            cabin=detail["cabin"],
            stops=int(detail["stops"]),
            days_left=int(detail["days_left"]),
            duration_hours=_money(detail["duration_hours"]) or Decimal("0.00"),
            observed_fare=_money(detail["observed_fare"]) or Decimal("0.00"),
            expected_fare=_money(detail["expected_fare"]) or Decimal("0.00"),
            residual_pct=_money(detail.get("residual_pct")),
            score=Decimal(str(round(float(detail["score"]), 4))),
            classification=detail["classification"],
            method=detail["method"],
            reference_group=detail["reference_group"],
            reference_size=int(detail["reference_size"]),
            data_sufficiency=detail["data_sufficiency"],
            created_at=datetime.now(UTC),
        )
        try:
            self.session.add(row)
            self.session.flush()
            return row
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("anomaly record", exc) from exc

    def list(
        self,
        *,
        limit: int = 25,
        offset: int = 0,
        airline: str | None = None,
        source_city: str | None = None,
        destination_city: str | None = None,
        cabin: str | None = None,
        classification: str | None = None,
    ) -> tuple[list[FareAnomalyEvent], int]:
        query = select(FareAnomalyEvent)
        count = select(func.count()).select_from(FareAnomalyEvent)
        conditions = []
        if airline:
            conditions.append(FareAnomalyEvent.airline == airline)
        if source_city:
            conditions.append(FareAnomalyEvent.source_city == source_city)
        if destination_city:
            conditions.append(FareAnomalyEvent.destination_city == destination_city)
        if cabin:
            conditions.append(FareAnomalyEvent.cabin == cabin)
        if classification:
            conditions.append(FareAnomalyEvent.classification == classification)
        for condition in conditions:
            query = query.where(condition)
            count = count.where(condition)
        try:
            total = int(self.session.scalar(count) or 0)
            rows = self.session.scalars(
                query.order_by(
                    FareAnomalyEvent.created_at.desc(), FareAnomalyEvent.id.desc()
                ).limit(limit).offset(offset)
            ).all()
            return list(rows), total
        except SQLAlchemyError as exc:
            raise _fail("anomaly history", exc) from exc

    def summary(self) -> dict[str, Any]:
        try:
            total = int(
                self.session.scalar(select(func.count()).select_from(FareAnomalyEvent)) or 0
            )
            by_class = {
                classification: int(count)
                for classification, count in self.session.execute(
                    select(FareAnomalyEvent.classification, func.count()).group_by(
                        FareAnomalyEvent.classification
                    )
                ).all()
            }
            by_cabin = {
                cabin: int(count)
                for cabin, count in self.session.execute(
                    select(FareAnomalyEvent.cabin, func.count()).group_by(FareAnomalyEvent.cabin)
                ).all()
            }
            insufficient = int(
                self.session.scalar(
                    select(func.count())
                    .select_from(FareAnomalyEvent)
                    .where(FareAnomalyEvent.data_sufficiency == "insufficient")
                )
                or 0
            )
            return {
                "total_events": total,
                "by_classification": by_class,
                "by_cabin": by_cabin,
                "insufficient_evidence": insufficient,
            }
        except SQLAlchemyError as exc:
            raise _fail("anomaly summary", exc) from exc


# --------------------------------------------------------------------------- Phase 14
class AlertRepository:
    """Owner-scoped alert persistence. Every read filters on ``owner_key``."""

    def __init__(self, session: Session):
        self.session = session

    def create(self, *, owner_key: str, values: dict[str, Any]) -> FareAlert:
        row = FareAlert(owner_key=owner_key, created_at=datetime.now(UTC), **values)
        try:
            self.session.add(row)
            self.session.flush()
            return row
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("alert", exc) from exc

    def get(self, owner_key: str, alert_id: str) -> FareAlert | None:
        try:
            return self.session.scalars(
                select(FareAlert).where(
                    FareAlert.alert_id == alert_id, FareAlert.owner_key == owner_key
                )
            ).first()
        except SQLAlchemyError as exc:
            raise _fail("alert", exc) from exc

    def list(
        self, owner_key: str, *, status: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[FareAlert], int]:
        query = select(FareAlert).where(FareAlert.owner_key == owner_key)
        count = (
            select(func.count()).select_from(FareAlert).where(FareAlert.owner_key == owner_key)
        )
        if status:
            query = query.where(FareAlert.status == status)
            count = count.where(FareAlert.status == status)
        try:
            total = int(self.session.scalar(count) or 0)
            rows = self.session.scalars(
                query.order_by(FareAlert.created_at.desc()).limit(limit).offset(offset)
            ).all()
            return list(rows), total
        except SQLAlchemyError as exc:
            raise _fail("alert list", exc) from exc

    def save(self, row: FareAlert) -> FareAlert:
        try:
            self.session.add(row)
            self.session.flush()
            return row
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("alert update", exc) from exc

    def delete(self, row: FareAlert) -> None:
        """Delete the alert and its children explicitly.

        SQLite ships with ``PRAGMA foreign_keys=OFF`` by default, so ``ON DELETE CASCADE`` alone
        would leave orphaned events and notifications behind on the development database and in the
        test suite. Deleting children first is correct on both dialects and needs no pragma.
        """
        try:
            for notification in self.session.scalars(
                select(FareAlertNotification).where(
                    FareAlertNotification.alert_id == row.alert_id
                )
            ).all():
                self.session.delete(notification)
            for event in self.session.scalars(
                select(FareAlertEvent).where(FareAlertEvent.alert_id == row.alert_id)
            ).all():
                self.session.delete(event)
            self.session.flush()
            self.session.delete(row)
            self.session.flush()
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("alert deletion", exc) from exc

    def record_event(
        self, *, alert_id: str, dedup_key: str, values: dict[str, Any]
    ) -> FareAlertEvent | None:
        """Insert the evaluation row, or return ``None`` when that dedup key already exists."""
        try:
            existing = self.session.scalars(
                select(FareAlertEvent).where(
                    FareAlertEvent.alert_id == alert_id,
                    FareAlertEvent.dedup_key == dedup_key,
                )
            ).first()
            if existing is not None:
                return None
            row = FareAlertEvent(
                alert_id=alert_id,
                dedup_key=dedup_key,
                created_at=datetime.now(UTC),
                **values,
            )
            self.session.add(row)
            self.session.flush()
            return row
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("alert event", exc) from exc

    def events(
        self, alert_id: str, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[FareAlertEvent], int]:
        try:
            total = int(
                self.session.scalar(
                    select(func.count())
                    .select_from(FareAlertEvent)
                    .where(FareAlertEvent.alert_id == alert_id)
                )
                or 0
            )
            rows = self.session.scalars(
                select(FareAlertEvent)
                .where(FareAlertEvent.alert_id == alert_id)
                .order_by(FareAlertEvent.created_at.desc(), FareAlertEvent.id.desc())
                .limit(limit)
                .offset(offset)
            ).all()
            return list(rows), total
        except SQLAlchemyError as exc:
            raise _fail("alert events", exc) from exc

    def due(self, *, max_rows: int, now: datetime | None = None) -> list[FareAlert]:
        """Active alerts whose cooldown window has elapsed or which have never been checked."""
        now = now or datetime.now(UTC)
        try:
            rows = self.session.scalars(
                select(FareAlert)
                .where(FareAlert.status == "active")
                .order_by(FareAlert.last_checked_at.asc().nulls_first(), FareAlert.id.asc())
                .limit(max_rows)
            ).all()
            due_rows = []
            for row in rows:
                cooldown = timedelta(minutes=row.cooldown_minutes or 360)
                last = row.last_checked_at
                # SQLite returns naive datetimes even for DateTime(timezone=True) columns.
                if last is not None and last.tzinfo is None:
                    last = last.replace(tzinfo=UTC)
                if last is None or (now - last) >= cooldown:
                    due_rows.append(row)
            return due_rows
        except SQLAlchemyError as exc:
            raise _fail("due alerts", exc) from exc


class NotificationRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, *, values: dict[str, Any]) -> FareAlertNotification | None:
        """Insert, or ``None`` when this delivery already exists (unique dedup key)."""
        try:
            existing = self.session.scalars(
                select(FareAlertNotification).where(
                    FareAlertNotification.dedup_key == values["dedup_key"]
                )
            ).first()
            if existing is not None:
                return None
            row = FareAlertNotification(created_at=datetime.now(UTC), **values)
            self.session.add(row)
            self.session.flush()
            return row
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("notification", exc) from exc

    def list(
        self, owner_key: str, *, limit: int = 50, offset: int = 0, alert_id: str | None = None
    ) -> tuple[list[FareAlertNotification], int]:
        query = select(FareAlertNotification).where(FareAlertNotification.owner_key == owner_key)
        count = (
            select(func.count())
            .select_from(FareAlertNotification)
            .where(FareAlertNotification.owner_key == owner_key)
        )
        if alert_id:
            query = query.where(FareAlertNotification.alert_id == alert_id)
            count = count.where(FareAlertNotification.alert_id == alert_id)
        try:
            total = int(self.session.scalar(count) or 0)
            rows = self.session.scalars(
                query.order_by(
                    FareAlertNotification.created_at.desc(), FareAlertNotification.id.desc()
                )
                .limit(limit)
                .offset(offset)
            ).all()
            return list(rows), total
        except SQLAlchemyError as exc:
            raise _fail("notifications", exc) from exc


# --------------------------------------------------------------------------- Phase 15
class EcoRepository:
    def __init__(self, session: Session):
        self.session = session

    def record(self, *, values: dict[str, Any]) -> EcoEstimate:
        row = EcoEstimate(created_at=datetime.now(UTC), **values)
        try:
            self.session.add(row)
            self.session.flush()
            return row
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("emissions estimate", exc) from exc
