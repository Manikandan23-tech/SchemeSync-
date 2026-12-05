"""Duplicate detection against known opportunities and other discoveries."""

import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.discovery import constants
from app.models import Discovery, Opportunity, VISIBLE_LIFECYCLES
from app.services.normalization import normalize_text

_NAME_SIMILARITY_THRESHOLD = 0.55
_DESCRIPTION_OVERLAP_THRESHOLD = 0.35


def _normalize(value: Optional[str]) -> str:
    return normalize_text(value or "")


def _name_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    words_a = set(_normalize(a).split())
    words_b = set(_normalize(b).split())
    if not words_a or not words_b:
        return 0.0
    return len(words_a & words_b) / max(len(words_a), len(words_b))


def _description_overlap(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    tokens_a = set(re.findall(r"[a-z0-9]+", _normalize(a)))
    tokens_b = set(re.findall(r"[a-z0-9]+", _normalize(b)))
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / max(len(tokens_a), len(tokens_b))


def _same_provider(a: Optional[str], b: Optional[str]) -> bool:
    if not a or not b:
        return True  # unknown provider does not rule a duplicate out
    return _name_similarity(a, b) >= 0.5


def find_duplicate_opportunity(
    db: Session, fields: dict
) -> Optional[Opportunity]:
    """Return the most similar published opportunity, or None."""
    best = None
    best_score = 0.0
    for opportunity in db.scalars(
        select(Opportunity).where(
            Opportunity.lifecycle_status.in_(VISIBLE_LIFECYCLES)
        )
    ).all():
        name_score = _name_similarity(fields.get("name", ""), opportunity.name)
        desc_score = _description_overlap(
            fields.get("description", ""), opportunity.description or ""
        )
        score = max(name_score, desc_score)
        if score < _NAME_SIMILARITY_THRESHOLD:
            continue
        if not _same_provider(fields.get("provider"), opportunity.provider):
            continue
        if score > best_score:
            best_score = score
            best = opportunity
    return best


def find_duplicate_discovery(
    db: Session,
    source_id: Optional[int],
    content_hash: str,
    source_url: str,
    *,
    exclude: Optional[int] = None,
) -> Optional[Discovery]:
    """Return an earlier discovery with the same content or URL."""
    query = select(Discovery).where(Discovery.content_hash == content_hash)
    if source_id is not None:
        query = query.where(Discovery.source_id == source_id)
    for discovery in db.scalars(query).all():
        if exclude is not None and discovery.id == exclude:
            continue
        if discovery.source_url == source_url:
            return discovery
        return discovery
    return None