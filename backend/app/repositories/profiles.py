"""Data-access functions for user profiles."""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import UserProfile


def list_profiles(db: Session):
    """Return all stored profiles (used by match monitoring)."""
    return list(db.scalars(select(UserProfile).order_by(UserProfile.id)).all())


def get_profile(db: Session, profile_id: int) -> Optional[UserProfile]:
    """Return a single profile by id or None."""
    return db.get(UserProfile, profile_id)


def create_profile(db: Session, data: dict) -> UserProfile:
    """Create a new profile."""
    profile = UserProfile(**data)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def update_profile(db: Session, profile: UserProfile, data: dict) -> UserProfile:
    """Apply partial updates to an existing profile."""
    for key, value in data.items():
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile