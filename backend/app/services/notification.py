"""Provider-independent notification delivery for Phase 14.

Two providers exist:

``in_app``
    Always available: the notification row *is* the delivery, and the frontend reads it from
    ``GET /api/v1/notifications``. No credential is involved.

``email``
    Implemented as an interface only. It reports ``available = False`` unless an operator explicitly
    configures ``ALERT_EMAIL_ENABLED`` and ``ALERT_EMAIL_FROM``; even then this build does not open an
    SMTP connection, because no verified SMTP transport is configured in this deployment. A skipped
    delivery is recorded honestly as ``skipped`` — never reported as sent.

Adding a real provider means implementing ``NotificationProvider.send`` and registering it; nothing
in the alert lifecycle changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from backend.app.core.config import Settings
from backend.app.core.logging import get_logger

log = get_logger("notifications")


@dataclass(frozen=True)
class DeliveryResult:
    status: str  # sent | skipped | failed
    detail: str


class NotificationProvider(Protocol):
    name: str

    @property
    def available(self) -> bool: ...

    def status(self) -> dict[str, object]: ...

    def send(self, *, title: str, body: str, recipient: str | None = None) -> DeliveryResult: ...


class InAppProvider:
    """The notification row in the database is the message; it needs no external service."""

    name = "in_app"

    @property
    def available(self) -> bool:
        return True

    def status(self) -> dict[str, object]:
        return {
            "provider": self.name,
            "available": True,
            "requires_credentials": False,
            "note": "Stored in-app; read through GET /api/v1/notifications.",
        }

    def send(self, *, title: str, body: str, recipient: str | None = None) -> DeliveryResult:
        return DeliveryResult(status="sent", detail="in_app")


class EmailProvider:
    """Interface only: no SMTP transport is configured in this build."""

    name = "email"

    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def available(self) -> bool:
        return False

    def status(self) -> dict[str, object]:
        configured = bool(self.settings.alert_email_enabled and self.settings.alert_email_from)
        return {
            "provider": self.name,
            "available": False,
            "configured": configured,
            "requires_credentials": True,
            "note": (
                "Email delivery is inactive in this build. Set ALERT_EMAIL_ENABLED and "
                "ALERT_EMAIL_FROM and wire an SMTP transport before enabling it; until then only "
                "in-app notifications are delivered."
            ),
        }

    def send(self, *, title: str, body: str, recipient: str | None = None) -> DeliveryResult:
        return DeliveryResult(
            status="skipped",
            detail="email provider is not configured in this deployment",
        )


class NotificationDispatcher:
    def __init__(self, settings: Settings):
        self.providers: dict[str, NotificationProvider] = {
            "in_app": InAppProvider(),
            "email": EmailProvider(settings),
        }

    def status(self) -> dict[str, object]:
        return {
            "providers": [provider.status() for provider in self.providers.values()],
            "default_channel": "in_app",
            "live_observation_source": {
                "available": False,
                "note": (
                    "No verified fare-observation provider is configured. Observed-fare alerts stay "
                    "inactive; only model-estimate alerts can trigger."
                ),
            },
        }

    def deliver(self, channel: str, *, title: str, body: str) -> DeliveryResult:
        provider = self.providers.get(channel)
        if provider is None:
            return DeliveryResult(status="skipped", detail=f"unknown channel {channel!r}")
        if not provider.available:
            log.info("notification_skipped channel=%s provider_unavailable=true", channel)
            return DeliveryResult(
                status="skipped", detail=f"{channel} provider is not configured"
            )
        return provider.send(title=title, body=body)
