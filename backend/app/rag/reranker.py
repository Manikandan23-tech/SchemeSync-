"""Lightweight reranking of retrieval results.

Re-scores the candidate list by giving small boosts to chunks whose section
matches the query topic and to content that contains exact query terms. Fresh
documents win over stale ones at equal scores. Deterministic and cheap.
"""

import re
from typing import Iterable, Optional

from app.rag import vector_search
from app.rag.retriever import RetrievalResult

#: Query phrase -> preferred section. Improves precision for section-based asks.
_SECTION_HINTS = {
    "document": ["Documents Required"],
    "deadline": ["Deadline", "Last Date to Apply"],
    "application": ["Application Process", "How to Apply"],
    "benefit": ["Benefits", "Scholarship Amount"],
    "provider": ["Provider"],
    "eligibility": ["Eligibility", "Eligibility Criteria"],
}


def _section_boost(query: str, section: Optional[str]) -> float:
    if not section:
        return 0.0
    lowered = query.lower()
    section_lowered = section.lower()
    for keyword, sections in _SECTION_HINTS.items():
        if keyword in lowered and section_lowered in {s.lower() for s in sections}:
            return 0.05
    return 0.0


def _phrase_boost(query: str, content: str) -> float:
    phrases = re.findall(r"[a-z]{4,}", query.lower())
    hits = sum(1 for phrase in phrases if phrase in content.lower())
    if not phrases:
        return 0.0
    return min(0.1, hits / len(phrases))


def rerank(
    query: str,
    results: Iterable[RetrievalResult],
) -> list[RetrievalResult]:
    """Return a re-sorted copy of the retrieval results."""
    ranked = []
    for result in results:
        score = result.score
        score += _section_boost(query, result.section)
        score += _phrase_boost(query, result.content)
        if result.is_stale:
            score -= 0.02
        ranked.append((max(0.0, min(1.0, score)), not result.is_stale, result))
    ranked.sort(key=lambda pair: pair[:2], reverse=True)
    return [result for _, _, result in ranked]