"""Dispatch hooks for Phase 7 notifications.

Phase 6 (pipeline/scheduler) calls these functions at the right moments. Each
caller is wrapped in try/except so notification work can never break the
pipeline; the dispatcher logs and continues on failure.
"""

import logging
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def opportunity_published(db: Session, opportunity_id: int) -> dict:
    """A new opportunity was published (Phase 6 approve_discovery)."""
    from app.notifications import match_monitor

    try:
        return match_monitor.on_opportunity_published(db, opportunity_id)
    except Exception as exc:  # noqa: BLE001
        logger.exception("new-match notifications failed for op %s", opportunity_id)
        return {"error": str(exc)}


def change_approved(
    db: Session,
    *,
    opportunity_id: int,
    field_name: Optional[str],
    old_value,
    new_value,
    change_id: int,
) -> dict:
    """An approved change reached the published opportunity (Phase 6)."""
    from app.notifications import change_monitor

    try:
        return change_monitor.on_opportunity_changed(
            db,
            opportunity_id=opportunity_id,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value,
            change_id=change_id,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("change notifications failed for op %s", opportunity_id)
        return {"error": str(exc)}


def opportunities_expired(db: Session, opportunity_ids: list[int], expiry_date: Optional[date] = None) -> dict:
    """Confirmed-expired opportunities left the feed (Phase 6 deadline monitor)."""
    from app.notifications import change_monitor

    total = 0
    for opportunity_id in opportunity_ids:
        try:
            result = change_monitor.on_opportunity_expired(
                db, opportunity_id, expiry_date
            )
            total += result.get("notified", 0)
            change_monitor.mark_saved_records_expired(db, opportunity_id)
        except Exception:  # noqa: BLE001
            logger.exception("expiry notifications failed for op %s", opportunity_id)
    return {"notified": total}


def run_notification_jobs(db: Session, today: Optional[date] = None) -> dict:
    """Run all per-user notification generation jobs (scheduler hook)."""
    from app.notifications import deadline_monitor

    reminders = deadline_monitor.check_deadlines(db, today)
    return {
        "deadline_reminders_created": reminders.get("created", 0),
        "deadline_thresholds": reminders.get("thresholds", []),
    }