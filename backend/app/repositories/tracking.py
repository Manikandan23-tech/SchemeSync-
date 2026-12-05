"""Data-access for a user's saved/tracked opportunities (Phase 7)."""

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Opportunity, TRACKING_SAVED, UserOpportunity, VISIBLE_LIFECYCLES


def get_user_opportunity(
    db: Session, user_id: int, opportunity_id: int
) -> Optional[UserOpportunity]:
    return db.scalar(
        select(UserOpportunity).where(
            UserOpportunity.user_id == user_id,
            UserOpportunity.opportunity_id == opportunity_id,
        )
    )


def save_opportunity(
    db: Session, user_id: int, opportunity_id: int
) -> UserOpportunity:
    """Create or refresh a saved record (idempotent)."""
    record = get_user_opportunity(db, user_id, opportunity_id)
    if record is None:
        record = UserOpportunity(
            user_id=user_id,
            opportunity_id=opportunity_id,
            status=TRACKING_SAVED,
            tracking_enabled=False,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
    return record


def set_tracking(
    db: Session, user_id: int, opportunity_id: int, enabled: bool
) -> Optional[UserOpportunity]:
    record = get_user_opportunity(db, user_id, opportunity_id)
    if record is None:
        if not enabled:
            return None
        record = save_opportunity(db, user_id, opportunity_id)
    record.tracking_enabled = enabled
    db.commit()
    db.refresh(record)
    return record


def set_status(
    db: Session, user_id: int, opportunity_id: int, status: str
) -> Optional[UserOpportunity]:
    record = get_user_opportunity(db, user_id, opportunity_id)
    if record is None:
        return None
    record.status = status
    db.commit()
    db.refresh(record)
    return record


def unsave_opportunity(
    db: Session, user_id: int, opportunity_id: int
) -> bool:
    record = get_user_opportunity(db, user_id, opportunity_id)
    if record is None:
        return False
    db.delete(record)
    db.commit()
    return True


def list_user_opportunities(
    db: Session,
    user_id: int,
    *,
    status: Optional[str] = None,
    tracking_only: bool = False,
) -> list[tuple[UserOpportunity, Opportunity]]:
    """Return the user's saved opportunities with their opportunity rows.

    Only published/verified opportunities are included; expired/draft records
    are hidden from the personal feed (their lifecycle is Phase 6 gated).
    """
    query = (
        select(UserOpportunity, Opportunity)
        .join(Opportunity, Opportunity.id == UserOpportunity.opportunity_id)
        .where(
            UserOpportunity.user_id == user_id,
            Opportunity.lifecycle_status.in_(VISIBLE_LIFECYCLES),
        )
    )
    if status:
        query = query.where(UserOpportunity.status == status)
    if tracking_only:
        query = query.where(UserOpportunity.tracking_enabled.is_(True))
    rows = db.execute(query).all()
    return [(row[0], row[1]) for row in rows]


def list_tracked_user_ids(db: Session, opportunity_id: int) -> list[int]:
    """Users actively tracking an opportunity (Phase 7 change/deadline alerts)."""
    return list(
        db.scalars(
            select(UserOpportunity.user_id).where(
                UserOpportunity.opportunity_id == opportunity_id,
                UserOpportunity.tracking_enabled.is_(True),
            )
        ).all()
    )


def list_all_user_records_for_opportunity(
    db: Session, opportunity_id: int
) -> list[UserOpportunity]:
    """Every user record referencing an opportunity (callback/monitor use)."""
    return list(
        db.scalars(
            select(UserOpportunity).where(
                UserOpportunity.opportunity_id == opportunity_id
            )
        ).all()
    )


def count_user_opportunities(db: Session, user_id: int) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(UserOpportunity)
            .where(UserOpportunity.user_id == user_id)
        )
        or 0
    )