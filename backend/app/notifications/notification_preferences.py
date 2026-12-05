"""Notification preferences and quiet-hour handling (Phase 7).

Preferences are per-user. In-app delivery always happens when the type and the
in-app toggle are enabled; external (email) delivery additionally requires the
email toggle and never fires during quiet hours unless the priority is critical.
"""

from datetime import datetime, time
from typing import Optional

from sqlalchemy.orm import Session

from app.repositories import notifications as repo


def get_preferences(db: Session, user_id: int):
    """Return stored preferences, materialising defaults on first access."""
    preferences = repo.get_preferences(db, user_id)
    if preferences is None:
        preferences = repo.create_default_preferences(db, user_id)
    return preferences


def to_dict(preferences) -> dict:
    return {
        "user_id": preferences.user_id,
        "new_matches": preferences.new_matches,
        "deadline_reminders": preferences.deadline_reminders,
        "deadline_changes": preferences.deadline_changes,
        "eligibility_changes": preferences.eligibility_changes,
        "benefit_changes": preferences.benefit_changes,
        "opportunity_updates": preferences.opportunity_updates,
        "expired_opportunities": preferences.expired_opportunities,
        "in_app_enabled": preferences.in_app_enabled,
        "email_enabled": preferences.email_enabled,
        "quiet_hours_enabled": preferences.quiet_hours_enabled,
        "quiet_hours_start": preferences.quiet_hours_start,
        "quiet_hours_end": preferences.quiet_hours_end,
    }


def type_enabled(preferences, notification_type: str) -> bool:
    """Whether this notification type is enabled in-app."""
    if not preferences.in_app_enabled:
        return False
    mapping = {
        "new_match": "new_matches",
        "deadline_reminder": "deadline_reminders",
        "deadline_changed": "deadline_changes",
        "eligibility_changed": "eligibility_changes",
        "benefit_changed": "benefit_changes",
        "opportunity_updated": "opportunity_updates",
        "opportunity_expired": "expired_opportunities",
    }
    attr = mapping.get(notification_type)
    if attr is None:
        return True  # source_verification / misc follow the in-app toggle
    return bool(getattr(preferences, attr))


def _parse_time(value: Optional[str]) -> Optional[time]:
    if not value:
        return None
    try:
        hour, minute = value.split(":")
        return time(int(hour), int(minute))
    except (ValueError, AttributeError):
        return None


def in_quiet_hours(preferences, now: Optional[datetime] = None) -> bool:
    """True when ``now`` falls inside the user's configured quiet hours.

    A range that wraps midnight (e.g. 22:00 -> 07:00) is handled correctly.
    """
    if not preferences.quiet_hours_enabled:
        return False
    start = _parse_time(preferences.quiet_hours_start)
    end = _parse_time(preferences.quiet_hours_end)
    if start is None or end is None:
        return False
    now = now or datetime.utcnow()
    current = now.time()
    if start <= end:
        return start <= current <= end
    return current >= start or current <= end


def external_allowed(db: Session, user_id: int, notification_type: str, priority: str, now=None) -> bool:
    """Whether external delivery may proceed for this notification.

    External delivery requires the email toggle AND that we are not inside
    quiet hours. Critical notifications always escape quiet hours.
    """
    preferences = get_preferences(db, user_id)
    if not preferences.email_enabled:
        return False
    if priority == "critical":
        return True
    return not in_quiet_hours(preferences, now)