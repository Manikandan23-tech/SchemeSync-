"""Data-access helpers for Phase 6 models (sources, discoveries, changes)."""

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Discovery,
    DiscoveryDocument,
    OpportunityChange,
    SourceRegistry,
)


# ---------------------------------------------------------------------------
# Source registry
# ---------------------------------------------------------------------------


def list_sources(db: Session) -> list[SourceRegistry]:
    return list(db.scalars(select(SourceRegistry).order_by(SourceRegistry.id)).all())


def list_monitored_sources(db: Session) -> list[SourceRegistry]:
    return list(
        db.scalars(
            select(SourceRegistry).where(
                SourceRegistry.allowed.is_(True),
                SourceRegistry.monitoring_enabled.is_(True),
            )
        ).all()
    )


def get_source(db: Session, source_id: int) -> Optional[SourceRegistry]:
    return db.get(SourceRegistry, source_id)


def get_source_by_name(db: Session, name: str) -> Optional[SourceRegistry]:
    return db.scalar(select(SourceRegistry).where(SourceRegistry.name == name))


def create_source(db: Session, data: dict) -> SourceRegistry:
    source = SourceRegistry(**data)
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def update_source(db: Session, source: SourceRegistry, data: dict) -> SourceRegistry:
    for field, value in data.items():
        setattr(source, field, value)
    db.commit()
    db.refresh(source)
    return source


def record_source_success(
    db: Session,
    source: SourceRegistry,
    *,
    response_time_ms: int,
    docs_discovered: int,
    docs_changed: int,
) -> None:
    """Record a successful check (resets the error streak)."""
    source.last_checked = datetime.utcnow()
    source.last_successful_check = source.last_checked
    source.last_error = None
    source.error_count = 0
    source.response_time_ms = response_time_ms
    if docs_discovered:
        source.docs_discovered += int(docs_discovered)
    if docs_changed:
        source.docs_changed += int(docs_changed)
    db.commit()


def record_source_error(db: Session, source: SourceRegistry, message: str) -> None:
    source.last_checked = datetime.utcnow()
    source.last_error = (message or "")[:2000]
    source.error_count += 1
    db.commit()


def source_health(source: SourceRegistry) -> str:
    """healthy / degraded / failing based on the rolling error streak."""
    if source.error_count == 0 and source.last_successful_check:
        return "healthy"
    if source.error_count < 3:
        return "degraded"
    return "failing"


# ---------------------------------------------------------------------------
# Discovery records
# ---------------------------------------------------------------------------


def list_discoveries(
    db: Session,
    status: Optional[str] = None,
    source_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Discovery], int]:
    query = select(Discovery)
    if status:
        query = query.where(Discovery.status == status)
    if source_id is not None:
        query = query.where(Discovery.source_id == source_id)
    from sqlalchemy import func

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Discovery.updated_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return list(items), total


def get_discovery(db: Session, discovery_id: int) -> Optional[Discovery]:
    return db.get(Discovery, discovery_id)


def create_discovery(db: Session, data: dict) -> Discovery:
    discovery = Discovery(**data)
    db.add(discovery)
    db.commit()
    db.refresh(discovery)
    return discovery


def update_discovery(db: Session, discovery: Discovery, data: dict) -> Discovery:
    for field, value in data.items():
        setattr(discovery, field, value)
    db.commit()
    db.refresh(discovery)
    return discovery


# ---------------------------------------------------------------------------
# Discovery documents
# ---------------------------------------------------------------------------


def get_discovery_document(
    db: Session, discovery_id: int
) -> Optional[DiscoveryDocument]:
    return db.scalar(
        select(DiscoveryDocument).where(
            DiscoveryDocument.discovery_id == discovery_id
        ).order_by(DiscoveryDocument.id.desc())
    )


def create_discovery_document(db: Session, data: dict) -> DiscoveryDocument:
    document = DiscoveryDocument(**data)
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


def list_discovery_documents(db: Session, discovery_id: int) -> list[DiscoveryDocument]:
    return list(
        db.scalars(
            select(DiscoveryDocument).where(
                DiscoveryDocument.discovery_id == discovery_id
            ).order_by(DiscoveryDocument.id)
        ).all()
    )


# ---------------------------------------------------------------------------
# Opportunity changes
# ---------------------------------------------------------------------------


def list_changes(
    db: Session,
    status: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[OpportunityChange], int]:
    query = select(OpportunityChange)
    if status:
        query = query.where(OpportunityChange.status == status)
    from sqlalchemy import func

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(OpportunityChange.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return list(items), total


def list_changes_for_discovery(
    db: Session, discovery_id: int
) -> list[OpportunityChange]:
    return list(
        db.scalars(
            select(OpportunityChange).where(
                OpportunityChange.discovery_id == discovery_id
            ).order_by(OpportunityChange.id)
        ).all()
    )


def get_change(db: Session, change_id: int) -> Optional[OpportunityChange]:
    return db.get(OpportunityChange, change_id)


def create_change(db: Session, data: dict) -> OpportunityChange:
    change = OpportunityChange(**data)
    db.add(change)
    db.commit()
    db.refresh(change)
    return change


def update_change(db: Session, change: OpportunityChange, data: dict) -> OpportunityChange:
    for field, value in data.items():
        setattr(change, field, value)
    db.commit()
    db.refresh(change)
    return change


# ---------------------------------------------------------------------------
# Audit logs
# ---------------------------------------------------------------------------


def create_audit(db: Session, data: dict) -> AuditLog:
    log = AuditLog(**data)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def list_audit(db: Session, limit: int = 100) -> list[AuditLog]:
    return list(
        db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()
    )


def due_sources(db: Session, now: datetime) -> list[SourceRegistry]:
    """Sources whose next scheduled check is due, oldest-untouched first."""
    sources = list_monitored_sources(db)
    due = []
    for source in sources:
        if source.last_checked is None:
            due.append(source)
            continue
        frequency = timedelta(hours=max(1, source.crawl_frequency_hours))
        if source.last_checked + frequency <= now:
            due.append(source)
    return sorted(
        due, key=lambda source: (source.last_checked or datetime.min)
    )