"""Document ingestion into the knowledge base.

Pipeline: extract (PDF/TXT/DOCX/HTML) -> clean -> section-aware chunk ->
embed (in-process or provider) -> store with provenance and status.

Re-uploading identical content (same content hash for an opportunity) skips
processing and reports ``unchanged``. Extraction failures mark the document
``failed`` but never raise past the caller boundary.
"""

from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.rag import chunker, document_loader
from app.rag.embedding_service import embed_texts
from app.repositories import knowledge as knowledge_repo


def _document_type_from_filename(filename: str) -> str:
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    return {"htm": "html"}.get(suffix, suffix)


def ingest_document(
    db: Session,
    *,
    raw: bytes,
    filename: str,
    document_type: Optional[str] = None,
    opportunity_id: Optional[int] = None,
    title: Optional[str] = None,
    source_name: Optional[str] = None,
    source_url: Optional[str] = None,
) -> dict:
    """Extract, chunk and embed a document, storing it with provenance.

    Returns a status dict: ``document_id``, ``chunk_count`` and one of
    ``completed`` / ``failed`` (or ``unchanged`` when the same content was
    already ingested for the opportunity).
    """
    doc_type = (document_type or _document_type_from_filename(filename)).lower()
    content_hash = document_loader.content_hash(raw)

    existing = knowledge_repo.get_document_for_opportunity(
        db, opportunity_id, content_hash
    )
    if existing is not None and existing.processing_status == "completed":
        return {
            "status": "unchanged",
            "document_id": existing.id,
            "chunk_count": 0,
            "message": "Content already ingested; nothing changed.",
        }

    resolved_title = title or filename
    document = knowledge_repo.create_document(
        db,
        {
            "opportunity_id": opportunity_id,
            "title": resolved_title,
            "source_name": source_name or filename,
            "source_url": source_url,
            "document_type": doc_type,
            "processing_status": "processing",
            "content_hash": content_hash,
        },
    )

    try:
        text = document_loader.extract_text(raw, doc_type)
    except document_loader.DocumentExtractionError as exc:
        knowledge_repo.set_document_status(db, document, "failed")
        return {
            "status": "failed",
            "document_id": document.id,
            "chunk_count": 0,
            "message": str(exc),
        }

    chunks = chunker.chunk_document(text)
    if not chunks:
        knowledge_repo.set_document_status(db, document, "failed")
        return {
            "status": "failed",
            "document_id": document.id,
            "chunk_count": 0,
            "message": "No extractable content found in the document.",
        }

    embeddings = embed_texts([piece["content"] for piece in chunks])
    knowledge_repo.delete_chunks(db, document.id)
    knowledge_repo.add_chunks(
        db,
        [
            {
                "document_id": document.id,
                "opportunity_id": opportunity_id,
                "content": piece["content"],
                "embedding": embeddings[index],
                "section": piece.get("section"),
                "page_number": piece.get("page_number"),
            }
            for index, piece in enumerate(chunks)
        ],
    )
    knowledge_repo.update_document(
        db,
        document,
        {"processing_status": "completed", "last_verified": date.today()},
    )
    return {
        "status": "completed",
        "document_id": document.id,
        "chunk_count": len(chunks),
        "message": f"Ingested {len(chunks)} chunks.",
    }