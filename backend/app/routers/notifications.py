"""Notification endpoints: list, read state, preferences (Phase 7).

All access is scoped to the ``user_id`` (profile id) — the same identity the
rest of the system already relies on. Users can only read/mark their own
notifications.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.notifications import notification_preferences as preferences
from app.notifications import notification_service as service
from app.repositories import notifications as repo
from app.repositories import profiles as profile_repo
from app.routers.admin import require_admin
from app.schemas import (
    NotificationAnalytics,
    NotificationItem,
    NotificationListResponse,
    NotificationMarkAllReadResponse,
    NotificationPreferencesModel,
    NotificationPreferencesUpdate,
    NotificationUnreadCount,
    TrackingUpdateResponse,
)

router = APIRouter(tags=["Notifications"])


def _require_profile(db: Session, user_id: int) -> None:
    if profile_repo.get_profile(db, user_id) is None:
        raise HTTPException(status_code=404, detail="Profile not found")


def _require_owned(db: Session, notification_id: int, user_id: int):
    notification = repo.get_notification(db, notification_id)
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    if notification.user_id != user_id:
        raise HTTPException(
            status_code=403, detail="Notification does not belong to this user."
        )
    return notification


@router.get("/api/notifications", response_model=NotificationListResponse)
def list_notifications(
    user_id: int = Query(...),
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """List the user's notifications (newest first)."""
    _require_profile(db, user_id)
    items = service.list_for_user(db, user_id, unread_only=unread_only, limit=limit)
    unread = service.unread_count(db, user_id)
    return NotificationListResponse(
        items=[NotificationItem(**item) for item in items],
        total=len(items),
        unread=unread,
    )


@router.get("/api/notifications/unread-count", response_model=NotificationUnreadCount)
def unread_count(
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Number of unread notifications (bell badge)."""
    _require_profile(db, user_id)
    return NotificationUnreadCount(user_id=user_id, unread=service.unread_count(db, user_id))


@router.post("/api/notifications/{notification_id}/read", response_model=TrackingUpdateResponse)
def mark_read(
    notification_id: int,
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Mark one notification as read."""
    notification = _require_owned(db, notification_id, user_id)
    updated = service.mark_read(db, notification, user_id)
    return _as_tracking_update(user_id, notification_id, updated)


@router.post("/api/notifications/{notification_id}/unread", response_model=TrackingUpdateResponse)
def mark_unread(
    notification_id: int,
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Mark one notification as unread."""
    notification = _require_owned(db, notification_id, user_id)
    updated = service.mark_unread(db, notification, user_id)
    return _as_tracking_update(user_id, notification_id, updated)


@router.post("/api/notifications/{notification_id}/clicked", response_model=TrackingUpdateResponse)
def mark_clicked(
    notification_id: int,
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Record that the user clicked through to the linked opportunity."""
    notification = _require_owned(db, notification_id, user_id)
    updated = service.mark_clicked(db, notification, user_id)
    return _as_tracking_update(user_id, notification_id, updated)


@router.post("/api/notifications/read-all", response_model=NotificationMarkAllReadResponse)
def mark_all_read(
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Mark every notification for a user as read."""
    _require_profile(db, user_id)
    marked = service.mark_all_read(db, user_id)
    return NotificationMarkAllReadResponse(marked=marked)


def _as_tracking_update(user_id: int, notification_id: int, data: dict) -> TrackingUpdateResponse:
    return TrackingUpdateResponse(
        user_id=user_id,
        opportunity_id=notification_id,
        status="read" if data.get("read") else "unread",
        tracking_enabled=data.get("clicked", False),
        message="Marked as read." if data.get("read") else "Marked as unread.",
    )


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------


@router.get("/api/notification-preferences", response_model=NotificationPreferencesModel)
def get_preferences(
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Return the user's notification preferences (defaults created on first read)."""
    _require_profile(db, user_id)
    prefs = preferences.get_preferences(db, user_id)
    return NotificationPreferencesModel(**preferences.to_dict(prefs))


@router.put("/api/notification-preferences", response_model=NotificationPreferencesModel)
def update_preferences(
    user_id: int = Query(...),
    payload: NotificationPreferencesUpdate = ...,
    db: Session = Depends(get_db),
):
    """Update the user's notification preferences (partial updates)."""
    _require_profile(db, user_id)
    prefs = preferences.get_preferences(db, user_id)
    data = payload.model_dump(exclude_unset=True)
    updated = repo.update_preferences(db, prefs, data)
    return NotificationPreferencesModel(**preferences.to_dict(updated))


# ---------------------------------------------------------------------------
# Admin analytics
# ---------------------------------------------------------------------------


@router.get("/api/admin/notifications/analytics", response_model=NotificationAnalytics)
def notification_analytics(
    _: None = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Aggregate notification metrics for the admin console."""
    analytics = repo.notification_analytics(db)
    analytics["recent"] = [NotificationItem(**item) for item in analytics["recent"]]
    return NotificationAnalytics(**analytics)