"""The Phase 23 data-quality engine.

Every rule below either **rejects** a row (it cannot be stored honestly) or **warns** about it (it is
stored with a flag). Outliers are only ever warnings: this system has no evidence that an unusual
fare is wrong, so it never deletes one.

Rules are evaluated per row in a fixed order and every triggered rule is reported, so a caller sees
all the problems in a row rather than one at a time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from backend.app.core.config import Settings
from backend.app.services.ingestion.normalization import (
    REQUIRED_FIELDS,
    SUPPORTED_CURRENCIES,
    Candidate,
    issue,
)

ACCEPTED = "accepted"
WARNING = "warning"
REJECTED = "rejected"
DUPLICATE = "duplicate"

#: Fare above this is flagged for review; it is never dropped.
SUSPICIOUS_FARE_INR = Decimal("300000")
MAX_LEG_DURATION_HOURS = Decimal("18")
MAX_PLAUSIBLE_DAYS_AHEAD = 400

REQUIRED_LABELS: dict[str, str] = {
    "origin": "origin",
    "destination": "destination",
    "airline": "airline",
    "cabin_class": "cabin class",
    "observed_fare": "observed fare",
    "currency": "currency",
    "observation_timestamp_utc": "observation timestamp",
}


@dataclass
class QualityResult:
    status: str
    issues: list[dict[str, Any]] = field(default_factory=list)

    @property
    def rejected(self) -> bool:
        return self.status in {REJECTED, DUPLICATE}

    @property
    def warnings(self) -> list[dict[str, Any]]:
        return [entry for entry in self.issues if entry["severity"] == "warning"]

    @property
    def rejections(self) -> list[dict[str, Any]]:
        return [entry for entry in self.issues if entry["severity"] == "rejected"]


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    size = len(ordered)
    if size == 0:
        return 0.0
    middle = size // 2
    if size % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


class QualityEngine:
    """Assess a whole batch at once.

    Batch context is required for the two rules that are relational rather than per-row: duplicate
    detection needs the other rows, and outlier detection needs the batch's own distribution. A
    single row cannot be judged an outlier on its own, so with too small a group the check is simply
    skipped and the response says the evidence was insufficient.
    """

    def __init__(self, settings: Settings, catalogue: dict[str, set[str]] | None):
        self.settings = settings
        # ``None`` means the model catalogue could not be read. Coverage checks are then skipped and
        # reported as unavailable, instead of flagging every airline and city as unsupported.
        self.catalogue = catalogue

    # ------------------------------------------------------------------ helpers
    def _group_stats(self, candidates: list[Candidate]) -> dict[tuple[str, str, str], list[float]]:
        groups: dict[tuple[str, str, str], list[float]] = {}
        for candidate in candidates:
            if candidate.observed_fare is None or candidate.observed_fare <= 0:
                continue
            key = (candidate.origin, candidate.destination, candidate.cabin_class)
            groups.setdefault(key, []).append(float(candidate.observed_fare))
        return groups

    def _reference_conflicts(self, candidates: list[Candidate]) -> set[int]:
        """Rows whose provider reference appears again with a different fare."""
        seen: dict[str, tuple[str, int]] = {}
        conflicts: set[int] = set()
        for index, candidate in enumerate(candidates):
            if not candidate.source_reference or candidate.observed_fare is None:
                continue
            key = f"{candidate.source_provider}::{candidate.source_reference}"
            fare = f"{candidate.observed_fare:.2f}"
            if key in seen and seen[key][0] != fare:
                conflicts.add(index)
                conflicts.add(seen[key][1])
            else:
                seen.setdefault(key, (fare, index))
        return conflicts

    # ------------------------------------------------------------------- assess
    def assess_batch(
        self,
        candidates: list[Candidate],
        *,
        known_fingerprints: set[str],
        now: datetime | None = None,
    ) -> list[QualityResult]:
        now = now or datetime.now(UTC)
        groups = self._group_stats(candidates)
        conflicts = self._reference_conflicts(candidates)
        seen_in_batch: set[str] = set()
        results: list[QualityResult] = []

        for index, candidate in enumerate(candidates):
            issues = list(candidate.issues)
            fingerprint = candidate.fingerprint()
            # The first occurrence in a batch is the observation; a later identical row is a
            # duplicate of it, whether or not the database already holds one.
            duplicate = fingerprint in known_fingerprints or fingerprint in seen_in_batch
            seen_in_batch.add(fingerprint)

            for field_name in sorted(REQUIRED_FIELDS):
                value = getattr(candidate, field_name)
                if value in (None, "") or (
                    field_name == "observed_fare" and candidate.observed_fare is None
                ):
                    issues.append(
                        issue(
                            "rejected",
                            "MISSING_REQUIRED_FIELD",
                            f"{REQUIRED_LABELS.get(field_name, field_name)} is required.",
                            field_name,
                        )
                    )

            if duplicate:
                issues.append(
                    issue(
                        "rejected",
                        "DUPLICATE_OBSERVATION",
                        "This observation already exists (same provider, itinerary, fare, "
                        "timestamps and reference), so it was not stored twice.",
                        None,
                    )
                )

            currency = candidate.currency
            if currency and (
                len(currency) != 3 or not currency.isalpha() or currency not in SUPPORTED_CURRENCIES
            ):
                issues.append(
                    issue(
                        "rejected",
                        "INVALID_CURRENCY",
                        f"currency={currency!r} is not a supported ISO-4217 code "
                        f"({', '.join(sorted(SUPPORTED_CURRENCIES))}).",
                        "currency",
                    )
                )

            if candidate.observed_fare is not None and candidate.observed_fare <= 0:
                issues.append(
                    issue(
                        "rejected",
                        "NON_POSITIVE_FARE",
                        "observed_fare must be greater than zero.",
                        "observed_fare",
                    )
                )

            if candidate.cabin_class and candidate.cabin_class not in {"Economy", "Business"}:
                issues.append(
                    issue(
                        "rejected",
                        "INVALID_CABIN",
                        f"cabin_class={candidate.cabin_class!r} is not one of Economy, Business.",
                        "cabin_class",
                    )
                )

            if (
                self.catalogue is not None
                and candidate.airline
                and candidate.airline not in self.catalogue["airlines"]
            ):
                issues.append(
                    issue(
                        "warning",
                        "UNSUPPORTED_AIRLINE",
                        f"airline={candidate.airline!r} is not in the model's training catalogue. "
                        "The observation is stored but is outside the model's coverage.",
                        "airline",
                    )
                )

            for endpoint, value in (
                ("origin", candidate.origin),
                ("destination", candidate.destination),
            ):
                if self.catalogue is not None and value and value not in self.catalogue["cities"]:
                    issues.append(
                        issue(
                            "warning",
                            "UNSUPPORTED_ROUTE_VALUES",
                            f"{endpoint}={value!r} is not in the model's supported city catalogue.",
                            endpoint,
                        )
                    )
            if candidate.origin and candidate.origin == candidate.destination:
                issues.append(
                    issue(
                        "rejected",
                        "IMPOSSIBLE_ROUTE",
                        "origin and destination are the same city.",
                        "destination",
                    )
                )

            observed = candidate.observation_timestamp_utc
            if observed is not None:
                tolerance = timedelta(hours=self.settings.ingestion_future_tolerance_hours)
                if observed > now + tolerance:
                    issues.append(
                        issue(
                            "rejected",
                            "FUTURE_OBSERVATION",
                            "observation_timestamp_utc is in the future, which cannot be an observed "
                            "fare.",
                            "observation_timestamp_utc",
                        )
                    )
                if candidate.departure_datetime_utc is not None:
                    departure = candidate.departure_datetime_utc
                    if departure <= observed:
                        issues.append(
                            issue(
                                "rejected",
                                "IMPOSSIBLE_ORDERING",
                                "departure_datetime_utc is not after observation_timestamp_utc: a "
                                "flight cannot depart before its fare was observed.",
                                "departure_datetime_utc",
                            )
                        )
                    elif departure - observed > timedelta(days=MAX_PLAUSIBLE_DAYS_AHEAD):
                        issues.append(
                            issue(
                                "warning",
                                "SUSPICIOUS_PROVIDER_RECORD",
                                "departure_datetime_utc is more than 400 days after the observation.",
                                "departure_datetime_utc",
                            )
                        )
                if candidate.booking_datetime_utc is not None:
                    booking = candidate.booking_datetime_utc
                    if booking < observed:
                        issues.append(
                            issue(
                                "rejected",
                                "IMPOSSIBLE_ORDERING",
                                "booking_datetime_utc is before observation_timestamp_utc: a booking "
                                "cannot precede the fare it was made at.",
                                "booking_datetime_utc",
                            )
                        )
                    if (
                        candidate.departure_datetime_utc is not None
                        and booking >= candidate.departure_datetime_utc
                    ):
                        issues.append(
                            issue(
                                "rejected",
                                "IMPOSSIBLE_ORDERING",
                                "booking_datetime_utc is not before departure_datetime_utc.",
                                "booking_datetime_utc",
                            )
                        )
                if candidate.collection_timestamp_utc < observed:
                    issues.append(
                        issue(
                            "warning",
                            "COLLECTION_BEFORE_OBSERVATION",
                            "collection_timestamp_utc is earlier than observation_timestamp_utc; "
                            "check the provider's clock.",
                            "collection_timestamp_utc",
                        )
                    )

            if candidate.flight_duration_hours is not None:
                duration = candidate.flight_duration_hours
                if duration <= 0:
                    issues.append(
                        issue(
                            "warning",
                            "INVALID_DURATION",
                            "flight_duration_hours must be positive; the value was kept for audit "
                            "and is not usable as a duration.",
                            "flight_duration_hours",
                        )
                    )
                elif duration > MAX_LEG_DURATION_HOURS:
                    issues.append(
                        issue(
                            "warning",
                            "SUSPICIOUS_PROVIDER_RECORD",
                            "flight_duration_hours is longer than 18 hours for one itinerary.",
                            "flight_duration_hours",
                        )
                    )
            if candidate.stops is not None and candidate.stops > 3:
                issues.append(
                    issue(
                        "warning",
                        "SUSPICIOUS_PROVIDER_RECORD",
                        "stops is greater than 3.",
                        "stops",
                    )
                )

            if index in conflicts:
                issues.append(
                    issue(
                        "warning",
                        "SUSPICIOUS_PROVIDER_RECORD",
                        "The same provider reference appears with a different fare in this file.",
                        "source_reference",
                    )
                )

            if (
                candidate.observed_fare is not None
                and candidate.observed_fare > 0
                and candidate.currency == "INR"
                and candidate.observed_fare > SUSPICIOUS_FARE_INR
            ):
                issues.append(
                    issue(
                        "warning",
                        "OUTLIER_FARE",
                        f"observed_fare exceeds ₹{SUSPICIOUS_FARE_INR:,.0f}; review before using it.",
                        "observed_fare",
                    )
                )

            outlier = self._outlier_candidate(candidate, groups)
            if outlier is not None:
                issues.append(outlier)

            if any(entry["severity"] == "rejected" for entry in issues):
                status = DUPLICATE if duplicate else REJECTED
            elif any(entry["severity"] == "warning" for entry in issues):
                status = WARNING
            else:
                status = ACCEPTED
            results.append(QualityResult(status=status, issues=issues))

        return results

    def _outlier_candidate(
        self,
        candidate: Candidate,
        groups: dict[tuple[str, str, str], list[float]],
    ) -> dict[str, Any] | None:
        if candidate.observed_fare is None or candidate.observed_fare <= 0:
            return None
        key = (candidate.origin, candidate.destination, candidate.cabin_class)
        values = groups.get(key, [])
        if len(values) < self.settings.ingestion_outlier_min_group:
            return None
        median = _median(values)
        mad = _median([abs(value - median) for value in values])
        if mad == 0:
            # No dispersion in this group: there is no evidence to call anything an outlier.
            return None
        score = 0.6745 * (float(candidate.observed_fare) - median) / mad
        if abs(score) <= self.settings.ingestion_outlier_z_threshold:
            return None
        return issue(
            "warning",
            "OUTLIER_FARE",
            (
                f"Fare is {score:+.2f} modified z-scores from this batch's "
                f"{candidate.origin}–{candidate.destination} {candidate.cabin_class} median "
                f"(n={len(values)}). Flagged for review; the row is kept."
            ),
            "observed_fare",
        )


def summarise(results: list[QualityResult]) -> dict[str, Any]:
    counts = {ACCEPTED: 0, WARNING: 0, REJECTED: 0, DUPLICATE: 0}
    error_counts: dict[str, int] = {}
    for result in results:
        counts[result.status] = counts.get(result.status, 0) + 1
        for entry in result.issues:
            error_counts[entry["code"]] = error_counts.get(entry["code"], 0) + 1
    return {
        "accepted": counts[ACCEPTED],
        "warning": counts[WARNING],
        "rejected": counts[REJECTED],
        "duplicate": counts[DUPLICATE],
        "error_counts": dict(sorted(error_counts.items())),
    }


__all__ = [
    "ACCEPTED",
    "DUPLICATE",
    "REJECTED",
    "WARNING",
    "QualityEngine",
    "QualityResult",
    "summarise",
]
