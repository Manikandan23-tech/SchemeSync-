"""End-to-end discovery pipeline and admin approval workflows.

``check_source`` runs a single monitored source: fetch entry point -> parse
candidate URLs -> fetch + store each document -> extract -> validate ->
deduplicate -> queue discoveries for admin review.

``approve_discovery`` publishes a reviewed discovery: creates or updates the
Opportunity, applies approved field changes, ingests the new document version
into the knowledge base and deactivates superseded chunks so retrieval always
uses the latest verified version.
"""

import re
from datetime import date, datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.discovery import storage
from app.discovery import duplicates as duplicate_service
from app.discovery import parser, service, validator
from app.discovery import constants
from app.discovery.changes import (
    apply_field_change,
    detect_field_changes,
)
from app.discovery.extractor import extract_structured
from app.discovery.fetcher import FetchError, fetch_url
from app.discovery.urls import URLValidationError, classify_file_type
from app.models import Discovery
from app.rag import document_loader, ingestion
from app.repositories import opportunities as opportunity_repo
from app.repositories import knowledge as knowledge_repo
from app.notifications import dispatch as notification_dispatch


class PipelineError(Exception):
    """Raised when a discovery cannot be processed safely."""


def _relevant_extensions() -> tuple[str, ...]:
    settings = get_settings()
    return tuple(
        extension.strip().lower()
        for extension in settings.DISCOVERY_RELEVANT_EXTENSIONS.split(",")
        if extension.strip()
    )


def _payload_steps(
    db: Session,
    source,
    raw: bytes,
    filename: str,
    source_url: str,
    content_hash: str,
) -> tuple[Optional[str], Optional[dict]]:
    """Extract text and structured data. Returns (error, extraction)."""
    document_type = classify_file_type(source_url)
    if document_type is None:
        return "Unsupported file type.", None
    try:
        text = document_loader.extract_text(raw, document_type)
    except document_loader.DocumentExtractionError as exc:
        return str(exc), None
    if not text or not text.strip():
        return "No extractable content.", None
    extraction = extract_structured(text, title=None, context=source.name)
    return None, extraction


def _avg_confidence(confidence: dict) -> float:
    values = [float(value) for value in confidence.values() if value is not None]
    if not values:
        return 0.0
    return round(sum(values) / len(values), 3)


def _filenames_for(source, url: str) -> str:
    basename = url.rsplit("/", 1)[-1].split("?", 1)[0]
    if not basename:
        basename = "document"
    stem, _, suffix = basename.rpartition(".")
    if not suffix:
        content_type = classify_file_type(url) or "html"
        suffix = {"html": "html"}.get(content_type, content_type or "txt")
        basename = f"{basename}.{suffix}"
    return basename


def _orchestrate_candidate(
    db: Session,
    source,
    url: str,
    max_documents_run_remaining: int,
) -> dict:
    """Fetch, store, extract, validate and queue one candidate URL."""
    try:
        result = fetch_url(url)
    except (FetchError, URLValidationError) as exc:
        return {"url": url, "skipped": True, "reason": str(exc)}

    if not result.content:
        return {"url": url, "skipped": True, "reason": "Empty response."}

    file_type = classify_file_type(result.final_url) or "html"
    content_hash = document_loader.content_hash(result.content)

    # Skip a document we have already queued from this source.
    earlier = duplicate_service.find_duplicate_discovery(
        db, source.id, content_hash, result.final_url
    )
    if earlier is not None and earlier.status not in (constants.DISCOVERY_REJECTED,):
        return {"url": url, "skipped": True, "reason": "Already discovered."}

    if max_documents_run_remaining <= 0:
        return {"url": url, "skipped": True, "reason": "Run limit reached."}

    save_path = storage.save_payload(content_hash, result.content)
    filename = _filenames_for(source, result.final_url)

    error, extraction = _payload_steps(
        db, source, result.content, filename, result.final_url, content_hash
    )
    if error or extraction is None:
        discovery = service.create_discovery(
            db,
            {
                "source_id": source.id,
                "status": constants.DISCOVERY_EXTRACTION_FAILED,
                "title": filename,
                "source_url": result.final_url,
                "content_hash": content_hash,
                "fetched_at": datetime.utcnow(),
                "extracted_data": None,
                "validation_errors": {"_content": [error or "Extraction failed."]},
            },
        )
        service.create_discovery_document(
            db,
            {
                "discovery_id": discovery.id,
                "filename": filename,
                "source_url": result.final_url,
                "content_hash": content_hash,
                "file_type": file_type,
                "size_bytes": len(result.content),
                "payload_path": save_path,
                "fetch_status": "success",
                "fetched_at": datetime.utcnow(),
            },
        )
        return {
            "url": url,
            "discovery_id": discovery.id,
            "status": constants.DISCOVERY_EXTRACTION_FAILED,
        }

    fields = extraction["fields"]
    validation = validator.validate_extraction(
        fields, trust_level=source.trust_level
    )
    validation_status = validation["status"]

    duplicate = duplicate_service.find_duplicate_opportunity(db, fields)
    if validation_status == constants.DISCOVERY_REVIEW_REQUIRED and (
        not duplicate or not fields.get("name")
    ):
        validation_status = constants.DISCOVERY_REVIEW_REQUIRED

    discovery_data = {
        "source_id": source.id,
        "status": validation_status,
        "title": fields.get("name") or filename,
        "source_url": result.final_url,
        "content_hash": content_hash,
        "fetched_at": datetime.utcnow(),
        "extracted_data": extraction["fields"],
        "validation_errors": validation["errors"] or None,
        "duplicate_of": duplicate.id if duplicate else None,
        "confidence": _avg_confidence(extraction["confidence"]),
    }

    # Existing URL but changed content -> this is a new version.
    prior_by_url = _prior_version(db, source.id, result.final_url)
    if prior_by_url is not None:
        discovery_data["version"] = prior_by_url.version + 1

    discovery = service.create_discovery(db, discovery_data)
    service.create_discovery_document(
        db,
        {
            "discovery_id": discovery.id,
            "filename": filename,
            "source_url": result.final_url,
            "content_hash": content_hash,
            "file_type": file_type,
            "size_bytes": len(result.content),
            "payload_path": save_path,
            "fetch_status": "success",
            "fetched_at": datetime.utcnow(),
        },
    )

    if duplicate is not None:
        changes = detect_field_changes(duplicate, fields)
        for change in changes:
            service.create_change(
                db,
                {
                    "opportunity_id": duplicate.id,
                    "discovery_id": discovery.id,
                    "change_type": change["change_type"],
                    "field_name": change["field_name"],
                    "old_value": change["old_value"],
                    "new_value": change["new_value"],
                    "confidence": change["confidence"],
                    "status": constants.CHANGE_REVIEW_REQUIRED,
                },
            )
        service.update_discovery(
            db, discovery, {"status": constants.DISCOVERY_DUPLICATE_REVIEW}
        )
        return {
            "url": url,
            "discovery_id": discovery.id,
            "status": constants.DISCOVERY_DUPLICATE_REVIEW,
            "changes": len(changes),
        }

    return {
        "url": url,
        "discovery_id": discovery.id,
        "status": discovery.status,
    }


def _prior_version(db: Session, source_id: int, url: str):
    discoveries = list(
        db.scalars(
            select(Discovery).where(
                Discovery.source_id == source_id,
                Discovery.source_url == url,
            )
        ).all()
    )
    return max(discoveries, key=lambda d: d.version, default=None)


def check_source(db: Session, source_id: int, manual: bool = False) -> dict:
    """Run one monitored source through the pipeline.

    ``manual`` bypasses the monitoring toggle (for the admin "Check now"
    button) but still refuses disallowed sources.
    """
    settings = get_settings()
    if not settings.DISCOVERY_ENABLED:
        return {"source_id": source_id, "skipped": True, "reason": "Discovery disabled."}

    source = service.get_source(db, source_id)
    if source is None:
        return {"source_id": source_id, "skipped": True, "reason": "Unknown source."}
    if not source.allowed:
        return {"source_id": source_id, "skipped": True, "reason": "Source disallowed."}
    if not manual and not source.monitoring_enabled:
        return {"source_id": source_id, "skipped": True, "reason": "Monitoring disabled."}

    started = datetime.utcnow()
    entry_url = source.rss_url or source.sitemap_url or source.base_url
    try:
        entry = fetch_url(entry_url)
    except (FetchError, URLValidationError) as exc:
        service.record_source_error(db, source, str(exc))
        return {
            "source_id": source_id,
            "skipped": True,
            "reason": f"Entry point unreachable: {exc}",
        }

    candidates = parser.candidate_urls_from_content(
        entry.content,
        entry.content_type,
        source.base_url,
        _relevant_extensions(),
        allowed_paths=source.allowed_paths,
    )
    limit = settings.DISCOVERY_MAX_DOCUMENTS_PER_RUN
    processed: list[dict] = []
    for url in candidates[:limit]:
        outcome = _orchestrate_candidate(db, source, url, limit - len(processed))
        processed.append(outcome)

    ok = [item for item in processed if not item.get("skipped")]
    failures = [item for item in ok if item.get("status") not in (
        constants.DISCOVERY_VALIDATION_PENDING,
        constants.DISCOVERY_REVIEW_REQUIRED,
        constants.DISCOVERY_DUPLICATE_REVIEW,
    )]
    new_count = sum(
        1 for item in ok if item.get("status") == constants.DISCOVERY_VALIDATION_PENDING
    )
    changed_count = sum(
        1 for item in ok if item.get("status") == constants.DISCOVERY_DUPLICATE_REVIEW
    )

    service.record_source_success(
        db,
        source,
        response_time_ms=entry.response_time_ms,
        docs_discovered=new_count + len(failures) + changed_count + sum(
            1 for item in ok if item.get("status") == constants.DISCOVERY_REVIEW_REQUIRED
        ),
        docs_changed=changed_count,
    )
    return {
        "source_id": source_id,
        "candidates": len(candidates),
        "processed": len(ok),
        "new_discoveries": new_count,
        "flagged_changes": changed_count,
        "failures": len(failures),
        "skipped": len([item for item in processed if item.get("skipped")]),
        "items": processed,
        "completed": started,
    }


# ---------------------------------------------------------------------------
# Admin approval workflows
# ---------------------------------------------------------------------------


def _opportunity_for_discovery(db: Session, discovery):
    """Resolve or create the Opportunity a discovery belongs to."""
    if discovery.duplicate_of:
        existing = opportunity_repo.get_opportunity(db, discovery.duplicate_of)
        if existing is not None:
            return existing
    duplicate = duplicate_service.find_duplicate_opportunity(
        db, discovery.extracted_data or {}
    )
    if duplicate is not None:
        return duplicate
    return None


def _ingest_discovery_content(db: Session, discovery, source, opportunity) -> dict:
    """Ingest the stored discovery payload into the knowledge base."""
    document = service.get_discovery_document(db, discovery.id)
    if document is None or not document.payload_path:
        return {"status": "skipped", "message": "No stored payload to ingest."}
    raw = storage.load_payload(document.payload_path)
    if raw is None:
        return {"status": "skipped", "message": "Stored payload is missing."}
    result = ingestion.ingest_document(
        db,
        raw=raw,
        filename=document.filename,
        document_type=document.file_type,
        opportunity_id=opportunity.id,
        title=discovery.title,
        source_name=source.organization or source.name,
        source_url=document.source_url,
    )
    if result["status"] in ("completed", "unchanged"):
        document.document_id = result["document_id"]
        db.commit()
    return result


def _deactivate_superseded_chunks(db: Session, opportunity_id: int) -> None:
    """Keep only the newest document's chunks active for an opportunity."""
    documents = [
        document
        for document in knowledge_repo.list_documents(db)
        if document.opportunity_id == opportunity_id
    ]
    if not documents:
        return
    newest = max(documents, key=lambda document: document.id)
    chunks = knowledge_repo.list_chunks(db, opportunity_id=opportunity_id)
    for chunk in chunks:
        chunk.active = chunk.document_id == newest.id
    db.commit()


def approve_discovery(
    db: Session,
    discovery_id: int,
    admin_id: Optional[str] = None,
) -> dict:
    """Publish an approved discovery into opportunities + knowledge base."""
    discovery = service.get_discovery(db, discovery_id)
    if discovery is None:
        raise PipelineError("Unknown discovery.")
    if discovery.status == constants.DISCOVERY_PUBLISHED:
        raise PipelineError("Discovery is already published.")
    if not discovery.extracted_data:
        raise PipelineError(
            "Discovery has no extracted data; reprocess before approving."
        )

    source = service.get_source(db, discovery.source_id) if discovery.source_id else None
    fields = discovery.extracted_data

    notice_list = []

    opportunity = _opportunity_for_discovery(db, discovery)
    created = False
    if opportunity is None:
        opportunity = opportunity_repo.create_opportunity(
            db,
            {
                **fields,
                "lifecycle_status": constants.LIFECYCLE_PUBLISHED,
                "status": True,
                "last_verified": date.today(),
                "official_source": source.organization or (source.name if source else None),
                "source_url": discovery.source_url,
            },
        )
        created = True
        notice_list.append({"kind": "published", "field_name": None, "old": None, "new": None, "change_id": None})
    else:
        # Apply every pending change detected for this discovery.
        for change in service.list_changes_for_discovery(db, discovery.id):
            if change.status in (constants.CHANGE_REVIEW_REQUIRED, constants.CHANGE_DETECTED):
                apply_field_change(opportunity, change)
                notice_list.append(
                    {
                        "kind": "changed",
                        "field_name": change.field_name,
                        "old": change.old_value,
                        "new": change.new_value,
                        "change_id": change.id,
                    }
                )
                service.update_change(
                    db,
                    change,
                    {
                        "status": constants.CHANGE_APPROVED,
                        "reviewed_at": datetime.utcnow(),
                        "reviewed_by": admin_id,
                    },
                )
        opportunity.lifecycle_status = constants.LIFECYCLE_PUBLISHED
        opportunity.status = True
        opportunity.last_verified = date.today()
        if source and source.organization:
            opportunity.official_source = source.organization
        db.commit()

    ingest_result = _ingest_discovery_content(db, discovery, source, opportunity)
    _deactivate_superseded_chunks(db, opportunity.id)

    service.update_discovery(
        db,
        discovery,
        {
            "status": constants.DISCOVERY_PUBLISHED,
            "duplicate_of": opportunity.id,
        },
    )
    service.create_audit(
        db,
        {
            "admin_id": admin_id,
            "action": "discovery.approve",
            "opportunity_id": opportunity.id,
            "discovery_id": discovery.id,
            "source_id": discovery.source_id,
            "details": {"created": created, "ingest": ingest_result.get("status")},
        },
    )
    for notice in notice_list:
        if notice["kind"] == "published":
            notification_dispatch.opportunity_published(db, opportunity.id)
        elif notice["kind"] == "changed":
            notification_dispatch.change_approved(
                db,
                opportunity_id=opportunity.id,
                field_name=notice["field_name"],
                old_value=notice["old"],
                new_value=notice["new"],
                change_id=notice["change_id"],
            )
    return {
        "discovery_id": discovery.id,
        "opportunity_id": opportunity.id,
        "created": created,
        "ingest_status": ingest_result.get("status"),
        "message": (
            f"{'Created' if created else 'Updated'} opportunity "
            f"#{opportunity.id} ({opportunity.name})."
        ),
    }


def reject_discovery(
    db: Session,
    discovery_id: int,
    admin_id: Optional[str] = None,
    reason: Optional[str] = None,
) -> dict:
    """Reject a discovery and its pending changes."""
    discovery = service.get_discovery(db, discovery_id)
    if discovery is None:
        raise PipelineError("Unknown discovery.")
    for change in service.list_changes_for_discovery(db, discovery.id):
        if change.status in (constants.CHANGE_REVIEW_REQUIRED, constants.CHANGE_DETECTED):
            service.update_change(
                db,
                change,
                {
                    "status": constants.CHANGE_REJECTED,
                    "reviewed_at": datetime.utcnow(),
                    "reviewed_by": admin_id,
                },
            )
    service.update_discovery(db, discovery, {"status": constants.DISCOVERY_REJECTED})
    service.create_audit(
        db,
        {
            "admin_id": admin_id,
            "action": "discovery.reject",
            "discovery_id": discovery.id,
            "source_id": discovery.source_id,
            "details": {"reason": reason},
        },
    )
    return {"discovery_id": discovery.id, "status": constants.DISCOVERY_REJECTED}


def reprocess_discovery(
    db: Session,
    discovery_id: int,
    admin_id: Optional[str] = None,
) -> dict:
    """Re-run extraction + validation on a stored payload."""
    discovery = service.get_discovery(db, discovery_id)
    if discovery is None:
        raise PipelineError("Unknown discovery.")
    document = service.get_discovery_document(db, discovery.id)
    if document is None or not document.payload_path:
        raise PipelineError("No stored payload to reprocess.")
    source = service.get_source(db, discovery.source_id) if discovery.source_id else None
    raw = storage.load_payload(document.payload_path) or b""
    error, extraction = _payload_steps(
        db,
        source or type("S", (), {"name": "Unknown"})(),
        raw,
        document.filename,
        document.source_url,
        document.content_hash,
    )
    if error or extraction is None:
        service.update_discovery(
            db,
            discovery,
            {
                "status": constants.DISCOVERY_EXTRACTION_FAILED,
                "extracted_data": None,
                "validation_errors": {"_content": [error or "Extraction failed."]},
            },
        )
        return {"discovery_id": discovery.id, "status": constants.DISCOVERY_EXTRACTION_FAILED}
    fields = extraction["fields"]
    validation = validator.validate_extraction(
        fields, trust_level=source.trust_level if source else 2
    )
    duplicate = duplicate_service.find_duplicate_opportunity(db, fields)
    status = validation["status"]
    if duplicate is not None:
        status = constants.DISCOVERY_DUPLICATE_REVIEW
    service.update_discovery(
        db,
        discovery,
        {
            "status": status,
            "title": fields.get("name") or discovery.title,
            "extracted_data": fields,
            "validation_errors": validation["errors"] or None,
            "duplicate_of": duplicate.id if duplicate else None,
            "confidence": _avg_confidence(extraction["confidence"]),
        },
    )
    service.create_audit(
        db,
        {
            "admin_id": admin_id,
            "action": "discovery.reprocess",
            "discovery_id": discovery.id,
            "source_id": discovery.source_id,
            "details": {"status": status},
        },
    )
    return {"discovery_id": discovery.id, "status": status}


# ---------------------------------------------------------------------------
# Change approvals
# ---------------------------------------------------------------------------


def approve_change(db: Session, change_id: int, admin_id: Optional[str] = None) -> dict:
    """Apply and approve a single pending field change."""
    change = service.get_change(db, change_id)
    if change is None:
        raise PipelineError("Unknown change.")
    if change.status in (constants.CHANGE_APPROVED, constants.CHANGE_REJECTED):
        raise PipelineError("Change already reviewed.")
    opportunity = opportunity_repo.get_opportunity(db, change.opportunity_id)
    if opportunity is None:
        raise PipelineError("Parent opportunity not found.")
    old_value = change.old_value
    new_value = change.new_value
    apply_field_change(opportunity, change)
    db.commit()
    service.update_change(
        db,
        change,
        {
            "status": constants.CHANGE_APPROVED,
            "reviewed_at": datetime.utcnow(),
            "reviewed_by": admin_id,
        },
    )
    service.create_audit(
        db,
        {
            "admin_id": admin_id,
            "action": "change.approve",
            "opportunity_id": change.opportunity_id,
            "change_id": change.id,
            "details": {"field": change.field_name},
        },
    )
    notification_dispatch.change_approved(
        db,
        opportunity_id=change.opportunity_id,
        field_name=change.field_name,
        old_value=old_value,
        new_value=new_value,
        change_id=change.id,
    )
    return {"change_id": change.id, "status": constants.CHANGE_APPROVED}


def reject_change(db: Session, change_id: int, admin_id: Optional[str] = None) -> dict:
    change = service.get_change(db, change_id)
    if change is None:
        raise PipelineError("Unknown change.")
    if change.status in (constants.CHANGE_APPROVED, constants.CHANGE_REJECTED):
        raise PipelineError("Change already reviewed.")
    service.update_change(
        db,
        change,
        {
            "status": constants.CHANGE_REJECTED,
            "reviewed_at": datetime.utcnow(),
            "reviewed_by": admin_id,
        },
    )
    service.create_audit(
        db,
        {
            "admin_id": admin_id,
            "action": "change.reject",
            "opportunity_id": change.opportunity_id,
            "change_id": change.id,
            "details": {"field": change.field_name},
        },
    )
    return {"change_id": change.id, "status": constants.CHANGE_REJECTED}


# ---------------------------------------------------------------------------
# Deadline monitoring
# ---------------------------------------------------------------------------


def monitor_deadlines(db: Session, today: Optional[date] = None) -> dict:
    """Expire published/verified opportunities whose deadline has passed."""
    today = today or date.today()
    opportunities = opportunity_repo.list_active_opportunities(db)
    expired_ids = []
    for opportunity in opportunities:
        if opportunity.deadline is not None and opportunity.deadline < today:
            opportunity.lifecycle_status = constants.LIFECYCLE_EXPIRED
            expired_ids.append(opportunity.id)
    if expired_ids:
        db.commit()
        service.create_audit(
            db,
            {
                "action": "monitor.expire",
                "details": {"opportunity_ids": expired_ids},
            },
        )
        notification_dispatch.opportunities_expired(db, expired_ids, today)
    return {"expired": len(expired_ids), "opportunity_ids": expired_ids}