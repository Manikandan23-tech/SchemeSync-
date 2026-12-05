
"""Knowledge query classification.

Decides whether a user message is a knowledge-base question and, if so, which
kind of answer it needs. Classification is deterministic (rule-based) so the
whole pipeline is testable and works without an LLM key.

Only messages with an explicit knowledge intent are routed to RAG. Messages
such as "find scholarships for me" are left to the Phase 4/Phase 3 flow.
"""

import re
from dataclasses import dataclass
from typing import Optional

from app.repositories import opportunities as opportunity_repo
from app.services.normalization import normalize_text

# Intent kinds
NONE = "none"
RECOMMENDATION = "recommendation_question"
ELIGIBILITY = "eligibility_question"
INELIGIBILITY = "ineligibility_question"
BENEFIT = "benefit_question"
DOCUMENT = "document_question"
DEADLINE = "deadline_question"
APPLICATION = "application_question"
PROVIDER = "provider_question"
COMPARISON = "comparison_question"
GENERAL = "general_information"

_KNOWLEDGE_KINDS = (
    ELIGIBILITY,
    INELIGIBILITY,
    BENEFIT,
    DOCUMENT,
    DEADLINE,
    APPLICATION,
    PROVIDER,
    COMPARISON,
    GENERAL,
)

_RE_COMPARE = re.compile(
    r"\b(compare|comparison|difference between|vs\.?|versus)\b", re.I
)

_RE_RECOMMEND = re.compile(
    r"\b(find|show|recommend|recommendations?|list|search|need|want|looking for)\b",
    re.I,
)

_RE_DEADLINE = re.compile(
    r"\b(deadline|due date|last date|closing date|closing|when.*(apply|submit)|expires?|expiry)\b",
    re.I,
)

_RE_BENEFIT = re.compile(
    r"\b(benefit|benefits|amount|how much (money|financial|tuition)|financial assistance|"
    r"stipend|scholarship amount|renewal|coverage|covers?)\b",
    re.I,
)

_RE_DOCUMENT = re.compile(
    r"\b(documents?|documentation|certificates?|proof|papers|what (all )?do i (need|require|submit|provide)|"
    r"required papers|attachments?|testimonials?)\b",
    re.I,
)

_RE_APPLICATION = re.compile(
    r"\b(how (do|to|can) (i )?(apply|submit|register)|application process|apply online|"
    r"where (do|to|can)|how to get)\b",
    re.I,
)

_RE_PROVIDER = re.compile(
    r"\b(who (provides?|offers?|gives?|runs?|funds?)|provider|by whom|which (body|organisation|organization)|"
    r"which government|conducted by)\b",
    re.I,
)

_RE_ELIGIBLE = re.compile(
    r"\b(eligible|eligibility|qualified|qualify|am i (eligible|qualified)|do i qualify|"
    r"available for|can i apply)\b",
    re.I,
)

_RE_NOT_ELIGIBLE = re.compile(
    r"\b(not eligible|why (am )?i (am )?not|why not|don't i qualify|ineligible|rejected)\b",
    re.I,
)

_RE_SELF = re.compile(
    r"\b(i am|i'm|am i|will i|do i|my |i have|i got)\b",
    re.I,
)

_RE_GENERAL = re.compile(
    r"\b(what|how|why|when|who|explain|describe|tell me about)\b",
    re.I,
)

_RE_OPPORTUNITY_REFERENCE = re.compile(
    r"\b(this (scholarship|scheme|loan|fellowship|grant|opportunity)|"
    r"that (scholarship|scheme|loan|fellowship|grant|opportunity)|"
    r"the (scholarship|scheme|loan|fellowship|grant|opportunity))\b",
    re.I,
)


@dataclass
class Classification:
    """Result of knowledge query classification."""

    kind: str
    opportunity_name: Optional[str] = None
    is_self_eligibility: bool = False


def _extract_opportunity_name(
    db, message: str, topic: Optional[str]
) -> Optional[str]:
    """Resolve an opportunity name from the message or session topic."""
    normalized = normalize_text(message)

    if _RE_OPPORTUNITY_REFERENCE.search(normalized):
        return topic or None

    opportunities = opportunity_repo.list_active_opportunities(db)

    for opportunity in opportunities:
        name = normalize_text(opportunity.name)
        if name and len(name) >= 3 and name in normalized:
            return opportunity.name

    for opportunity in opportunities:
        for alias in (opportunity.provider, opportunity.type):
            alias_normalized = normalize_text(alias)
            if (
                alias_normalized
                and len(alias_normalized) >= 3
                and f" {alias_normalized} " in f" {normalized} "
            ):
                return opportunity.name

    if topic:
        for opportunity in opportunities:
            if normalize_text(opportunity.name) == normalize_text(topic):
                return opportunity.name

    return None


def classify(
    db, message: str, topic: Optional[str] = None
) -> Classification:
    """Classify a message into a knowledge intent (or ``none``)."""
    normalized = normalize_text(message)

    opportunity_name = (
        _extract_opportunity_name(db, normalized, topic) or topic
    )

    if _RE_COMPARE.search(message):
        return Classification(COMPARISON, opportunity_name)

    if _RE_NOT_ELIGIBLE.search(message):
        return Classification(INELIGIBILITY, opportunity_name)

    if _RE_ELIGIBLE.search(message):
        # Broad scholarship searches should use the recommendation engine.
        broad_search = (
            not opportunity_name
            and re.search(
                r"\b(what|which)\b.*\b(scholarships?|schemes?|loans?|fellowships?|grants?)\b",
                normalized,
            )
        )

        if broad_search:
            return Classification(NONE)

        return Classification(
            ELIGIBILITY,
            opportunity_name,
            bool(_RE_SELF.search(message)),
        )

    if _RE_DOCUMENT.search(message):
        return Classification(DOCUMENT, opportunity_name)

    if _RE_DEADLINE.search(message):
        return Classification(DEADLINE, opportunity_name)

    if _RE_BENEFIT.search(message):
        return Classification(BENEFIT, opportunity_name)

    if _RE_APPLICATION.search(message):
        return Classification(APPLICATION, opportunity_name)

    if _RE_PROVIDER.search(message):
        return Classification(PROVIDER, opportunity_name)

    if _RE_RECOMMEND.search(message):
        return Classification(NONE)

    if _RE_GENERAL.search(message):
        return Classification(GENERAL, opportunity_name)

    return Classification(NONE)


def is_knowledge_kind(kind: str) -> bool:
    """True when a classification should be routed to the RAG pipeline."""
    return kind in _KNOWLEDGE_KINDS
