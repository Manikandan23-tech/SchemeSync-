"""Data-access functions for opportunities."""

from typing import Optional

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Opportunity, VISIBLE_LIFECYCLES


def _apply_filters(
    query: Select,
    opp_type: Optional[str] = None,
    state: Optional[str] = None,
    education_level: Optional[str] = None,
) -> Select:
    if opp_type:
        query = query.where(Opportunity.type == opp_type)
    if state:
        query = query.where(Opportunity.state == state)
    if education_level:
        query = query.where(Opportunity.education_level.contains(education_level))
    return query


def get_opportunity(db: Session, opportunity_id: int) -> Optional[Opportunity]:
    """Return a single opportunity by id or None."""
    return db.get(Opportunity, opportunity_id)


def get_public_opportunity(db: Session, opportunity_id: int) -> Optional[Opportunity]:
    """Return an opportunity only when it is published/verified for students."""
    opportunity = get_opportunity(db, opportunity_id)
    if opportunity is None or opportunity.lifecycle_status not in VISIBLE_LIFECYCLES:
        return None
    return opportunity


def list_active_opportunities(db: Session) -> list[Opportunity]:
    """Return all published/verified opportunities in a single query.

    Phase 6 gates everything student-facing on the content lifecycle;
    draft/unpublished records never reach recommendations or retrieval.
    """
    return list(
        db.scalars(
            select(Opportunity).where(
                Opportunity.status.is_(True),
                Opportunity.lifecycle_status.in_(VISIBLE_LIFECYCLES),
            )
        ).all()
    )


def list_opportunities(
    db: Session,
    opp_type: Optional[str] = None,
    state: Optional[str] = None,
    education_level: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Opportunity], int]:
    """Return a page of published opportunities and the total count."""
    base = select(Opportunity).where(
        Opportunity.status.is_(True),
        Opportunity.lifecycle_status.in_(VISIBLE_LIFECYCLES),
    )
    filtered = _apply_filters(base, opp_type, state, education_level)

    total = db.scalar(select(func.count()).select_from(filtered.subquery())) or 0
    items = db.scalars(
        filtered.order_by(Opportunity.deadline.is_(None), Opportunity.deadline, Opportunity.id).offset(
            (page - 1) * page_size
        ).limit(page_size)
    ).all()

    return list(items), total


def create_opportunity(db: Session, data: dict) -> Opportunity:
    """Create a new opportunity."""
    opportunity = Opportunity(**data)
    db.add(opportunity)
    db.commit()
    db.refresh(opportunity)
    return opportunity