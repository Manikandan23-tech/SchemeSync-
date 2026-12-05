"""Deterministic notification rules: bucketing, priorities, keys (Phase 7).

Everything here is pure and testable. Idempotency keys encode the *event*, so a
reminder like "deadline in 7 days for opportunity 42" is generated exactly once
regardless of how many times the monitor runs.
"""

from datetime import date, datetime
from typing import Optional

from app.config import get_settings


def reminder_days() -> list[int]:
    """Configured reminder thresholds (days before deadline), descending."""
    settings = get_settings()
    raw = settings.DEADLINE_REMINDER_DAYS
    try:
        days = sorted({int(part.strip()) for part in raw.split(",") if part.strip()}, reverse=True)
    except ValueError:
        days = [7, 3, 1]
    return days or [7, 3, 1]


def deadline_bucket(days_remaining: int) -> str:
    """Bucket label for a deadline distance (spec: checklist/overview)."""
    if days_remaining < 0:
        return "expired"
    if days_remaining == 0:
        return "today"
    if days_remaining <= 1:
        return "urgent"
    if days_remaining <= 7:
        return "upcoming_week"
    if days_remaining <= 30:
        return "upcoming_month"
    return "later"


def deadline_bucket_label(bucket: str) -> str:
    return {
        "expired": "Expired",
        "today": "Due today",
        "urgent": "Urgent",
        "upcoming_week": "This week",
        "upcoming_month": "This month",
        "later": "Later",
    }.get(bucket, bucket)


def priority_for(days_remaining: int) -> str:
    """Priority escalates as the deadline approaches."""
    if days_remaining < 0:
        return "normal"
    if days_remaining == 0:
        return "critical"
    if days_remaining <= 1:
        return "high"
    if days_remaining <= 7:
        return "normal"
    return "low"


def deadline_event_key(opportunity_id: int, threshold_days: int, deadline: date) -> str:
    """Idempotency key for a deadline reminder at a given threshold."""
    return f"deadline_{threshold_days}d_opp{opportunity_id}_{deadline.isoformat()}"


def new_match_event_key(opportunity_id: int) -> str:
    """Idempotency key for a new-match notification. Includes op id only."""
    return f"new_match_opp{opportunity_id}"


def change_event_key(opportunity_id: int, field_name: str, change_id: int) -> str:
    """Idempotency key for an approved change notification."""
    return f"change_opp{opportunity_id}_{field_name}_c{change_id}"


def expiry_event_key(opportunity_id: int, expiry_date: date) -> str:
    return f"expired_opp{opportunity_id}_{expiry_date.isoformat()}"


def build_deadline_notification(
    opportunity,
    deadline: date,
    threshold_days: int,
    days_remaining: int,
) -> dict:
    """Template for a deadline reminder notification."""
    title = "Deadline reminder"
    message = (
        f"Deadline for \"{opportunity.name}\" is in {days_remaining} day(s) "
        f"({deadline.strftime('%d %b %Y')}). Make sure to apply on time."
    )
    verified_at = getattr(opportunity, "last_verified", None)
    if verified_at is not None:
        stale = (datetime.utcnow().date() - verified_at).days > 90
        if stale:
            message += " Please verify the latest deadline from the official source."
    return {
        "type": "deadline_reminder",
        "title": title,
        "message": message,
        "priority": priority_for(days_remaining),
    }


def build_opportunity_changed_notification(
    opportunity, field_name: str, old_value, new_value, change_id: int
) -> dict:
    """Template for a change to a tracked opportunity."""
    labels = {
        "deadline": "Deadline changed",
        "benefit": "Benefit updated",
        "income_limit": "Income criteria updated",
        "minimum_percentage": "Eligibility criteria updated",
        "education_level": "Eligibility criteria updated",
        "state": "Eligibility criteria updated",
        "category": "Eligibility criteria updated",
        "gender": "Eligibility criteria updated",
        "course": "Eligibility criteria updated",
        "age_min": "Eligibility criteria updated",
        "age_max": "Eligibility criteria updated",
    }
    notification_type = {
        "deadline": "deadline_changed",
        "benefit": "benefit_changed",
    }.get(field_name, "eligibility_changed")
    title = labels.get(field_name, "Opportunity updated")
    message = (
        f"A change was approved for \"{opportunity.name}\" "
        f"({field_name.replace('_', ' ')})."
    )
    if field_name == "deadline":
        message = (
            f"The deadline for \"{opportunity.name}\" changed from "
            f"{old_value} to {new_value}."
        )
    elif field_name == "benefit":
        message = f"The benefit for \"{opportunity.name}\" is now: {new_value}."
    priority = "high" if field_name == "deadline" else "normal"
    return {
        "type": notification_type,
        "title": title,
        "message": message,
        "priority": priority,
    }