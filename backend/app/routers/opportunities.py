"""Opportunity endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories import opportunities as repo
from app.schemas import OpportunityCreate, OpportunityListResponse, OpportunityResponse

router = APIRouter(tags=["Opportunities"])
MAX_PAGE_SIZE = 100


@router.get("/api/opportunities", response_model=OpportunityListResponse)
def list_opportunities(
    type: Optional[str] = Query(default=None, description="Opportunity type"),
    state: Optional[str] = Query(default=None, description="State"),
    education_level: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
) -> OpportunityListResponse:
    """List opportunities with optional filters and pagination."""
    items, total = repo.list_opportunities(
        db,
        opp_type=type,
        state=state,
        education_level=education_level,
        page=page,
        page_size=page_size,
    )
    total_pages = (total + page_size - 1) // page_size if total else 0
    return OpportunityListResponse(
        items=[OpportunityResponse.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


@router.get("/api/opportunities/{opportunity_id}", response_model=OpportunityResponse)
def get_opportunity(
    opportunity_id: int, db: Session = Depends(get_db)
) -> OpportunityResponse:
    """Return a single published opportunity by id."""
    opportunity = repo.get_public_opportunity(db, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return OpportunityResponse.model_validate(opportunity)


@router.post("/api/opportunities", response_model=OpportunityResponse, status_code=201)
def create_opportunity(
    payload: OpportunityCreate,
    db: Session = Depends(get_db),
) -> OpportunityResponse:
    """Create a new opportunity."""
    data = payload.model_dump()
    if isinstance(data.get("documents"), list):
        data["documents"] = [d.strip() for d in data["documents"] if d and d.strip()]
    opportunity = repo.create_opportunity(db, data)
    return OpportunityResponse.model_validate(opportunity)