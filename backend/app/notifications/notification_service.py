"""Core notification service (Phase 7).

``create_notification`` is the single write path. It:
- respects preferences (type + in-app toggle)
- enforces idempotency via the event ledger
- applies quiet-hour + external delivery policy for the email channel

The service is deliberately non-raising: notification work must never break the
pipeline that calls it (Phase 3 recommendation / Phase 6 approval flows).
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.notifications import notification_preferences as preferences
from app.notifications import delivery
from app.repositories import notifications as repo

logger = logging.getLogger(__name__)


class NotificationServiceError(Exception):
    """Raised for hard failures; normal skips return None."""


def create_notification(
    db: Session,
    *,
    user_id: int,
    notification_type: str,
    title: str,
    message: str,
    opportunity_id: Optional[int] = None,
    priority: str = "normal",
    event_key: Optional[str] = None,
    expires_at: Optional[datetime] = None,
    notify_quiet_hours: bool = False,
) -> Optional[dict]:
    """Create one notification for a user. Returns the stored dict or None."""
    settings = get_settings()
    if not settings.NOTIFICATIONS_ENABLED:
        return None
    if not title or not message:
        return None

    prefs = preferences.get_preferences(db, user_id)
    if not preferences.type_enabled(prefs, notification_type):
        return None

    # Idempotency: never emit the same event twice for the same user.
    if event_key and repo.event_exists(db, user_id, event_key):
        return None

    now = datetime.utcnow()
    row = repo.create_notification(
        db,
        {
            "user_id": user_id,
            "type": notification_type,
            "title": title,
            "message": message,
            "opportunity_id": opportunity_id,
            "priority": priority,
            "expires_at": expires_at or (now + timedelta(days=30)),
        },
    )

    # In-app delivery is always the baseline channel.
    in_app_delivered = True
    delivery_provider = "in_app"
    delivery_status = "delivered"
    delivered = True

    # External channel (email) only when configured by the operator; consent is
    # the per-user email toggle. Quiet hours suppress non-critical external.
    if delivery.external_delivery_configured() and preferences.external_allowed(
        db, user_id, notification_type, priority, now
    ):
        outcome = delivery.record_delivery_outcome()
        delivery_provider = outcome["provider"]
        delivered = outcome["delivered"]
        delivery_status = outcome["status"]
        in_app_delivered = True
    elif delivery.external_delivery_configured():
        # Email enabled for the user but quiet hours/criticality blocked it:
        # still delivered in-app, external intentionally skipped.
        delivery_status = "quiet_hours" if preferences.get_preferences(db, user_id).quiet_hours_enabled else "email_opt_out"

    row.delivered = delivered
    row.delivery_status = delivery_status
    row.delivery_provider = delivery_provider
    db.commit()
    db.refresh(row)

    if event_key:
        repo.record_event(db, user_id, opportunity_id, notification_type, event_key)

    return {
        "id": row.id,
        "user_id": user_id,
        "type": notification_type,
        "title": title,
        "message": message,
        "opportunity_id": opportunity_id,
        "priority": priority,
        "read": row.read,
        "clicked": row.clicked,
        "delivered": row.delivered,
        "delivery_status": row.delivery_status,
        "delivery_provider": row.delivery_provider,
        "expires_at": row.expires_at,
        "created_at": row.created_at,
    }


def list_for_user(db: Session, user_id: int, *, unread_only: bool = False, limit: int = 50) -> list[dict]:
    return [
        {
            "id": n.id,
            "user_id": n.user_id,
            "type": n.type,
            "title": n.title,
            "message": n.message,
            "opportunity_id": n.opportunity_id,
            "priority": n.priority,
            "read": n.read,
            "clicked": n.clicked,
            "delivered": n.delivered,
            "delivery_status": n.delivery_status,
            "delivery_provider": n.delivery_provider,
            "expires_at": n.expires_at,
            "created_at": n.created_at,
        }
        for n in repo.list_notifications(db, user_id, unread_only=unread_only, limit=limit)
    ]


def unread_count(db: Session, user_id: int) -> int:
    return repo.unread_count(db, user_id)


def mark_read(db: Session, notification, user_id: int) -> dict:
    _assert_owner(notification, user_id)
    updated = repo.set_read(db, notification, True)
    return _as_dict(updated)


def mark_unread(db: Session, notification, user_id: int) -> dict:
    _assert_owner(notification, user_id)
    updated = repo.set_read(db, notification, False)
    return _as_dict(updated)


def mark_clicked(db: Session, notification, user_id: int) -> dict:
    _assert_owner(notification, user_id)
    updated = repo.set_clicked(db, notification, True)
    updated.read = True
    db.commit()
    db.refresh(updated)
    return _as_dict(updated)


def mark_all_read(db: Session, user_id: int) -> int:
    return repo.mark_all_read(db, user_id)


def _assert_owner(notification, user_id: int) -> None:
    if notification.user_id != user_id:
        raise NotificationServiceError("Notification does not belong to this user.")


def _as_dict(row) -> dict:
    return {
        "id": row.id,
        "read": row.read,
        "clicked": row.clicked,
        "delivered": row.delivered,
        "delivery_status": row.delivery_status,
    }