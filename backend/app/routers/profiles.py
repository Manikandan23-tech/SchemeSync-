"""User profile endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories import profiles as repo
from app.schemas import ProfileCreate, ProfileResponse, ProfileUpdate

router = APIRouter(tags=["Profiles"])


@router.post("/api/profiles", response_model=ProfileResponse, status_code=201)
def create_profile(
    payload: ProfileCreate, db: Session = Depends(get_db)
) -> ProfileResponse:
    """Create a new user profile. Recommendations are NOT calculated here."""
    profile = repo.create_profile(db, payload.model_dump(exclude_unset=True))
    return ProfileResponse.model_validate(profile)


@router.get("/api/profiles/{profile_id}", response_model=ProfileResponse)
def get_profile(profile_id: int, db: Session = Depends(get_db)) -> ProfileResponse:
    """Return a stored user profile."""
    profile = repo.get_profile(db, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return ProfileResponse.model_validate(profile)


@router.put("/api/profiles/{profile_id}", response_model=ProfileResponse)
def update_profile(
    profile_id: int,
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Update an existing user profile (partial updates allowed)."""
    profile = repo.get_profile(db, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    updated = repo.update_profile(db, profile, payload.model_dump(exclude_unset=True))
    return ProfileResponse.model_validate(updated)