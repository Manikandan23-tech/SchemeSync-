"""Data-access for notifications, preferences and the event ledger (Phase 7)."""

from datetime import datetime
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Notification, NotificationEvent, NotificationPreferences


def _notification_dict(notification: Notification) -> dict:
    return {
        "id": notification.id,
        "user_id": notification.user_id,
        "type": notification.type,
        "title": notification.title,
        "message": notification.message,
        "opportunity_id": notification.opportunity_id,
        "priority": notification.priority,
        "read": notification.read,
        "clicked": notification.clicked,
        "delivered": notification.delivered,
        "delivery_status": notification.delivery_status,
        "delivery_provider": notification.delivery_provider,
        "expires_at": notification.expires_at,
        "created_at": notification.created_at,
    }


def get_notification(db: Session, notification_id: int) -> Optional[Notification]:
    return db.get(Notification, notification_id)


def create_notification(
    db: Session, data: dict
) -> Notification:
    notification = Notification(**data)
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def list_notifications(
    db: Session,
    user_id: int,
    *,
    unread_only: bool = False,
    limit: int = 50,
) -> list[Notification]:
    query = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        query = query.where(Notification.read.is_(False))
    query = query.order_by(Notification.created_at.desc()).limit(limit)
    return list(db.scalars(query).all())


def unread_count(db: Session, user_id: int) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user_id, Notification.read.is_(False))
        )
        or 0
    )


def set_read(db: Session, notification: Notification, read: bool) -> Notification:
    notification.read = read
    db.commit()
    db.refresh(notification)
    return notification


def set_clicked(db: Session, notification: Notification, clicked: bool = True) -> Notification:
    notification.clicked = clicked
    db.commit()
    db.refresh(notification)
    return notification


def mark_all_read(db: Session, user_id: int) -> int:
    notifications = list_notifications(db, user_id, limit=10000)
    changed = 0
    for notification in notifications:
        if not notification.read:
            notification.read = True
            changed += 1
    if changed:
        db.commit()
    return changed


def notification_analytics(db: Session) -> dict:
    total = db.scalar(select(func.count()).select_from(Notification)) or 0
    read = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.read.is_(True))
        )
        or 0
    )
    delivered = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.delivered.is_(True))
        )
        or 0
    )
    failed = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.delivered.is_(False))
        )
        or 0
    )
    clicked = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.clicked.is_(True))
        )
        or 0
    )
    by_type = dict(
        db.execute(
            select(Notification.type, func.count()).group_by(Notification.type)
        ).all()
    )
    recent = [
        _notification_dict(notification)
        for notification in db.scalars(
            select(Notification).order_by(Notification.created_at.desc()).limit(10)
        ).all()
    ]
    return {
        "total": total,
        "read": read,
        "unread": total - read,
        "delivered": delivered,
        "failed": failed,
        "clicked": clicked,
        "by_type": by_type,
        "recent": recent,
    }


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------


def get_preferences(
    db: Session, user_id: int
) -> Optional[NotificationPreferences]:
    return db.scalar(
        select(NotificationPreferences).where(
            NotificationPreferences.user_id == user_id
        )
    )


def create_default_preferences(db: Session, user_id: int) -> NotificationPreferences:
    preferences = NotificationPreferences(user_id=user_id)
    db.add(preferences)
    db.commit()
    db.refresh(preferences)
    return preferences


def update_preferences(
    db: Session,
    preferences: NotificationPreferences,
    data: dict,
) -> NotificationPreferences:
    for field, value in data.items():
        if value is not None and hasattr(preferences, field):
            setattr(preferences, field, value)
    db.commit()
    db.refresh(preferences)
    return preferences


# ---------------------------------------------------------------------------
# Event ledger
# ---------------------------------------------------------------------------


def event_exists(db: Session, user_id: int, event_key: str) -> bool:
    return (
        db.scalar(
            select(func.count())
            .select_from(NotificationEvent)
            .where(
                NotificationEvent.user_id == user_id,
                NotificationEvent.event_key == event_key,
            )
        )
        or 0
    ) > 0


def record_event(
    db: Session,
    user_id: int,
    opportunity_id: Optional[int],
    event_type: str,
    event_key: str,
) -> NotificationEvent:
    event = NotificationEvent(
        user_id=user_id,
        opportunity_id=opportunity_id,
        event_type=event_type,
        event_key=event_key,
        sent_at=datetime.utcnow(),
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event