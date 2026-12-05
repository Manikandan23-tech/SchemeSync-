"""Data-access functions for the knowledge base (documents + chunks)."""

from datetime import date
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import KnowledgeChunk, KnowledgeDocument

DOCUMENT_STATUS = ("pending", "processing", "completed", "failed")


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------


def get_document(db: Session, document_id: int) -> Optional[KnowledgeDocument]:
    """Return a knowledge document by id or None."""
    return db.get(KnowledgeDocument, document_id)


def get_document_for_opportunity(
    db: Session, opportunity_id: int, content_hash: Optional[str] = None
) -> Optional[KnowledgeDocument]:
    """Return the newest document for an opportunity, optionally requiring a
    matching content hash so unchanged documents are not re-processed."""
    query = select(KnowledgeDocument).where(
        KnowledgeDocument.opportunity_id == opportunity_id
    )
    if content_hash is not None:
        query = query.where(KnowledgeDocument.content_hash == content_hash)
    return db.scalar(query.order_by(KnowledgeDocument.id.desc()))


def list_documents(db: Session) -> list[KnowledgeDocument]:
    """Return all knowledge documents, newest first."""
    return list(
        db.scalars(
            select(KnowledgeDocument).order_by(KnowledgeDocument.id.desc())
        ).all()
    )


def create_document(db: Session, data: dict) -> KnowledgeDocument:
    """Create a knowledge document."""
    document = KnowledgeDocument(**data)
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


def update_document(db: Session, document: KnowledgeDocument, data: dict) -> KnowledgeDocument:
    """Update fields on an existing document in a single commit."""
    for field, value in data.items():
        setattr(document, field, value)
    db.commit()
    db.refresh(document)
    return document


def set_document_status(
    db: Session, document: KnowledgeDocument, status: str
) -> None:
    document.processing_status = status
    db.commit()


# ---------------------------------------------------------------------------
# Chunks
# ---------------------------------------------------------------------------


def delete_chunks(db: Session, document_id: int) -> None:
    """Remove all chunks belonging to a document."""
    chunk_ids = list(
        db.scalars(
            select(KnowledgeChunk.id).where(
                KnowledgeChunk.document_id == document_id
            )
        ).all()
    )
    for chunk_id in chunk_ids:
        chunk = db.get(KnowledgeChunk, chunk_id)
        if chunk is not None:
            db.delete(chunk)
    if chunk_ids:
        db.commit()


def add_chunks(db: Session, chunks: list[dict]) -> None:
    """Bulk-insert document chunks with embeddings."""
    for data in chunks:
        db.add(KnowledgeChunk(**data))
    db.commit()


def list_chunks(
    db: Session,
    opportunity_id: Optional[int] = None,
    section: Optional[str] = None,
    active_only: bool = True,
) -> list[KnowledgeChunk]:
    """Return chunks matching optional metadata filters.

    ``active_only`` (Phase 6) excludes chunks that were superseded by a newer
    verified document version, so retrieval always uses the latest source.
    """
    query = select(KnowledgeChunk)
    if active_only:
        query = query.where(KnowledgeChunk.active.is_(True))
    if opportunity_id is not None:
        query = query.where(KnowledgeChunk.opportunity_id == opportunity_id)
    if section is not None:
        query = query.where(KnowledgeChunk.section == section)
    return list(db.scalars(query.order_by(KnowledgeChunk.id)).all())


def count_chunks(db: Session) -> int:
    """Return the total number of stored chunks."""
    return len(db.scalars(select(KnowledgeChunk.id)).all())


def latest_verified(db: Session) -> Optional[date]:
    """Return the newest last_verified date across documents (or None)."""
    dates = [
        document.last_verified
        for document in db.scalars(select(KnowledgeDocument)).all()
        if document.last_verified is not None
    ]
    return max(dates) if dates else None