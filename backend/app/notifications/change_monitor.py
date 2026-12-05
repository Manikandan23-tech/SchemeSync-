"""Change + expiry monitoring (Phase 7 spec 44/46).

Called from Phase 6 approval flow (``approve_change`` / ``approve_discovery``)
and from the deadline monitor once an opportunity is confirmed expired. Only
users who are *tracking* the opportunity are notified, so noisy global alerts
are avoided.
"""

import logging
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.models import LIFECYCLE_EXPIRED
from app.notifications import notification_rules as rules
from app.notifications import notification_service
from app.notifications.constants import NOTIF_OPPORTUNITY_EXPIRED
from app.repositories import opportunities as opportunity_repo
from app.repositories import tracking as tracking_repo

logger = logging.getLogger(__name__)


def on_change_approved(
    db: Session,
    *,
    opportunity_id: int,
    field_name: Optional[str],
    old_value,
    new_value,
    change_id: int,
) -> dict:
    """Notify trackers about an approved change to an opportunity."""
    opportunity = opportunity_repo.get_opportunity(db, opportunity_id)
    if opportunity is None:
        return {"notified": 0}
    payload = rules.build_opportunity_changed_notification(
        opportunity, field_name or "details", old_value, new_value, change_id
    )
    event_key = rules.change_event_key(opportunity_id, field_name or "details", change_id)
    user_ids = tracking_repo.list_tracked_user_ids(db, opportunity_id)
    notified = 0
    for user_id in user_ids:
        result = notification_service.create_notification(
            db,
            user_id=user_id,
            notification_type=payload["type"],
            title=payload["title"],
            message=payload["message"],
            opportunity_id=opportunity_id,
            priority=payload["priority"],
            event_key=event_key,
        )
        if result:
            notified += 1
    return {"notified": notified}


def on_opportunity_changed(
    db: Session,
    *,
    opportunity_id: int,
    field_name: Optional[str],
    old_value,
    new_value,
    change_id: int,
) -> dict:
    """Thin wrapper used by the dispatcher."""
    return on_change_approved(
        db,
        opportunity_id=opportunity_id,
        field_name=field_name,
        old_value=old_value,
        new_value=new_value,
        change_id=change_id,
    )


def on_opportunity_expired(db: Session, opportunity_id: int, expiry_date: Optional[date] = None) -> dict:
    """Notify trackers that a confirmed-expired opportunity left the feed."""
    opportunity = opportunity_repo.get_opportunity(db, opportunity_id)
    if opportunity is None:
        return {"notified": 0}
    expiry_date = expiry_date or date.today()
    event_key = rules.expiry_event_key(opportunity_id, expiry_date)
    user_ids = tracking_repo.list_tracked_user_ids(db, opportunity_id)
    notified = 0
    for user_id in user_ids:
        result = notification_service.create_notification(
            db,
            user_id=user_id,
            notification_type=NOTIF_OPPORTUNITY_EXPIRED,
            title="Opportunity expired",
            message=(
                f"\"{opportunity.name}\" has closed and is no longer accepting "
                f"applications. Check similar verified opportunities instead."
            ),
            opportunity_id=opportunity_id,
            priority="normal",
            event_key=event_key,
        )
        if result:
            notified += 1
    return {"notified": notified}


def mark_saved_records_expired(db: Session, opportunity_id: int) -> int:
    """Flip saved records to expired once lifecycle confirms expiry (spec 44)."""
    updated = 0
    for record in tracking_repo.list_all_user_records_for_opportunity(
        db, opportunity_id
    ):
        if record.status == "saved":
            record.status = "expired"
            updated += 1
    if updated:
        db.commit()
    return updated