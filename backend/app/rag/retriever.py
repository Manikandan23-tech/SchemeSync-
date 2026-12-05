"""Hybrid retrieval over the knowledge base.

Combines:
  - semantic similarity (cosine over chunk embeddings)
  - keyword matching (token/Jaccard overlap)
  - metadata filtering (opportunity, section)

Returns chunk results with a combined score, metadata for citations and any
staleness signal.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.rag import embedding_service, vector_search
from app.repositories import knowledge as knowledge_repo


@dataclass
class RetrievalResult:
    """A retrieved chunk with its provenance and score."""

    chunk_id: int
    document_id: int
    opportunity_id: Optional[int]
    content: str
    section: Optional[str]
    page_number: Optional[int]
    title: str
    source_name: Optional[str]
    source_url: Optional[str]
    last_verified: Optional[date]
    score: float
    semantic_score: float = 0.0
    keyword_score: float = 0.0
    is_stale: bool = False

    def metadata(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "opportunity_id": self.opportunity_id,
            "title": self.title,
            "section": self.section,
            "page_number": self.page_number,
            "source_name": self.source_name,
            "source_url": self.source_url,
            "last_verified": self.last_verified.isoformat() if self.last_verified else None,
        }


def _is_stale(last_verified: Optional[date], stale_days: int) -> bool:
    if last_verified is None:
        return True
    return (date.today() - last_verified).days > stale_days


def _semantic_scores(
    query_vector: list[float], chunks: list
) -> dict[int, float]:
    scores = {}
    for chunk in chunks:
        embedding = chunk.embedding or []
        if embedding:
            scores[chunk.id] = vector_search.cosine_similarity(query_vector, embedding)
        else:
            scores[chunk.id] = 0.0
    return scores


def retrieve(
    db: Session,
    query: str,
    opportunity_id: Optional[int] = None,
    section: Optional[str] = None,
    top_k: Optional[int] = None,
    include_stale: bool = True,
) -> list[RetrievalResult]:
    """Hybrid retrieval with metadata filtering. Sorted best-first."""
    settings = get_settings()
    top_k = top_k or settings.RAG_TOP_K

    chunks = knowledge_repo.list_chunks(
        db, opportunity_id=opportunity_id, section=section, active_only=True
    )
    if not chunks:
        return []

    documents = {
        document.id: document
        for document in knowledge_repo.list_documents(db)
        if document.processing_status == "completed"
    }
    chunks = [chunk for chunk in chunks if chunk.document_id in documents]
    if not chunks:
        return []

    # Prefer the latest verified document version per opportunity so a change
    # approved in Phase 6 supersedes older editions instead of mixing them.
    latest_document_id: dict[Optional[int], int] = {}
    for chunk in chunks:
        current = latest_document_id.get(chunk.opportunity_id)
        if current is None or chunk.document_id > current:
            latest_document_id[chunk.opportunity_id] = chunk.document_id
    chunks = [
        chunk
        for chunk in chunks
        if chunk.document_id == latest_document_id.get(chunk.opportunity_id)
    ]

    query_vector = embedding_service.embed_text(query)
    semantic = _semantic_scores(query_vector, chunks)

    results: list[RetrievalResult] = []
    stale_days = settings.KNOWLEDGE_STALE_DAYS
    for chunk in chunks:
        if not include_stale and _is_stale(documents[chunk.document_id].last_verified, stale_days):
            continue
        keyword = vector_search.keyword_overlap(query, chunk.content)
        combined = 0.6 * semantic[chunk.id] + 0.4 * keyword
        document = documents[chunk.document_id]
        results.append(
            RetrievalResult(
                chunk_id=chunk.id,
                document_id=document.id,
                opportunity_id=chunk.opportunity_id,
                content=chunk.content,
                section=chunk.section,
                page_number=chunk.page_number,
                title=document.title,
                source_name=document.source_name,
                source_url=document.source_url,
                last_verified=document.last_verified,
                score=combined,
                semantic_score=semantic[chunk.id],
                keyword_score=keyword,
                is_stale=_is_stale(document.last_verified, stale_days),
            )
        )

    from app.rag import reranker

    return list(reranker.rerank(query, results))[:top_k]