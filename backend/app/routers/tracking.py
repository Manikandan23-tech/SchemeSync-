"""Tracking endpoints: save / track / untrack opportunities (Phase 7).

User identity is the existing ``profile_id`` (the only authentication in the
system). Every endpoint requires a valid user id so personal feeds are isolated;
nothing is ever shared across users.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TRACKING_STATUSES
from app.notifications import notification_rules as rules
from app.repositories import opportunities as opportunity_repo
from app.repositories import profiles as profile_repo
from app.repositories import tracking as repo
from app.schemas import (
    TrackedOpportunityDetail,
    TrackedOpportunityListResponse,
    TrackedOpportunityStatusRequest,
    TrackingUpdateResponse,
)

router = APIRouter(tags=["Tracking"])


def _require_profile(db: Session, user_id: int) -> None:
    if profile_repo.get_profile(db, user_id) is None:
        raise HTTPException(status_code=404, detail="Profile not found")


def _require_opportunity(
    db: Session, opportunity_id: int
) -> None:
    if opportunity_repo.get_opportunity(db, opportunity_id) is None:
        raise HTTPException(status_code=404, detail="Opportunity not found")


def _to_detail(record, opportunity) -> TrackedOpportunityDetail:
    days_remaining = None
    if opportunity.deadline is not None:
        days_remaining = (opportunity.deadline - date.today()).days
    bucket = rules.deadline_bucket(days_remaining) if days_remaining is not None else "later"
    return TrackedOpportunityDetail(
        opportunity_id=opportunity.id,
        name=opportunity.name,
        type=opportunity.type,
        provider=opportunity.provider,
        status=record.status,
        tracking_enabled=record.tracking_enabled,
        deadline=opportunity.deadline,
        deadline_bucket=bucket,
        deadline_label=rules.deadline_bucket_label(bucket),
        days_remaining=days_remaining,
        saved_at=record.saved_at,
        updated_at=record.updated_at,
        description=opportunity.description or "",
        benefit=opportunity.benefit,
        application_url=opportunity.application_url,
        official_source=opportunity.official_source,
        source_url=opportunity.source_url,
    )


@router.get("/api/my-opportunities", response_model=TrackedOpportunityListResponse)
def list_my_opportunities(
    user_id: int = Query(..., description="Profile id of the signed-in user"),
    status: str = Query(default=None, description="Filter by user status"),
    tracking_only: bool = Query(default=False, description="Only tracking-enabled items"),
    db: Session = Depends(get_db),
):
    """List opportunities the user saved, optionally filtered + tracked-only."""
    _require_profile(db, user_id)
    if status and status not in TRACKING_STATUSES:
        raise HTTPException(status_code=422, detail="Unknown status filter")
    rows = repo.list_user_opportunities(
        db, user_id, status=status, tracking_only=tracking_only
    )
    items = [_to_detail(record, opportunity) for record, opportunity in rows]
    return TrackedOpportunityListResponse(items=items, total=len(items))


@router.get("/api/my-opportunities/dashboard", response_model=TrackedOpportunityListResponse)
def my_opportunities_dashboard(
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Compact feed for the dashboard: tracked items with deadlines first."""
    _require_profile(db, user_id)
    rows = repo.list_user_opportunities(db, user_id, tracking_only=True)
    items = [_to_detail(record, opportunity) for record, opportunity in rows]
    items.sort(
        key=lambda item: (item.days_remaining is None, item.days_remaining or 0)
    )
    return TrackedOpportunityListResponse(items=items[:20], total=len(items))


@router.post(
    "/api/my-opportunities/{opportunity_id}/save",
    response_model=TrackingUpdateResponse,
    status_code=201,
)
def save_opportunity(
    opportunity_id: int,
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Save an opportunity to the user's list (idempotent)."""
    _require_profile(db, user_id)
    _require_opportunity(db, opportunity_id)
    record = repo.save_opportunity(db, user_id, opportunity_id)
    return TrackingUpdateResponse(
        user_id=user_id,
        opportunity_id=opportunity_id,
        status=record.status,
        tracking_enabled=record.tracking_enabled,
        message="Opportunity saved.",
    )


@router.delete(
    "/api/my-opportunities/{opportunity_id}/save",
    response_model=TrackingUpdateResponse,
)
def unsave_opportunity(
    opportunity_id: int,
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Remove an opportunity from the user's list (idempotent)."""
    _require_profile(db, user_id)
    existed = repo.unsave_opportunity(db, user_id, opportunity_id)
    return TrackingUpdateResponse(
        user_id=user_id,
        opportunity_id=opportunity_id,
        status="unsaved",
        tracking_enabled=False,
        message="Opportunity removed." if existed else "Opportunity was not saved.",
    )


@router.post(
    "/api/my-opportunities/{opportunity_id}/track",
    response_model=TrackingUpdateResponse,
)
def track_opportunity(
    opportunity_id: int,
    user_id: int = Query(...),
    enabled: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    """Start (or stop) monitoring an opportunity for deadline/change alerts."""
    _require_profile(db, user_id)
    _require_opportunity(db, opportunity_id)
    record = repo.set_tracking(db, user_id, opportunity_id, enabled)
    if record is None:
        raise HTTPException(
            status_code=404, detail="Save the opportunity before tracking it."
        )
    return TrackingUpdateResponse(
        user_id=user_id,
        opportunity_id=opportunity_id,
        status=record.status,
        tracking_enabled=record.tracking_enabled,
        message="Tracking enabled." if enabled else "Tracking disabled.",
    )


@router.put(
    "/api/my-opportunities/{opportunity_id}/status",
    response_model=TrackingUpdateResponse,
)
def update_status(
    opportunity_id: int,
    payload: TrackedOpportunityStatusRequest,
    user_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Update the user's own application status (never assumed by the system)."""
    _require_profile(db, user_id)
    if payload.status not in TRACKING_STATUSES:
        raise HTTPException(status_code=422, detail="Unknown user status")
    record = repo.set_status(db, user_id, opportunity_id, payload.status)
    if record is None:
        raise HTTPException(
            status_code=404, detail="Save the opportunity before setting a status."
        )
    return TrackingUpdateResponse(
        user_id=user_id,
        opportunity_id=opportunity_id,
        status=record.status,
        tracking_enabled=record.tracking_enabled,
        message=f"Status set to {payload.status}.",
    )