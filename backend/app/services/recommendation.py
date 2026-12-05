"""Deterministic recommendation engine.

Ranks opportunities for a profile using a transparent 0-100 match score.
The engine is the single source of truth for ranking/filtering and reuses
the eligibility engine for status determination. No LLM involvement.
"""

from datetime import date
from typing import Optional

from app.repositories import opportunities as repo
from app.services import normalization as norm
from app.services.eligibility import (
    ELIGIBLE,
    NOT_APPLICABLE,
    NOT_ELIGIBLE,
    MATCHED,
    evaluate_eligibility,
)

# ---------------------------------------------------------------------------
# Weights (centralised)
# ---------------------------------------------------------------------------

WEIGHTS = {
    "income": 25,
    "education_level": 20,
    "state": 15,
    "academic_percentage": 15,
    "course": 10,
    "institution_type": 5,
    "age": 5,
    "other": 5,
}

#: Criterion name -> weight key. "percentage" maps to academic_percentage.
_NAMED_CRITERIA = {
    "income": "income",
    "education_level": "education_level",
    "state": "state",
    "percentage": "academic_percentage",
    "course": "course",
    "institution_type": "institution_type",
    "age": "age",
}

#: Criteria that share the single "other" weight pool.
_OTHER_CRITERIA = ("district", "category", "gender")

DEFAULT_LIMIT = 10

#: Deterministic order used to render explanations.
CRITERION_ORDER = (
    "income",
    "education_level",
    "state",
    "district",
    "course",
    "institution_type",
    "category",
    "gender",
    "percentage",
    "age",
)

#: Purpose -> preferred opportunity types (used when no explicit type filter).
PURPOSE_TYPE_MAP = {
    "research": ("fellowship", "grant"),
    "tuition_fees": ("scholarship", "government_scheme"),
}

_ABROAD_MARKERS = ("abroad", "foreign", "overseas")


def match_level(score: int) -> str:
    """Map a match score to a qualitative label."""
    if score >= 90:
        return "excellent"
    if score >= 75:
        return "strong"
    if score >= 60:
        return "moderate"
    return "low"


def calculate_match_score(criteria: dict) -> int:
    """Compute a normalised 0-100 score from criterion states.

    Only applicable criteria contribute. A "matched" criterion earns its
    weight; "missing" and "failed" earn nothing. Criteria in the "other"
    pool (district/category/gender) share a single weight that is split
    evenly among whichever of them are applicable.
    """
    earned = 0.0
    total = 0.0
    other_applicable = 0
    other_matched = 0

    for criterion, state in criteria.items():
        if state == NOT_APPLICABLE:
            continue
        weight_key = _NAMED_CRITERIA.get(criterion)
        if weight_key:
            weight = WEIGHTS[weight_key]
            total += weight
            if state == MATCHED:
                earned += weight
        elif criterion in _OTHER_CRITERIA:
            other_applicable += 1
            if state == MATCHED:
                other_matched += 1

    if other_applicable:
        total += WEIGHTS["other"]
        earned += WEIGHTS["other"] * (other_matched / other_applicable)

    if total == 0:
        # No applicable criteria: the opportunity imposes no restriction.
        return 100
    return int(round((earned / total) * 100))


def _resolve_types(
    opportunity_types: Optional[list[str]], purpose: Optional[str]
) -> Optional[set]:
    """Combine explicit opportunity types and purpose-derived types."""
    types: set = set()
    if opportunity_types:
        types.update(t for t in opportunity_types if t)
    if purpose:
        types.update(PURPOSE_TYPE_MAP.get(purpose, ()))
    return types or None


def _matches_destination(opportunity, study_destination: Optional[str]) -> bool:
    """Filter opportunities by study destination where the course encodes it."""
    if not study_destination:
        return True
    destination = str(study_destination).strip().lower()
    course = norm.normalize_text(getattr(opportunity, "course", None))
    is_abroad = any(marker in course for marker in _ABROAD_MARKERS)
    if destination == "abroad":
        return is_abroad
    if destination in ("india", "domestic", "within india"):
        return not is_abroad
    return True


def _build_recommendation(opportunity, eligibility, score: int) -> dict:
    """Build the public recommendation record for one opportunity."""
    explanations = [
        eligibility.messages[criterion]
        for criterion in CRITERION_ORDER
        if criterion in eligibility.messages
    ]
    if eligibility.status != ELIGIBLE:
        explanations.append(
            "Some information is missing, so final eligibility cannot yet be determined."
        )
    return {
        "opportunity_id": opportunity.id,
        "name": opportunity.name,
        "type": opportunity.type,
        "provider": opportunity.provider,
        "eligibility_status": eligibility.status,
        "match_score": score,
        "match_level": match_level(score),
        "matched_criteria": eligibility.matched_criteria,
        "missing_information": eligibility.missing_information,
        "failed_criteria": eligibility.failed_criteria,
        "explanations": explanations,
        "benefit": opportunity.benefit,
        "deadline": opportunity.deadline,
        "application_url": opportunity.application_url,
    }


def _sort_key(item: dict) -> tuple:
    """Rank: eligible before potentially eligible; higher score first;
    opportunities with a deadline before those without; earlier deadline
    first; id as a stable tie-breaker."""
    rank = 0 if item["eligibility_status"] == ELIGIBLE else 1
    return (
        rank,
        -item["match_score"],
        item["deadline"] is None,
        item["deadline"] or date.max,
        item["opportunity_id"],
    )


def generate_recommendations(
    db,
    profile,
    opportunity_types: Optional[list] = None,
    purpose: Optional[str] = None,
    study_destination: Optional[str] = None,
    limit: int = DEFAULT_LIMIT,
) -> tuple[list[dict], int]:
    """Return (top recommendations, total found) for a profile.

    Only active, non-expired opportunities are considered. Not-eligible
    opportunities are excluded. Optional filters narrow the search before
    scoring.
    """
    type_filter = _resolve_types(opportunity_types, purpose)
    today = date.today()

    recommendations: list[dict] = []
    for opportunity in repo.list_active_opportunities(db):
        if opportunity.deadline is not None and opportunity.deadline < today:
            continue
        if type_filter is not None and opportunity.type not in type_filter:
            continue
        if not _matches_destination(opportunity, study_destination):
            continue

        eligibility = evaluate_eligibility(profile, opportunity)
        if eligibility.status == NOT_ELIGIBLE:
            continue

        score = calculate_match_score(eligibility.criteria)
        recommendations.append(_build_recommendation(opportunity, eligibility, score))

    recommendations.sort(key=_sort_key)
    total_found = len(recommendations)
    return recommendations[:limit], total_found

def get_candidate_additional_requirements(
    db,
    profile,
    opportunity_types: Optional[list] = None,
    purpose: Optional[str] = None,
    study_destination: Optional[str] = None,
) -> dict:
    """Return consistent additional requirements from relevant opportunities.

    Uses the same filters as generate_recommendations().
    Conflicting definitions for the same key are ignored to avoid asking
    ambiguous questions.
    """
    type_filter = _resolve_types(opportunity_types, purpose)
    today = date.today()

    configurations = {}

    for opportunity in repo.list_active_opportunities(db):
        if opportunity.deadline is not None and opportunity.deadline < today:
            continue

        if type_filter is not None and opportunity.type not in type_filter:
            continue

        if not _matches_destination(opportunity, study_destination):
            continue

        eligibility = evaluate_eligibility(profile, opportunity)
        if eligibility.status == NOT_ELIGIBLE:
            continue

        requirements = getattr(opportunity, "additional_requirements", None)
        if not isinstance(requirements, dict):
            continue

        for key, config in requirements.items():
            if not isinstance(config, dict):
                continue

            configurations.setdefault(key, []).append(config)

    # Only return definitions that agree across all relevant opportunities.
    return {
        key: entries[0]
        for key, entries in configurations.items()
        if all(entry == entries[0] for entry in entries)
    }

