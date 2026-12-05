"""Deadline monitoring: sends deadline reminders (Phase 7 spec 40).

The scheduler calls ``check_deadlines`` daily. For every tracked opportunity
whose deadline is exactly ``threshold`` days away (per config), one idempotent
reminder notification is created per tracking user.

Deadline changes are detected by Phase 6 monitoring and dispatched separately
(``change_monitor``); this module never re-notifies on changed deadlines.
"""

import logging
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.notifications import notification_rules as rules
from app.notifications import notification_service
from app.repositories import opportunities as opportunity_repo
from app.repositories import tracking as tracking_repo

logger = logging.getLogger(__name__)


def check_deadlines(db: Session, today: Optional[date] = None) -> dict:
    """Generate deadline-reminder notifications for tracked opportunities."""
    today = today or date.today()
    thresholds = rules.reminder_days()
    created = 0
    checked = 0

    delivered = 0
    for opportunity in opportunity_repo.list_active_opportunities(db):
        if opportunity.deadline is None:
            continue
        deadline = opportunity.deadline
        if isinstance(deadline, str):
            from datetime import date as _date

            try:
                deadline = _date.fromisoformat(deadline)
            except ValueError:
                continue
        days = (deadline - today).days
        if days < 0:
            continue  # expired opportunities are handled by Phase 6 monitor
        if days not in thresholds:
            continue
        user_ids = tracking_repo.list_tracked_user_ids(db, opportunity.id)
        if not user_ids:
            continue
        event_key = rules.deadline_event_key(opportunity.id, days, deadline)
        checked += 1
        for user_id in user_ids:
            payload = rules.build_deadline_notification(
                opportunity, deadline, days, days
            )
            result = notification_service.create_notification(
                db,
                user_id=user_id,
                notification_type=payload["type"],
                title=payload["title"],
                message=payload["message"],
                opportunity_id=opportunity.id,
                priority=payload["priority"],
                event_key=event_key,
            )
            if result:
                created += 1
                delivered += 1

    return {"created": created, "checked": checked, "thresholds": thresholds}


def upcoming_deadlines(
    db: Session, user_id: int, *, limit: int = 20
) -> list[dict]:
    """Tracked opportunities with deadlines, earliest first (dashboard)."""
    rows: list[dict] = []
    for record, opportunity in tracking_repo.list_user_opportunities(db, user_id):
        if opportunity.deadline is None:
            continue
        days = (opportunity.deadline - date.today()).days
        rows.append(
            {
                "opportunity_id": opportunity.id,
                "name": opportunity.name,
                "deadline": opportunity.deadline.isoformat(),
                "deadline_bucket": rules.deadline_bucket(days),
                "deadline_label": rules.deadline_bucket_label(
                    rules.deadline_bucket(days)
                ),
                "days_remaining": days,
                "status": record.status,
            }
        )
    rows.sort(key=lambda item: item.get("deadline") or "")
    return rows[:limit]