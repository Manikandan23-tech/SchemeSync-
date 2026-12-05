"""Recommendation endpoints.

The eligibility and match scoring is computed entirely on the backend. The
frontend only submits a profile; it never supplies scores or statuses.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    ProfileBase,
    RecommendationItem,
    RecommendationResponse,
)
from app.services import recommendation

router = APIRouter(tags=["Recommendations"])


@router.post("/api/recommendations", response_model=RecommendationResponse)
def get_recommendations(
    profile: ProfileBase,
    opportunity_types: Optional[List[str]] = Query(default=None),
    purpose: Optional[str] = Query(default=None),
    study_destination: Optional[str] = Query(default=None),
    limit: int = Query(default=recommendation.DEFAULT_LIMIT, ge=1, le=50),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    """Recommend opportunities for a profile (no authentication in V1)."""
    profile_data = profile.model_dump(exclude_unset=True)
    items, total = recommendation.generate_recommendations(
        db,
        profile_data,
        opportunity_types=opportunity_types,
        purpose=purpose,
        study_destination=study_destination,
        limit=limit,
    )
    return RecommendationResponse(
        recommendations=[RecommendationItem(**item) for item in items],
        total_found=total,
    )
