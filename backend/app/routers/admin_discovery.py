"""Admin console endpoints for discovery & monitoring (Phase 6).

Source registry management, discovery review (approve/reject/reprocess),
change-review and the audit trail. Everything is guarded by the shared
``X-Admin-Key`` dependency.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.discovery import service
from app.discovery.pipeline import (
    PipelineError,
    approve_change,
    approve_discovery,
    check_source,
    reject_change,
    reject_discovery,
    reprocess_discovery,
)
from app.routers.admin import require_admin

router = APIRouter(tags=["Admin Discovery"])


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    base_url: str
    source_type: str = "html"
    organization: Optional[str] = Field(default=None, max_length=255)
    country: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    allowed_paths: Optional[list[str]] = None
    sitemap_url: Optional[str] = None
    rss_url: Optional[str] = None
    trust_level: int = Field(default=2, ge=1, le=3)
    crawl_frequency_hours: int = Field(default=24, ge=1, le=24 * 30 * 6)


class SourceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=255)
    base_url: Optional[str] = None
    source_type: Optional[str] = None
    organization: Optional[str] = Field(default=None, max_length=255)
    country: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    allowed_paths: Optional[list[str]] = None
    sitemap_url: Optional[str] = None
    rss_url: Optional[str] = None
    trust_level: Optional[int] = Field(default=None, ge=1, le=3)
    crawl_frequency_hours: Optional[int] = Field(default=None, ge=1)
    allowed: Optional[bool] = None
    monitoring_enabled: Optional[bool] = None


def _source_payload(source) -> dict:
    return {
        "id": source.id,
        "name": source.name,
        "base_url": source.base_url,
        "source_type": source.source_type,
        "organization": source.organization,
        "country": source.country,
        "state": source.state,
        "allowed_paths": source.allowed_paths or [],
        "sitemap_url": source.sitemap_url,
        "rss_url": source.rss_url,
        "trust_level": source.trust_level,
        "allowed": source.allowed,
        "monitoring_enabled": source.monitoring_enabled,
        "crawl_frequency_hours": source.crawl_frequency_hours,
        "last_checked": source.last_checked.isoformat() if source.last_checked else None,
        "last_successful_check": (
            source.last_successful_check.isoformat()
            if source.last_successful_check
            else None
        ),
        "last_error": source.last_error,
        "error_count": source.error_count,
        "docs_discovered": source.docs_discovered,
        "docs_changed": source.docs_changed,
        "response_time_ms": source.response_time_ms,
        "health": service.source_health(source),
    }


def _discovery_payload(discovery) -> dict:
    return {
        "id": discovery.id,
        "source_id": discovery.source_id,
        "status": discovery.status,
        "title": discovery.title,
        "source_url": discovery.source_url,
        "fetched_at": discovery.fetched_at.isoformat() if discovery.fetched_at else None,
        "extracted_data": discovery.extracted_data or {},
        "validation_errors": discovery.validation_errors or {},
        "duplicate_of": discovery.duplicate_of,
        "confidence": float(discovery.confidence) if discovery.confidence is not None else None,
        "version": discovery.version,
        "created_at": discovery.created_at.isoformat(),
        "updated_at": discovery.updated_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------


@router.get("/api/admin/sources")
def list_sources(db: Session = Depends(get_db), _: None = Depends(require_admin)):
    sources = service.list_sources(db)
    return {"sources": [_source_payload(source) for source in sources], "count": len(sources)}


@router.post("/api/admin/sources", status_code=201)
def create_source(
    payload: SourceCreate,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    from app.discovery.urls import validate_url

    try:
        validate_url(payload.base_url)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid base URL: {exc}") from exc
    if service.get_source_by_name(db, payload.name):
        raise HTTPException(status_code=409, detail="A source with this name already exists.")
    source = service.create_source(db, payload.model_dump(exclude_none=True))
    return _source_payload(source)


@router.put("/api/admin/sources/{source_id}")
def update_source(
    source_id: int,
    payload: SourceUpdate,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    source = service.get_source(db, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")
    data = payload.model_dump(exclude_none=True)
    if "base_url" in data:
        from app.discovery.urls import validate_url

        try:
            validate_url(data["base_url"])
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Invalid base URL: {exc}") from exc
    source = service.update_source(db, source, data)
    return _source_payload(source)


@router.post("/api/admin/sources/{source_id}/monitor")
def toggle_monitoring(
    source_id: int,
    enabled: bool = Query(default=True),
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    source = service.get_source(db, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")
    source = service.update_source(db, source, {"monitoring_enabled": enabled})
    return {"id": source.id, "monitoring_enabled": source.monitoring_enabled}


@router.post("/api/admin/sources/{source_id}/check")
def check_source_now(
    source_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    source = service.get_source(db, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")
    result = check_source(db, source_id, manual=True)
    if result.get("skipped"):
        raise HTTPException(status_code=422, detail=result.get("reason", "Skipped."))
    return result


# ---------------------------------------------------------------------------
# Discoveries
# ---------------------------------------------------------------------------


@router.get("/api/admin/discoveries")
def list_discoveries(
    status: Optional[str] = Query(default=None),
    source_id: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    items, total = service.list_discoveries(db, status=status, source_id=source_id, page=page, page_size=page_size)
    return {
        "discoveries": [_discovery_payload(item) for item in items],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get("/api/admin/discoveries/{discovery_id}")
def discovery_detail(
    discovery_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    discovery = service.get_discovery(db, discovery_id)
    if discovery is None:
        raise HTTPException(status_code=404, detail="Discovery not found.")
    changes = service.list_changes_for_discovery(db, discovery_id)
    return {
        **_discovery_payload(discovery),
        "changes": [
            {
                "id": change.id,
                "field_name": change.field_name,
                "old_value": change.old_value,
                "new_value": change.new_value,
                "status": change.status,
                "confidence": float(change.confidence) if change.confidence is not None else None,
            }
            for change in changes
        ],
    }


@router.post("/api/admin/discoveries/{discovery_id}/approve")
def approve(discovery_id: int, db: Session = Depends(get_db), _: None = Depends(require_admin)):
    try:
        return approve_discovery(db, discovery_id)
    except PipelineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/admin/discoveries/{discovery_id}/reject")
def reject(discovery_id: int, db: Session = Depends(get_db), _: None = Depends(require_admin)):
    try:
        return reject_discovery(db, discovery_id)
    except PipelineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/admin/discoveries/{discovery_id}/reprocess")
def reprocess(discovery_id: int, db: Session = Depends(get_db), _: None = Depends(require_admin)):
    try:
        return reprocess_discovery(db, discovery_id)
    except PipelineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Changes
# ---------------------------------------------------------------------------


@router.get("/api/admin/changes")
def list_changes(
    status: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    items, total = service.list_changes(db, status=status, page=page, page_size=page_size)
    return {
        "changes": [
            {
                "id": change.id,
                "opportunity_id": change.opportunity_id,
                "discovery_id": change.discovery_id,
                "change_type": change.change_type,
                "field_name": change.field_name,
                "old_value": change.old_value,
                "new_value": change.new_value,
                "confidence": float(change.confidence) if change.confidence is not None else None,
                "status": change.status,
                "detected_at": change.detected_at.isoformat(),
            }
            for change in items
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.post("/api/admin/changes/{change_id}/approve")
def change_approve(change_id: int, db: Session = Depends(get_db), _: None = Depends(require_admin)):
    try:
        return approve_change(db, change_id)
    except PipelineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/admin/changes/{change_id}/reject")
def change_reject(change_id: int, db: Session = Depends(get_db), _: None = Depends(require_admin)):
    try:
        return reject_change(db, change_id)
    except PipelineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Audit trail + summary
# ---------------------------------------------------------------------------


@router.get("/api/admin/audit-log")
def audit_log(db: Session = Depends(get_db), _: None = Depends(require_admin)):
    logs = service.list_audit(db)
    return {
        "logs": [
            {
                "id": entry.id,
                "admin_id": entry.admin_id,
                "action": entry.action,
                "opportunity_id": entry.opportunity_id,
                "discovery_id": entry.discovery_id,
                "source_id": entry.source_id,
                "change_id": entry.change_id,
                "details": entry.details or {},
                "created_at": entry.created_at.isoformat(),
            }
            for entry in logs
        ],
        "count": len(logs),
    }


@router.get("/api/admin/summary")
def admin_summary(db: Session = Depends(get_db), _: None = Depends(require_admin)):
    from app.models import (
        DISCOVERY_DUPLICATE_REVIEW,
        DISCOVERY_REVIEW_REQUIRED,
        DISCOVERY_VALIDATION_PENDING,
        Opportunity,
        VISIBLE_LIFECYCLES,
        LIFECYCLE_EXPIRED,
    )
    from sqlalchemy import func, select

    sources = service.list_sources(db)
    pending_discoveries, _ = service.list_discoveries(
        db, status=DISCOVERY_VALIDATION_PENDING, page_size=1
    )
    review_discoveries, _ = service.list_discoveries(
        db, status=DISCOVERY_REVIEW_REQUIRED, page_size=1
    )
    duplicate_discoveries, _ = service.list_discoveries(
        db, status=DISCOVERY_DUPLICATE_REVIEW, page_size=1
    )
    pending_changes, _ = service.list_changes(db, status="review_required", page_size=1)
    published = db.scalar(
        select(func.count()).select_from(Opportunity).where(
            Opportunity.lifecycle_status.in_(VISIBLE_LIFECYCLES)
        )
    ) or 0
    expired = db.scalar(
        select(func.count()).select_from(Opportunity).where(
            Opportunity.lifecycle_status == LIFECYCLE_EXPIRED
        )
    ) or 0
    return {
        "sources": {
            "total": len(sources),
            "monitored": sum(1 for source in sources if source.monitoring_enabled and source.allowed),
            "failing": sum(1 for source in sources if service.source_health(source) == "failing"),
        },
        "discoveries": {
            "pending": len(pending_discoveries),
            "review_required": len(review_discoveries),
            "duplicate_review": len(duplicate_discoveries),
        },
        "changes": {"pending_review": len(pending_changes)},
        "opportunities": {"published": published, "expired": expired},
    }
