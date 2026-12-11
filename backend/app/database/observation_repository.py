"""Persistence for Phase 23 fare observations and ingestion jobs.

Same conventions as the other repositories: SQLAlchemy expressions only, ownership filtered on
``owner_key`` for jobs, and driver errors translated into ``DatabaseUnavailableError`` so no driver
message is ever returned to a client.

``insert_many`` uses a per-row SAVEPOINT. That is what makes the unique ``dedup_fingerprint``
effective under a race: one colliding row rolls back alone and is counted as a duplicate instead of
aborting the whole import.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.exceptions import DatabaseUnavailableError
from backend.app.database.models import FareObservation, IngestionJob, IngestionRowIssue


def _fail(action: str, exc: SQLAlchemyError) -> DatabaseUnavailableError:
    return DatabaseUnavailableError(
        f"The {action} could not be completed.", {"reason": type(exc).__name__}
    )


def _money(value: Decimal | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(value).quantize(Decimal("0.01"))


class IngestionRepository:
    """Job records and their row-level reports."""

    def __init__(self, session: Session):
        self.session = session

    # ------------------------------------------------------------------- jobs
    def create_job(self, values: dict[str, Any]) -> IngestionJob:
        job = IngestionJob(created_at=datetime.now(UTC), **values)
        try:
            self.session.add(job)
            self.session.flush()
            return job
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("ingestion job", exc) from exc

    def save(self, job: IngestionJob) -> IngestionJob:
        try:
            self.session.add(job)
            self.session.flush()
            return job
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("ingestion job", exc) from exc

    def get_job(self, owner_key: str, job_id: str) -> IngestionJob | None:
        try:
            return self.session.scalars(
                select(IngestionJob).where(
                    IngestionJob.job_id == job_id, IngestionJob.owner_key == owner_key
                )
            ).first()
        except SQLAlchemyError as exc:
            raise _fail("ingestion job", exc) from exc

    def list_jobs(
        self, owner_key: str, *, limit: int = 25, offset: int = 0
    ) -> tuple[list[IngestionJob], int]:
        try:
            total = int(
                self.session.scalar(
                    select(func.count())
                    .select_from(IngestionJob)
                    .where(IngestionJob.owner_key == owner_key)
                )
                or 0
            )
            rows = self.session.scalars(
                select(IngestionJob)
                .where(IngestionJob.owner_key == owner_key)
                .order_by(IngestionJob.created_at.desc(), IngestionJob.id.desc())
                .limit(limit)
                .offset(offset)
            ).all()
            return list(rows), total
        except SQLAlchemyError as exc:
            raise _fail("ingestion history", exc) from exc

    # ----------------------------------------------------------------- issues
    def add_issues(self, job_id: str, entries: Iterable[dict[str, Any]]) -> None:
        try:
            for entry in entries:
                self.session.add(
                    IngestionRowIssue(job_id=job_id, created_at=datetime.now(UTC), **entry)
                )
            self.session.flush()
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise _fail("ingestion report", exc) from exc

    def issues(
        self, job_id: str, *, limit: int = 200, offset: int = 0, severity: str | None = None
    ) -> tuple[list[IngestionRowIssue], int]:
        query = select(IngestionRowIssue).where(IngestionRowIssue.job_id == job_id)
        count = (
            select(func.count())
            .select_from(IngestionRowIssue)
            .where(IngestionRowIssue.job_id == job_id)
        )
        if severity:
            query = query.where(IngestionRowIssue.severity == severity)
            count = count.where(IngestionRowIssue.severity == severity)
        try:
            total = int(self.session.scalar(count) or 0)
            rows = self.session.scalars(
                query.order_by(
                    IngestionRowIssue.row_number.asc(), IngestionRowIssue.id.asc()
                ).limit(limit).offset(offset)
            ).all()
            return list(rows), total
        except SQLAlchemyError as exc:
            raise _fail("ingestion report", exc) from exc

    def issue_code_counts(self, job_ids: Sequence[str]) -> dict[str, dict[str, int]]:
        """Codes per job, for the data-quality summary. Bounded by the caller's job window."""
        if not job_ids:
            return {}
        try:
            rows = self.session.execute(
                select(
                    IngestionRowIssue.job_id,
                    IngestionRowIssue.code,
                    IngestionRowIssue.severity,
                    func.count(),
                )
                .where(IngestionRowIssue.job_id.in_(list(job_ids)))
                .group_by(IngestionRowIssue.job_id, IngestionRowIssue.code, IngestionRowIssue.severity)
            ).all()
        except SQLAlchemyError as exc:
            raise _fail("ingestion summary", exc) from exc
        summary: dict[str, dict[str, int]] = {}
        for job_id, code, severity, count in rows:
            bucket = summary.setdefault(job_id, {})
            key = code if severity == "rejected" else f"{code}:warning"
            bucket[key] = bucket.get(key, 0) + int(count)
        return summary


class ObservationRepository:
    """Reads and writes of the observation table itself."""

    def __init__(self, session: Session):
        self.session = session

    # ------------------------------------------------------------------ writes
    def existing_fingerprints(self, fingerprints: Sequence[str], *, chunk: int = 400) -> set[str]:
        found: set[str] = set()
        unique = list(dict.fromkeys(fingerprints))
        try:
            for start in range(0, len(unique), chunk):
                window = unique[start : start + chunk]
                if not window:
                    continue
                found.update(
                    self.session.scalars(
                        select(FareObservation.dedup_fingerprint).where(
                            FareObservation.dedup_fingerprint.in_(window)
                        )
                    ).all()
                )
            return found
        except SQLAlchemyError as exc:
            raise _fail("duplicate check", exc) from exc

    def insert_many(self, rows: Iterable[dict[str, Any]]) -> tuple[int, int]:
        """Insert rows, returning ``(inserted, duplicates)``. One savepoint per row."""
        inserted = 0
        duplicates = 0
        for values in rows:
            row = FareObservation(created_at=datetime.now(UTC), **values)
            try:
                with self.session.begin_nested():
                    self.session.add(row)
                inserted += 1
            except IntegrityError:
                duplicates += 1
            except SQLAlchemyError as exc:
                raise _fail("observation import", exc) from exc
        try:
            self.session.flush()
        except SQLAlchemyError as exc:
            raise _fail("observation import", exc) from exc
        return inserted, duplicates

    # ------------------------------------------------------------------- reads
    def search(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        origin: str | None = None,
        destination: str | None = None,
        airline: str | None = None,
        cabin_class: str | None = None,
        provider: str | None = None,
        quality_status: str | None = None,
        observed_from: datetime | None = None,
        observed_to: datetime | None = None,
        min_fare: float | None = None,
        max_fare: float | None = None,
        job_id: str | None = None,
    ) -> tuple[list[FareObservation], int]:
        conditions = []
        if origin:
            conditions.append(FareObservation.origin == origin)
        if destination:
            conditions.append(FareObservation.destination == destination)
        if airline:
            conditions.append(FareObservation.airline == airline)
        if cabin_class:
            conditions.append(FareObservation.cabin_class == cabin_class)
        if provider:
            conditions.append(FareObservation.source_provider == provider)
        if quality_status:
            conditions.append(FareObservation.data_quality_status == quality_status)
        if observed_from:
            conditions.append(FareObservation.observation_timestamp_utc >= observed_from)
        if observed_to:
            conditions.append(FareObservation.observation_timestamp_utc <= observed_to)
        if min_fare is not None:
            conditions.append(FareObservation.observed_fare >= _money(Decimal(str(min_fare))))
        if max_fare is not None:
            conditions.append(FareObservation.observed_fare <= _money(Decimal(str(max_fare))))
        if job_id:
            conditions.append(FareObservation.ingestion_job_id == job_id)

        query = select(FareObservation)
        count = select(func.count()).select_from(FareObservation)
        for condition in conditions:
            query = query.where(condition)
            count = count.where(condition)
        try:
            total = int(self.session.scalar(count) or 0)
            rows = self.session.scalars(
                query.order_by(
                    FareObservation.observation_timestamp_utc.desc(), FareObservation.id.desc()
                )
                .limit(limit)
                .offset(offset)
            ).all()
            return list(rows), total
        except SQLAlchemyError as exc:
            raise _fail("observation search", exc) from exc

    def fare_history(
        self, *, origin: str, destination: str, cabin_class: str | None, limit: int = 200
    ) -> list[FareObservation]:
        query = select(FareObservation).where(
            and_(
                FareObservation.origin == origin,
                FareObservation.destination == destination,
            )
        )
        if cabin_class:
            query = query.where(FareObservation.cabin_class == cabin_class)
        try:
            rows = self.session.scalars(
                query.order_by(
                    FareObservation.observation_timestamp_utc.asc(), FareObservation.id.asc()
                ).limit(limit)
            ).all()
            return list(rows)
        except SQLAlchemyError as exc:
            raise _fail("fare history", exc) from exc

    def quality_summary(self) -> dict[str, Any]:
        try:
            total = int(
                self.session.scalar(select(func.count()).select_from(FareObservation)) or 0
            )
            by_status = {
                status: int(count)
                for status, count in self.session.execute(
                    select(FareObservation.data_quality_status, func.count()).group_by(
                        FareObservation.data_quality_status
                    )
                ).all()
            }
            by_provider = {
                provider: int(count)
                for provider, count in self.session.execute(
                    select(FareObservation.source_provider, func.count()).group_by(
                        FareObservation.source_provider
                    )
                ).all()
            }
            by_cabin = {
                cabin: int(count)
                for cabin, count in self.session.execute(
                    select(FareObservation.cabin_class, func.count()).group_by(
                        FareObservation.cabin_class
                    )
                ).all()
            }
            routes = int(
                self.session.scalar(
                    select(func.count()).select_from(
                        select(FareObservation.origin, FareObservation.destination)
                        .distinct()
                        .subquery()
                    )
                )
                or 0
            )
            airlines = int(
                self.session.scalar(
                    select(func.count(func.distinct(FareObservation.airline)))
                )
                or 0
            )
            latest = self.session.scalar(select(func.max(FareObservation.observation_timestamp_utc)))
            earliest = self.session.scalar(select(func.min(FareObservation.observation_timestamp_utc)))
            return {
                "total_observations": total,
                "by_status": by_status,
                "by_provider": by_provider,
                "by_cabin": by_cabin,
                "route_count": routes,
                "airline_count": airlines,
                "latest_observed_at": latest,
                "earliest_observed_at": earliest,
            }
        except SQLAlchemyError as exc:
            raise _fail("data-quality summary", exc) from exc
