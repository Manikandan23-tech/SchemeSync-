"""Knowledge question answer pipeline (Phase 5).

Turns a classified knowledge question into a grounded answer by:

  1. resolving the target opportunity (by name or session topic)
  2. retrieving verified chunks (hybrid semantic + keyword, metadata filtered)
  3. evaluating eligibility through the deterministic engine (when self-referenced)
  4. generating a conservative, source-cited answer

Everything is deterministic and works without any LLM key. If an LLM is
configured it may only rephrase the deterministic answer; citations always
come from the retrieval layer.
"""

import re
from typing import Optional

from sqlalchemy.orm import Session

from app.rag import generator, query_classifier
from app.rag.retriever import RetrievalResult, retrieve
from app.repositories import opportunities as opportunity_repo
from app.services import eligibility
from app.services.eligibility import EligibilityResult

#: Kind -> preferred document section for retrieval (improves precision).
_SECTION_HINTS = {
    query_classifier.DOCUMENT: "Documents Required",
    query_classifier.DEADLINE: "Deadline",
    query_classifier.BENEFIT: "Benefits",
    query_classifier.APPLICATION: "Application Process",
    query_classifier.ELIGIBILITY: "Eligibility",
    query_classifier.INELIGIBILITY: "Eligibility",
}


def _find_opportunity(db: Session, name: Optional[str]):
    """Return an active Opportunity by exact name or via the topic alias."""
    if not name:
        return None
    candidates = opportunity_repo.list_active_opportunities(db)
    normalized = name.strip().lower()
    for candidate in candidates:
        if candidate.name.lower() == normalized:
            return candidate
    return None


def _retrieve_for(
    db: Session,
    query: str,
    opportunity,
    section_hint: Optional[str],
) -> list[RetrievalResult]:
    opportunity_id = opportunity.id if opportunity else None
    chunks = retrieve(
        db,
        query,
        opportunity_id=opportunity_id,
        section=section_hint,
        top_k=3,
    )
    if not chunks and section_hint:
        chunks = retrieve(db, query, opportunity_id=opportunity_id, top_k=3)
    return chunks


_RE_SPLIT_COMPARE = re.compile(
    r"(?:\s*(?:vs\.?|versus|and|such as|like)\s*|\bcompare\b)", re.I
)


def _comparison_pair(db: Session, message: str, classification):
    """Return the two opportunities being compared."""
    if classification.opportunity_name and _find_opportunity(db, classification.opportunity_name):
        primary = _find_opportunity(db, classification.opportunity_name)
        candidates = opportunity_repo.list_active_opportunities(db)
        secondary = next((c for c in candidates if c.id != primary.id), None)
        return primary, secondary
    parts = [
        part.strip().strip(",.")
        for part in _RE_SPLIT_COMPARE.split(message)
        if part.strip() and len(part.strip()) > 2
    ][:2]
    left = _find_opportunity(db, parts[0]) if parts else None
    right = _find_opportunity(db, parts[1]) if len(parts) > 1 else None
    if left and not right:
        candidates = opportunity_repo.list_active_opportunities(db)
        right = next((c for c in candidates if c.id != left.id), None)
    return left, right


def answer_knowledge_question(
    db: Session,
    classification,
    user_message: str,
    profile: dict,
) -> Optional[dict]:
    """Produce a grounded answer for a classified knowledge question.

    Returns None when the classification is not a knowledge kind (the caller
    should then handle the message with the normal conversational flow).
    """
    if not query_classifier.is_knowledge_kind(classification.kind):
        return None

    kind = classification.kind

    if kind == query_classifier.COMPARISON:
        left, right = _comparison_pair(db, user_message, classification)
        chunks_by_opportunity = {}
        for opportunity in (left, right):
            if opportunity is None:
                continue
            chunks_by_opportunity[opportunity.name] = _retrieve_for(
                db, user_message, opportunity, None
            )
        return generator.comparison_answer(left, right, chunks_by_opportunity)

    opportunity = None
    if classification.opportunity_name:
        opportunity = _find_opportunity(db, classification.opportunity_name)

    section_hint = _SECTION_HINTS.get(kind)
    chunks = _retrieve_for(db, user_message, opportunity, section_hint)

    evaluation: Optional[EligibilityResult] = None
    if kind in (query_classifier.ELIGIBILITY, query_classifier.INELIGIBILITY):
        if opportunity is not None and classification.is_self_eligibility and profile:
            evaluation = eligibility.evaluate_eligibility(profile, opportunity)

    answer = generator.generate_answer(
        classification,
        opportunity,
        chunks,
        evaluation=evaluation,
    )
    llm_answer = generator.answer_with_llm(
        user_message, answer, opportunity, chunks, evaluation
    )
    if llm_answer is not None:
        answer = llm_answer

    answer["opportunity_id"] = opportunity.id if opportunity else None
    answer["topic"] = opportunity.name if opportunity else None
    return answer


def topic_display_name(db: Session, topic: Optional[str]) -> Optional[str]:
    """Return a canonical stored topic name (or None)."""
    if not topic:
        return None
    opportunity = _find_opportunity(db, topic)
    return opportunity.name if opportunity else topic