"""Phase 14 — smart fare alerts.

Lifecycle
---------
create → (pause | resume | update | delete) → evaluate → notify, with:

* **idempotent events**: ``(alert_id, dedup_key)`` is unique in ``fare_alert_events``, so re-running
  an evaluation for the same evidence inserts nothing;
* **duplicate suppression**: ``fare_alert_notifications.dedup_key`` is unique across the table;
* **cooldown**: a second notification inside ``cooldown_minutes`` is skipped, not queued;
* **expiry**: an alert past ``expires_at`` is marked ``expired`` and stops evaluating;
* **failure handling**: consecutive failures are counted, and a provider that is not configured is
  recorded as ``skipped`` — never as delivered.

What it will not do
-------------------
* It never treats a model estimate as an observed ticket price.
* ``observed_fare_below`` stays inactive because no verified observation provider exists.
* It does not pretend a shared API key is a user account: ``owner_key`` is a stable derivative of the
  presented key (or a single local owner when no key is configured), which is ownership scoping, not
  identity.
"""

from __future__ import annotations

import hashlib
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from backend.app.core.config import Settings
from backend.app.core.exceptions import ModelUnavailableError
from backend.app.core.logging import get_logger
from backend.app.schemas.alerts import (
    AlertCreateRequest,
    AlertEvaluation,
    AlertOut,
    AlertsListResponse,
    AlertUpdateRequest,
    EvaluateAllResponse,
    NotificationOut,
    NotificationsListResponse,
)
from backend.app.services.model_service import ModelService
from backend.app.services.notification import NotificationDispatcher
from backend.app.services.reference_data import corpus

log = get_logger("alerts")

LOCAL_OWNER = "local-single-tenant"

LIMITATIONS: tuple[str, ...] = (
    "Model-estimate alerts compare the model's historical-pattern estimate with your threshold. They "
    "are not price monitoring and never include a live airline fare.",
    "Observed-fare alerts are inactive: no verified fare-observation provider is configured. A model "
    "estimate is never used to fire an observation alert.",
    "No departure date or booking timestamp exists in the training corpus, so an alert cannot know "
    "about a price change tied to a calendar date.",
    "Alert ownership is scoped to the presented API key. That is not a user account system, and this "
    "build does not provide per-user login, sharing or teams.",
    "In-app notifications require no credentials. Email delivery is disabled until an operator "
    "configures a real transport.",
)


def owner_key_for(api_key: str | None) -> str:
    """Stable ownership scope. A hash, so the key itself is never stored or logged."""
    if not api_key:
        return LOCAL_OWNER
    return hashlib.sha256(f"alerts:{api_key}".encode()).hexdigest()[:64]


def _dedup_key(alert_id: str, alert_type: str, estimate: float, day: datetime) -> str:
    raw = f"{alert_id}|{alert_type}|{round(estimate)}|{day.date().isoformat()}"
    # Not a security control: this only needs a stable, short identifier for one evaluation of one
    # alert on one day, and the digest is never used to protect a secret. Marking that explicitly
    # keeps scanners from reading it as a weak password hash (Bandit B324), without changing the
    # digest value, so existing dedup keys stay valid.
    return hashlib.sha1(raw.encode(), usedforsecurity=False).hexdigest()[:48]


class AlertService:
    def __init__(self, settings: Settings, model: ModelService, database: Any):
        self.settings = settings
        self.model = model
        self.database = database
        self.dispatcher = NotificationDispatcher(settings)

    # ------------------------------------------------------------------ helpers
    def _repo(self, session: Any) -> Any:
        from backend.app.database.intelligence_repository import AlertRepository

        return AlertRepository(session)

    def _catalog(self) -> dict[str, Any]:
        return self.model.catalog()

    def _estimate_for(
        self, row: Any, duration: float
    ) -> tuple[float, str | None, float | None, float | None]:
        """Cheapest model estimate across the tracked carrier set, with its interval."""
        routes = {
            (route["source_city"], route["destination_city"])
            for route in self._catalog()["routes"]
        }
        if (row.source_city, row.destination_city) not in routes:
            raise ValueError("unsupported_route")
        airlines = [row.airline] if row.airline else list(self._catalog()["airlines"])
        best: tuple[float, str, float | None, float | None] | None = None
        for airline in airlines:
            result = self.model.predict(
                {
                    "airline": airline,
                    "source_city": row.source_city,
                    "destination_city": row.destination_city,
                    "duration": duration,
                    "stops": {0: "zero", 1: "one"}.get(int(row.stops or 0), "two_or_more"),
                    "days_left": row.days_left,
                    "cabin": row.cabin,
                }
            )
            fare = float(result["predicted_fare"])
            if best is None or fare < best[0]:
                best = (fare, airline, result.get("interval_lower"), result.get("interval_upper"))
        if best is None:  # pragma: no cover - the catalog always carries at least one carrier
            # An assert would vanish under `python -O`, turning this invariant into a TypeError on
            # `best[0]`; fail with an explicit, greppable error instead (Bandit B101).
            raise RuntimeError("no_carrier_estimates_for_alert")
        return best[0], best[1], best[2], best[3]

    def _duration(self, row: Any) -> float | None:
        data = corpus(self.settings)
        if data is None:
            return None
        return data.route_duration(row.source_city, row.destination_city)

    # -------------------------------------------------------------------- CRUD
    def create(self, payload: AlertCreateRequest, owner_key: str) -> AlertOut:
        values = {
            "alert_id": str(uuid4()),
            "name": payload.name,
            "source_city": payload.source_city,
            "destination_city": payload.destination_city,
            "airline": payload.airline,
            "cabin": payload.cabin,
            "stops": {"zero": 0, "one": 1, "two_or_more": 2}[payload.stops],
            "days_left": payload.days_left,
            "max_estimated_fare": _decimal(payload.threshold_fare or 1.0),
            "threshold_fare": _decimal(payload.threshold_fare),
            "tolerance_pct": _decimal(payload.tolerance_pct),
            "alert_type": payload.alert_type,
            "direction": (
                "above"
                if payload.alert_type == "predicted_fare_above"
                else "change"
                if payload.alert_type == "estimate_change"
                else "below"
            ),
            "cooldown_minutes": payload.cooldown_minutes,
            "channel": payload.channel,
            "check_frequency": payload.check_frequency,
            "status": "active",
            "expires_at": payload.expires_at,
        }
        with self.database.session() as session:
            row = self._repo(session).create(owner_key=owner_key, values=values)
            out = AlertOut.model_validate(row)
        log.info("alert_created alert_id=%s type=%s", values["alert_id"], payload.alert_type)
        return out

    def list(
        self, owner_key: str, *, status: str | None, limit: int, offset: int
    ) -> AlertsListResponse:
        with self.database.session() as session:
            rows, total = self._repo(session).list(
                owner_key, status=status, limit=limit, offset=offset
            )
        return AlertsListResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=[AlertOut.model_validate(row) for row in rows],
        )

    def get(self, owner_key: str, alert_id: str) -> AlertOut | None:
        with self.database.session() as session:
            row = self._repo(session).get(owner_key, alert_id)
        return None if row is None else AlertOut.model_validate(row)

    def update(
        self, owner_key: str, alert_id: str, payload: AlertUpdateRequest
    ) -> AlertOut | None:
        with self.database.session() as session:
            repo = self._repo(session)
            row = repo.get(owner_key, alert_id)
            if row is None:
                return None
            if payload.name is not None:
                row.name = payload.name
            if payload.threshold_fare is not None:
                row.threshold_fare = _decimal(payload.threshold_fare)
                row.max_estimated_fare = _decimal(payload.threshold_fare) or row.max_estimated_fare
            if payload.tolerance_pct is not None:
                row.tolerance_pct = _decimal(payload.tolerance_pct)
            if payload.cooldown_minutes is not None:
                row.cooldown_minutes = payload.cooldown_minutes
            if payload.channel is not None:
                row.channel = payload.channel
            if payload.expires_at is not None:
                row.expires_at = payload.expires_at
            if payload.status is not None:
                row.status = payload.status
                if payload.status == "active":
                    # Resuming clears the failure counter: the next run is a fresh attempt.
                    row.consecutive_failures = 0
            row.updated_at = datetime.now(UTC)
            repo.save(row)
            out = AlertOut.model_validate(row)
        log.info("alert_updated alert_id=%s status=%s", alert_id, out.status)
        return out

    def delete(self, owner_key: str, alert_id: str) -> bool:
        with self.database.session() as session:
            repo = self._repo(session)
            row = repo.get(owner_key, alert_id)
            if row is None:
                return False
            repo.delete(row)
        log.info("alert_deleted alert_id=%s", alert_id)
        return True

    def events(self, owner_key: str, alert_id: str, *, limit: int, offset: int) -> Any:
        from backend.app.schemas.alerts import AlertEventsResponse

        with self.database.session() as session:
            repo = self._repo(session)
            row = repo.get(owner_key, alert_id)
            if row is None:
                return None
            rows, total = repo.events(alert_id, limit=limit, offset=offset)
        return AlertEventsResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=[
                {
                    "id": item.id,
                    "triggered": item.triggered,
                    "estimated_fare": float(item.estimated_fare),
                    "threshold_fare": float(item.threshold_at_event),
                    "evidence": item.evidence,
                    "detail": item.detail,
                    "created_at": item.created_at.isoformat(),
                }
                for item in rows
            ],
        )

    def notifications(
        self,
        owner_key: str,
        *,
        limit: int,
        offset: int,
        alert_id: str | None = None,
    ) -> NotificationsListResponse:
        with self.database.session() as session:
            from backend.app.database.intelligence_repository import NotificationRepository

            rows, total = NotificationRepository(session).list(
                owner_key, limit=limit, offset=offset, alert_id=alert_id
            )
        return NotificationsListResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=[NotificationOut.model_validate(row) for row in rows],
            provider_status=self.dispatcher.status(),
        )

    # ---------------------------------------------------------------- evaluate
    def evaluate(
        self, owner_key: str, alert_id: str, *, persist: bool = True
    ) -> AlertEvaluation | None:
        now = datetime.now(UTC)
        with self.database.session() as session:
            repo = self._repo(session)
            row = repo.get(owner_key, alert_id)
            if row is None:
                return None

            if row.status == "paused":
                return AlertEvaluation(
                    alert_id=alert_id,
                    evaluated_at=now,
                    status="paused",
                    alert_type=row.alert_type,
                    message="This alert is paused, so it was not evaluated.",
                )
            if row.expires_at is not None and _aware(row.expires_at) <= now:
                row.status = "expired"
                row.updated_at = now
                row.last_checked_at = now
                repo.save(row)
                return AlertEvaluation(
                    alert_id=alert_id,
                    evaluated_at=now,
                    status="expired",
                    alert_type=row.alert_type,
                    message="The alert passed its expiry and is now expired.",
                )
            if row.alert_type == "observed_fare_below":
                return AlertEvaluation(
                    alert_id=alert_id,
                    evaluated_at=now,
                    status="provider_inactive",
                    alert_type=row.alert_type,
                    threshold_fare=_float(row.threshold_fare),
                    message=(
                        "No verified fare-observation provider is configured, so an observed-fare "
                        "alert cannot be evaluated. A model estimate is never substituted for an "
                        "observed price."
                    ),
                )

            duration = self._duration(row)
            if duration is None:
                row.last_checked_at = now
                repo.save(row)
                return AlertEvaluation(
                    alert_id=alert_id,
                    evaluated_at=now,
                    status="insufficient_evidence",
                    alert_type=row.alert_type,
                    message=(
                        "No scheduled duration is available for this route, so the model cannot be "
                        "called and no threshold is evaluated."
                    ),
                )

            try:
                estimate, carrier, lower, upper = self._estimate_for(row, duration)
            except ValueError:
                row.last_checked_at = now
                repo.save(row)
                return AlertEvaluation(
                    alert_id=alert_id,
                    evaluated_at=now,
                    status="insufficient_evidence",
                    alert_type=row.alert_type,
                    message=(
                        f"{row.source_city}→{row.destination_city} is not a supported directional "
                        "route in the trained corpus."
                    ),
                )
            except ModelUnavailableError:
                row.consecutive_failures = (row.consecutive_failures or 0) + 1
                row.last_checked_at = now
                repo.save(row)
                return AlertEvaluation(
                    alert_id=alert_id,
                    evaluated_at=now,
                    status="failed",
                    alert_type=row.alert_type,
                    message="The prediction model is unavailable; the evaluation will retry later.",
                )

            threshold = _float(row.threshold_fare)
            triggered = False
            change_pct: float | None = None
            message = ""

            if row.alert_type == "predicted_fare_below":
                triggered = threshold is not None and estimate <= threshold
                message = (
                    f"Model estimate ₹{estimate:,.2f} is at or below the ₹{threshold:,.2f} threshold."
                    if triggered
                    else f"Model estimate ₹{estimate:,.2f} is above the ₹{threshold:,.2f} threshold."
                )
            elif row.alert_type == "predicted_fare_above":
                triggered = threshold is not None and estimate >= threshold
                message = (
                    f"Model estimate ₹{estimate:,.2f} is at or above the ₹{threshold:,.2f} threshold."
                    if triggered
                    else f"Model estimate ₹{estimate:,.2f} is below the ₹{threshold:,.2f} threshold."
                )
            else:  # estimate_change
                rows, _ = repo.events(alert_id, limit=1, offset=0)
                previous = _float(rows[0].estimated_fare) if rows else None
                tolerance = _float(row.tolerance_pct) or 5.0
                if previous is None:
                    message = (
                        "First evaluation stored as the baseline; a change can only be judged "
                        "against a previous estimate."
                    )
                else:
                    change_pct = round(100 * (estimate - previous) / previous, 2)
                    triggered = abs(change_pct) >= tolerance
                    message = (
                        f"Model estimate moved {change_pct:+.2f} % against the previous "
                        f"₹{previous:,.2f} (tolerance {tolerance:.2f} %)."
                    )

            dedup = _dedup_key(alert_id, row.alert_type, estimate, now)
            detail = message[:255]
            event = None
            if persist:
                event = repo.record_event(
                    alert_id=alert_id,
                    dedup_key=dedup,
                    values={
                        "triggered": triggered,
                        "estimated_fare": _decimal(estimate) or row.max_estimated_fare,
                        "lower_bound": _decimal(lower),
                        "upper_bound": _decimal(upper),
                        "threshold_at_event": _decimal(threshold or estimate) or row.max_estimated_fare,
                        "evidence": "model_estimate",
                        "detail": detail,
                    },
                )

            notification_id: str | None = None
            notification_status: str | None = None
            status = "triggered" if triggered else "not_triggered"

            if persist and event is None and triggered:
                status = "duplicate_suppressed"
                message += " This exact evidence was already recorded, so nothing new was notified."
            elif triggered:
                cooldown = timedelta(minutes=row.cooldown_minutes or 0)
                last_notified = None if row.last_notified_at is None else _aware(row.last_notified_at)
                if last_notified is not None and (now - last_notified) < cooldown:
                    status = "cooldown_suppressed"
                    remaining = int((cooldown - (now - last_notified)).total_seconds() // 60)
                    message += (
                        f" Notification suppressed by the {row.cooldown_minutes}-minute cooldown "
                        f"({remaining} min remaining)."
                    )
                else:
                    result = self.dispatcher.deliver(
                        row.channel,
                        title=f"{row.source_city}→{row.destination_city} alert",
                        body=message,
                    )
                    notification_status = result.status
                    if persist:
                        from backend.app.database.intelligence_repository import (
                            NotificationRepository,
                        )

                        notification_id = str(uuid4())
                        NotificationRepository(session).create(
                            values={
                                "notification_id": notification_id,
                                "alert_id": alert_id,
                                "event_id": None if event is None else event.id,
                                "owner_key": owner_key,
                                "channel": row.channel,
                                "status": result.status,
                                "dedup_key": f"{dedup}:{row.channel}",
                                "title": f"{row.source_city}→{row.destination_city} alert"[:160],
                                "body": message[:512],
                                "detail": result.detail[:255],
                                "sent_at": now if result.status == "sent" else None,
                            }
                        )
                    if result.status == "sent":
                        row.last_notified_at = now
                    else:
                        message += f" Delivery status: {result.status} ({result.detail})."

            row.last_checked_at = now
            row.consecutive_failures = 0
            row.updated_at = now
            repo.save(row)

            log.info(
                "alert_evaluated alert_id=%s status=%s estimate=%.2f carrier=%s",
                alert_id,
                status,
                estimate,
                carrier,
            )
            return AlertEvaluation(
                alert_id=alert_id,
                evaluated_at=now,
                status=status,  # type: ignore[arg-type]
                alert_type=row.alert_type,
                estimated_fare=round(estimate, 2),
                carrier=carrier,
                threshold_fare=threshold,
                change_pct=change_pct,
                message=message,
                event_id=None if event is None else event.id,
                notification_id=notification_id,
                notification_status=notification_status,
                persisted=event is not None,
            )

    def evaluate_all(self, owner_key: str, *, limit: int | None = None) -> EvaluateAllResponse:
        """Bounded sweep over the owner's active alerts. Safe to re-run: every step is idempotent."""
        cap = min(limit or self.settings.alerts_max_per_cycle, 200)
        started = time.perf_counter()
        with self.database.session() as session:
            rows = self._repo(session).due(max_rows=cap)
        results: list[AlertEvaluation] = []
        for row in rows:
            outcome = self.evaluate(owner_key, row.alert_id)
            if outcome is not None:
                results.append(outcome)
        elapsed_ms = (time.perf_counter() - started) * 1000
        log.info(
            "alerts_evaluated evaluated=%d triggered=%d latency_ms=%.2f",
            len(results),
            sum(1 for item in results if item.status == "triggered"),
            elapsed_ms,
        )
        return EvaluateAllResponse(
            evaluated=len(results),
            triggered=sum(1 for item in results if item.status == "triggered"),
            notifications_sent=sum(
                1 for item in results if item.notification_status == "sent"
            ),
            notifications_skipped=sum(
                1 for item in results if item.notification_status == "skipped"
            ),
            results=results,
            provider_status=self.dispatcher.status(),
        )


def _aware(value: datetime) -> datetime:
    """SQLite hands back naive datetimes even for ``DateTime(timezone=True)`` columns."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _decimal(value: float | None) -> Any:
    from decimal import Decimal

    if value is None:
        return None
    return Decimal(str(round(float(value), 2))).quantize(Decimal("0.01"))


def _float(value: Any) -> float | None:
    return None if value is None else float(value)
