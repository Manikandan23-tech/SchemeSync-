"""Scheduling helpers for source monitoring (Phase 6).

A periodic background job (or admin call) invokes ``run_scheduled_checks`` to
check every source whose next check is due, then runs deadline monitoring so
expired opportunities leave the published feed automatically.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.discovery import service
from app.discovery.pipeline import check_source, monitor_deadlines
from app.config import get_settings
from app.notifications import dispatch as notification_dispatch


def run_scheduled_checks(
    db: Session,
    now: Optional[datetime] = None,
    *,
    enabled: bool = True,
) -> dict:
    """Check every due source sequentially; never raises past the caller."""
    now = now or datetime.utcnow()
    settings = get_settings()
    if enabled and not settings.DISCOVERY_ENABLED:
        return {"skipped": True, "reason": "Discovery disabled."}

    results = []
    for source in service.due_sources(db, now):
        results.append(check_source(db, source.id))
    expired = monitor_deadlines(db)
    notifications = notification_dispatch.run_notification_jobs(db, now.date())

    return {
        "sources_due": len(results),
        "results": results,
        "expired_opportunities": expired["expired"],
        "notifications": notifications,
    }


def check_all_sources(db: Session, manual: bool = True) -> list[dict]:
    """Check every allowed source (used by the admin console)."""
    return [
        check_source(db, source.id, manual=True)
        for source in service.list_sources(db)
    ]