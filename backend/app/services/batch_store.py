"""Bounded, in-process store for batch jobs.

Phase 18 deliberately keeps uploaded datasets out of the database: the file is user data that exists
only for the length of the session, and persisting it would create a retention problem with no
product benefit. Jobs live in this process, keyed by a random UUID, expire after a configured number
of minutes, and the oldest job is evicted once the concurrency cap is reached.

The consequences are documented rather than hidden: a restart clears every job, and with several
workers a job is only visible on the worker that received the upload.
"""

from __future__ import annotations

import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.app.core.config import Settings
from backend.app.core.exceptions import NotFoundError
from backend.app.core.logging import get_logger

log = get_logger("batch")


@dataclass
class BatchJob:
    job_id: str
    owner: str
    filename: str
    file_format: str
    size_bytes: int
    encoding: str | None
    sheet_name: str | None
    uploaded_at: datetime
    expires_at: datetime
    headers: list[str]
    rows: list[list[str]]
    blank_rows: int
    mapping_report: dict[str, Any]
    conversions: list[str]
    validation: list[dict[str, Any]]
    validation_summary: dict[str, Any]
    file_warnings: list[str] = field(default_factory=list)
    prediction: dict[str, Any] | None = None

    def is_expired(self, now: datetime | None = None) -> bool:
        return (now or datetime.now(timezone.utc)) >= self.expires_at


class BatchJobStore:
    """Thread-safe, size- and time-bounded job registry."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._jobs: OrderedDict[str, BatchJob] = OrderedDict()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ write
    def create(self, **kwargs: Any) -> BatchJob:
        now = datetime.now(timezone.utc)
        job = BatchJob(
            job_id=uuid.uuid4().hex,
            uploaded_at=now,
            expires_at=now + timedelta(minutes=self.settings.batch_retention_minutes),
            **kwargs,
        )
        with self._lock:
            self._sweep_locked(now)
            self._jobs[job.job_id] = job
            while len(self._jobs) > self.settings.batch_max_jobs:
                evicted, _ = self._jobs.popitem(last=False)
                log.info("batch_job_evicted job_id=%s reason=concurrency_cap", evicted[:8])
        log.info(
            "batch_job_created job_id=%s rows=%s format=%s",
            job.job_id[:8],
            len(job.rows),
            job.file_format,
        )
        return job

    def delete(self, job_id: str, owner: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.owner != owner:
                raise NotFoundError(
                    "That batch job does not exist, has expired, or belongs to another API key."
                )
            self._jobs.pop(job_id, None)
        log.info("batch_job_deleted job_id=%s", job_id[:8])

    # ------------------------------------------------------------------- read
    def get(self, job_id: str, owner: str) -> BatchJob:
        now = datetime.now(timezone.utc)
        with self._lock:
            self._sweep_locked(now)
            job = self._jobs.get(job_id)
            if job is None or job.owner != owner or job.is_expired(now):
                # One message for missing, foreign and expired: never confirm that an id exists.
                raise NotFoundError(
                    "That batch job does not exist, has expired, or belongs to another API key.",
                    {"retention_minutes": self.settings.batch_retention_minutes},
                )
            self._jobs.move_to_end(job_id)
            return job

    def count(self) -> int:
        with self._lock:
            return len(self._jobs)

    # ------------------------------------------------------------------ sweep
    def _sweep_locked(self, now: datetime) -> None:
        expired = [job_id for job_id, job in self._jobs.items() if job.is_expired(now)]
        for job_id in expired:
            self._jobs.pop(job_id, None)
        if expired:
            log.info("batch_jobs_expired count=%s", len(expired))
