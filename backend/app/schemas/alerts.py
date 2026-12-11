"""Contracts for Phase 14 smart price alerts.

Four alert types, kept explicitly separate:

``predicted_fare_below``   the **model estimate** falls at or below a threshold
``predicted_fare_above``   the **model estimate** rises at or above a threshold
``estimate_change``        the model estimate moves by at least ``tolerance_pct`` against the previous
                           stored evaluation
``observed_fare_below``    a **real observed fare** falls at or below a threshold

The last one needs a verified observation provider. None is configured here, so it stays inactive and
the API says so instead of firing on a model estimate. Predictions are never presented as observed
ticket prices.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.utils.validators import normalise_cabin, normalise_stops

AlertType = Literal[
    "predicted_fare_below",
    "predicted_fare_above",
    "estimate_change",
    "observed_fare_below",
]
AlertStatus = Literal["active", "paused", "expired"]
AlertChannel = Literal["in_app", "email"]
CheckFrequency = Literal["hourly", "daily", "weekly"]
EvaluationStatus = Literal[
    "triggered",
    "not_triggered",
    "insufficient_evidence",
    "cooldown_suppressed",
    "duplicate_suppressed",
    "paused",
    "expired",
    "provider_inactive",
    "failed",
]

ALERT_EXAMPLE = {
    "name": "Delhi–Mumbai under 4k",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "cabin": "Economy",
    "days_left": 15,
    "alert_type": "predicted_fare_below",
    "threshold_fare": 4000,
    "cooldown_minutes": 360,
    "channel": "in_app",
}


class AlertCreateRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={"examples": [ALERT_EXAMPLE]},
    )

    name: Annotated[str | None, Field(default=None, max_length=64)] = None
    source_city: Annotated[str, Field(min_length=1, max_length=64)]
    destination_city: Annotated[str, Field(min_length=1, max_length=64)]
    airline: Annotated[
        str | None,
        Field(
            default=None,
            max_length=64,
            description=(
                "Optional carrier. When omitted the alert tracks the cheapest model estimate across "
                "the carriers trained for that route."
            ),
        ),
    ] = None
    cabin: Annotated[str, Field(default="Economy", max_length=16)] = "Economy"
    stops: Annotated[str, Field(default="zero", max_length=20)] = "zero"
    days_left: Annotated[int, Field(default=15, ge=1, le=49)] = 15
    duration: Annotated[
        float | None,
        Field(
            default=None,
            gt=0,
            le=60,
            description=(
                "Optional scheduled duration. When omitted the corpus median duration for the route "
                "is used; if that is unavailable the evaluation reports insufficient_evidence."
            ),
        ),
    ] = None
    alert_type: Annotated[AlertType, Field(description="One of the four documented alert types.")]
    threshold_fare: Annotated[
        float | None,
        Field(
            default=None,
            gt=0,
            le=1_000_000,
            description="Required for the below/above types; ignored for estimate_change.",
        ),
    ] = None
    tolerance_pct: Annotated[
        float | None,
        Field(
            default=None,
            gt=0,
            le=1000,
            description="Required for estimate_change: the move that counts, in percent.",
        ),
    ] = None
    channel: Annotated[AlertChannel, Field(default="in_app")] = "in_app"
    cooldown_minutes: Annotated[
        int,
        Field(
            default=360,
            ge=0,
            le=43_200,
            description="Minimum minutes between two notifications for this alert.",
        ),
    ] = 360
    check_frequency: Annotated[CheckFrequency, Field(default="daily")] = "daily"
    expires_at: Annotated[datetime | None, Field(default=None)] = None

    @field_validator("cabin")
    @classmethod
    def _cabin(cls, value: str) -> str:
        return normalise_cabin(value)

    @field_validator("stops")
    @classmethod
    def _stops(cls, value: str) -> str:
        return normalise_stops(value)

    @model_validator(mode="after")
    def _required_by_type(self) -> AlertCreateRequest:
        if self.source_city.strip().lower() == self.destination_city.strip().lower():
            raise ValueError("source_city and destination_city must differ")
        if self.alert_type in {"predicted_fare_below", "predicted_fare_above", "observed_fare_below"}:
            if self.threshold_fare is None:
                raise ValueError(f"threshold_fare is required for alert_type={self.alert_type}")
        if self.alert_type == "estimate_change":
            if self.tolerance_pct is None:
                raise ValueError("tolerance_pct is required for alert_type=estimate_change")
            self.threshold_fare = self.threshold_fare or 1.0
        return self


class AlertUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: Annotated[str | None, Field(default=None, max_length=64)] = None
    threshold_fare: Annotated[float | None, Field(default=None, gt=0, le=1_000_000)] = None
    tolerance_pct: Annotated[float | None, Field(default=None, gt=0, le=1000)] = None
    cooldown_minutes: Annotated[int | None, Field(default=None, ge=0, le=43_200)] = None
    channel: Annotated[AlertChannel | None, Field(default=None)] = None
    status: Annotated[AlertStatus | None, Field(default=None)] = None
    expires_at: Annotated[datetime | None, Field(default=None)] = None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    alert_id: str
    name: str | None
    source_city: str
    destination_city: str
    airline: str | None
    cabin: str
    alert_type: str
    status: str
    threshold_fare: float | None
    tolerance_pct: float | None
    cooldown_minutes: int
    channel: str
    check_frequency: str
    consecutive_failures: int
    last_checked_at: datetime | None
    last_notified_at: datetime | None
    expires_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AlertsListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AlertOut]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    notification_id: str
    alert_id: str
    channel: str
    status: str
    title: str
    body: str
    detail: str | None
    created_at: datetime
    sent_at: datetime | None


class NotificationsListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[NotificationOut]
    provider_status: dict[str, object]


class AlertEvaluation(BaseModel):
    alert_id: str
    evaluated_at: datetime
    status: EvaluationStatus
    alert_type: str
    estimated_fare: float | None = None
    carrier: str | None = None
    threshold_fare: float | None = None
    change_pct: float | None = None
    message: str
    event_id: int | None = None
    notification_id: str | None = None
    notification_status: str | None = None
    persisted: bool = False


class EvaluateAllResponse(BaseModel):
    evaluated: int
    triggered: int
    notifications_sent: int
    notifications_skipped: int
    results: list[AlertEvaluation]
    provider_status: dict[str, object]


class AlertEventsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[dict[str, object]]
