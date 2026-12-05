"""Delivery policy for notifications (Phase 7).

Discovery does not enforce or assume any external provider. When email delivery
is configured (`EMAIL_DELIVERY_ENABLED`), the service records a delivery
attempt so admin analytics can report real deliverability; otherwise the
in-app channel is the only delivery and nothing is sent externally.
"""

from typing import Iterable

from app.config import get_settings


def external_delivery_configured() -> bool:
    """Whether any external delivery channel is configured."""
    settings = get_settings()
    return bool(settings.EMAIL_DELIVERY_ENABLED and settings.EMAIL_FROM)


def provider_names() -> Iterable[str]:
    """Names of configured delivery channels (in-app is always present)."""
    channels = ["in_app"]
    if external_delivery_configured():
        channels.append("email")
    return channels


def record_delivery_outcome():
    """Placeholder hook so a future provider integration has a seam.

    Phase 7 only marks in-app delivery; no external provider is hard-coded.
    """
    return {"provider": "in_app", "delivered": True, "status": "delivered"}