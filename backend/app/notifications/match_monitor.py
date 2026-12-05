"""New-match monitoring (Phase 7 spec 41).

When Phase 6 publishes a newly discovered opportunity, ``on_opportunity_published``
finds every stored profile whose match score for that opportunity reaches the
configured threshold and notifies them. It consumes Phase 3's engine output —
it never re-implements scoring or eligibility.

Skipped per profile:
- profiles whose prefs disable ``new_matches``
- profiles that already saved the opportunity (traded in the app already)
- profiles that already received a new_match event for that opportunity
"""

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.notifications import notification_rules as rules
from app.notifications import notification_service
from app.notifications.constants import NOTIF_NEW_MATCH
from app.repositories import notifications as repo
from app.repositories import opportunities as opportunity_repo
from app.repositories import profiles as profile_repo
from app.repositories import tracking as tracking_repo
from app.services import recommendation

logger = logging.getLogger(__name__)


def on_opportunity_published(db: Session, opportunity_id: int) -> dict:
    """Notify profiles that strongly match a newly published opportunity."""
    settings = get_settings()
    opportunity = opportunity_repo.get_public_opportunity(db, opportunity_id)
    if opportunity is None:
        return {"notified": 0, "skipped": 0, "reason": "Opportunity not publishable."}

    threshold = settings.NEW_MATCH_THRESHOLD
    notified = 0
    skipped = 0

    for profile in profile_repo.list_profiles(db):
        # Already saved -> user knows about it in-app.
        if tracking_repo.get_user_opportunity(db, profile.id, opportunity_id):
            skipped += 1
            continue
        eligibility = recommendation.evaluate_eligibility(
            _profile_data(profile), opportunity
        )
        if eligibility.status == "not_eligible":
            skipped += 1
            continue
        score = recommendation.calculate_match_score(eligibility.criteria)
        if score < threshold:
            skipped += 1
            continue

        event_key = rules.new_match_event_key(opportunity_id)
        result = notification_service.create_notification(
            db,
            user_id=profile.id,
            notification_type=NOTIF_NEW_MATCH,
            title="New high match found for you",
            message=(
                f"A new {opportunity.type.replace('_', ' ')} — \"{opportunity.name}\" "
                f"from {opportunity.provider} — matches your profile at {score}%."
            ),
            opportunity_id=opportunity.id,
            priority="normal",
            event_key=event_key,
        )
        if result:
            notified += 1
        else:
            skipped += 1

    return {"notified": notified, "skipped": skipped, "threshold": threshold}


def _profile_data(profile) -> dict:
    return {
        "age": profile.age,
        "state": profile.state,
        "district": profile.district,
        "gender": profile.gender,
        "category": profile.category,
        "education_level": profile.education_level,
        "course": profile.course,
        "institution_type": profile.institution_type,
        "current_year": profile.current_year,
        "percentage": profile.percentage,
        "annual_income": profile.annual_income,
        "rural_urban": profile.rural_urban,
        "disability_status": profile.disability_status,
    }