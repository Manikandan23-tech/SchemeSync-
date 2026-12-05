"""Admin endpoints for knowledge-base document ingestion (Phase 5).

Uploads are guarded by the ``X-Admin-Key`` header. When no ``ADMIN_API_KEY``
is configured (or it does not match) uploads are rejected with HTTP 403.
"""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.rag import ingestion
from app.repositories import knowledge as knowledge_repo

router = APIRouter(tags=["Admin"])


def _admin_key(settings, x_admin_key: Optional[str]) -> bool:
    return bool(settings.ADMIN_API_KEY) and x_admin_key == settings.ADMIN_API_KEY


def require_admin(
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
) -> None:
    """FastAPI dependency guarding every admin endpoint."""
    from app.config import get_settings

    if not _admin_key(get_settings(), x_admin_key):
        raise HTTPException(status_code=403, detail="Invalid or missing admin key.")


@router.post("/api/admin/knowledge/upload", status_code=201)
def upload_document(
    file: Optional[UploadFile] = File(default=None),
    opportunity_id: Optional[int] = Form(default=None),
    title: Optional[str] = Form(default=None),
    source_name: Optional[str] = Form(default=None),
    source_url: Optional[str] = Form(default=None),
    _: None = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if file is None or file.filename is None:
        raise HTTPException(status_code=422, detail="A file must be provided.")

    document_type = file.filename.rsplit(".", 1)[-1].lower() if file.filename else None
    result = ingestion.ingest_document(
        db,
        raw=file.file.read(),
        filename=file.filename or "document.txt",
        document_type=document_type,
        opportunity_id=opportunity_id,
        title=title,
        source_name=source_name,
        source_url=source_url,
    )
    document = knowledge_repo.get_document(db, result["document_id"])
    return {
        "status": result["status"],
        "document_id": result["document_id"],
        "file_name": document.title if document else file.filename,
        "chunk_count": result["chunk_count"],
        "message": result["message"],
    }


@router.get("/api/admin/knowledge/documents")
def list_documents(
    _: None = Depends(require_admin),
    db: Session = Depends(get_db),
):
    documents = knowledge_repo.list_documents(db)
    return {
        "documents": [
            {
                "id": document.id,
                "title": document.title,
                "source_name": document.source_name,
                "source_url": document.source_url,
                "document_type": document.document_type,
                "status": document.processing_status,
                "opportunity_id": document.opportunity_id,
                "last_verified": (
                    document.last_verified.isoformat()
                    if document.last_verified
                    else None
                ),
            }
            for document in documents
        ],
        "count": len(documents),
    }