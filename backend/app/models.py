
"""SQLAlchemy ORM models for SchemeSync."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

OPPORTUNITY_TYPES = (
    "scholarship",
    "education_loan",
    "government_scheme",
    "fellowship",
    "grant",
)

#: Content-lifecycle states an opportunity can move through (Phase 6).
LIFECYCLE_DRAFT = "draft"
LIFECYCLE_VALIDATION_PENDING = "validation_pending"
LIFECYCLE_REVIEW_REQUIRED = "review_required"
LIFECYCLE_VERIFIED = "verified"
LIFECYCLE_PUBLISHED = "published"
LIFECYCLE_EXPIRED = "expired"
LIFECYCLE_ARCHIVED = "archived"
LIFECYCLE_REJECTED = "rejected"

LIFECYCLES = (
    LIFECYCLE_DRAFT,
    LIFECYCLE_VALIDATION_PENDING,
    LIFECYCLE_REVIEW_REQUIRED,
    LIFECYCLE_VERIFIED,
    LIFECYCLE_PUBLISHED,
    LIFECYCLE_EXPIRED,
    LIFECYCLE_ARCHIVED,
    LIFECYCLE_REJECTED,
)

#: Lifecycles exposed to students (recommendations, listings, retrieval).
VISIBLE_LIFECYCLES = (LIFECYCLE_VERIFIED, LIFECYCLE_PUBLISHED)

#: Discovery pipeline states.
DISCOVERY_DISCOVERED = "discovered"
DISCOVERY_EXTRACTION_PENDING = "extraction_pending"
DISCOVERY_EXTRACTED = "extracted"
DISCOVERY_VALIDATION_PENDING = "validation_pending"
DISCOVERY_REVIEW_REQUIRED = "review_required"
DISCOVERY_VALIDATION_FAILED = "validation_failed"
DISCOVERY_EXTRACTION_FAILED = "extraction_failed"
DISCOVERY_DUPLICATE_REVIEW = "duplicate_review_required"
DISCOVERY_PUBLISHED = "published"
DISCOVERY_REJECTED = "rejected"

DISCOVERY_STATES = (
    DISCOVERY_DISCOVERED,
    DISCOVERY_EXTRACTION_PENDING,
    DISCOVERY_EXTRACTED,
    DISCOVERY_VALIDATION_PENDING,
    DISCOVERY_REVIEW_REQUIRED,
    DISCOVERY_VALIDATION_FAILED,
    DISCOVERY_EXTRACTION_FAILED,
    DISCOVERY_DUPLICATE_REVIEW,
    DISCOVERY_PUBLISHED,
    DISCOVERY_REJECTED,
)

#: Change-detection statuses.
CHANGE_DETECTED = "detected"
CHANGE_REVIEW_REQUIRED = "review_required"
CHANGE_APPROVED = "approved"
CHANGE_REJECTED = "rejected"

CHANGE_STATUSES = (
    CHANGE_DETECTED,
    CHANGE_REVIEW_REQUIRED,
    CHANGE_APPROVED,
    CHANGE_REJECTED,
)

#: A user's own application/interest status for a saved opportunity (Phase 7).
TRACKING_SAVED = "saved"
TRACKING_INTERESTED = "interested"
TRACKING_APPLIED = "applied"
TRACKING_REJECTED = "rejected"

TRACKING_STATUSES = (
    TRACKING_SAVED,
    TRACKING_INTERESTED,
    TRACKING_APPLIED,
    TRACKING_REJECTED,
)

#: Notification types (Phase 7).
NOTIF_NEW_MATCH = "new_match"
NOTIF_DEADLINE_REMINDER = "deadline_reminder"
NOTIF_DEADLINE_CHANGED = "deadline_changed"
NOTIF_ELIGIBILITY_CHANGED = "eligibility_changed"
NOTIF_BENEFIT_CHANGED = "benefit_changed"
NOTIF_OPPORTUNITY_UPDATED = "opportunity_updated"
NOTIF_OPPORTUNITY_EXPIRED = "opportunity_expired"
NOTIF_SOURCE_VERIFICATION = "source_verification"

NOTIFICATION_TYPES = (
    NOTIF_NEW_MATCH,
    NOTIF_DEADLINE_REMINDER,
    NOTIF_DEADLINE_CHANGED,
    NOTIF_ELIGIBILITY_CHANGED,
    NOTIF_BENEFIT_CHANGED,
    NOTIF_OPPORTUNITY_UPDATED,
    NOTIF_OPPORTUNITY_EXPIRED,
    NOTIF_SOURCE_VERIFICATION,
)

#: Notification priorities (Phase 7). Critical escapes quiet hours/external rules.
PRIORITY_LOW = "low"
PRIORITY_NORMAL = "normal"
PRIORITY_HIGH = "high"
PRIORITY_CRITICAL = "critical"

NOTIFICATION_PRIORITIES = (
    PRIORITY_LOW,
    PRIORITY_NORMAL,
    PRIORITY_HIGH,
    PRIORITY_CRITICAL,
)


class Opportunity(Base):
    """An education opportunity: scholarship, loan, scheme, fellowship or grant."""

    __tablename__ = "opportunities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    district: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    education_level: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, index=True
    )
    course: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    institution_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    income_limit: Mapped[Optional[float]] = mapped_column(Numeric, nullable=True)
    minimum_percentage: Mapped[Optional[float]] = mapped_column(
        Numeric, nullable=True
    )
    age_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    age_max: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    benefit: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    documents: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Scheme-specific eligibility conditions.
    additional_requirements: Mapped[Optional[dict]] = mapped_column(
        JSON, nullable=True
    )

    application_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    official_source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    last_verified: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, index=True
    )
    lifecycle_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=LIFECYCLE_PUBLISHED, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ChatSession(Base):
    """A conversational session with its persistent structured state.

    The structured profile (via ``profile_id``), requirement and the set of
    fields already asked are the primary persistent context. Raw message
    history is stored separately in :class:`ChatMessage`.
    """

    __tablename__ = "chat_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    profile_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("user_profiles.id"), nullable=True, index=True
    )
    requirement: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    asked_fields: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    topic: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ChatMessage(Base):
    """A single conversational turn within a chat session."""

    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    __table_args__ = (UniqueConstraint("session_id", "id"),)


class KnowledgeDocument(Base):
    """A verified knowledge source associated with an opportunity.

    Stores provenance (source name/URL, document type, verification dates)
    used for grounded answers and confident source citations.
    """

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    opportunity_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    document_type: Mapped[str] = mapped_column(String(20), nullable=False, default="txt")
    version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=1)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_verified: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    processing_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class KnowledgeChunk(Base):
    """A searchable chunk of a knowledge document with its vector embedding.

    Embeddings are stored as JSON float arrays (List[Vector]) and searched
    with in-process cosine similarity. This avoids a hard dependency on
    pgvector while keeping the same retrieval behaviour for small corpora.
    """

    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"), nullable=False, index=True
    )
    opportunity_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    section: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    meta: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class UserProfile(Base):
    """A student profile used to produce recommendations."""

    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    district: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    education_level: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    course: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    institution_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    current_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    percentage: Mapped[Optional[float]] = mapped_column(Numeric, nullable=True)
    annual_income: Mapped[Optional[float]] = mapped_column(Numeric, nullable=True)
    rural_urban: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    disability_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Scheme-specific answers supplied by the student.
    additional_profile_data: Mapped[Optional[dict]] = mapped_column(
        JSON, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class SourceRegistry(Base):
    """A monitored external source for opportunity discovery.

    Tracks the base URL, crawl scope (allowed paths), optional RSS/sitemap
    entry points, monitoring schedule and rolling health indicators so an
    admin can see which sources are alive or failing.
    """

    __tablename__ = "source_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    base_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False, default="html")
    organization: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    allowed_paths: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    sitemap_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rss_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trust_level: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    monitoring_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    crawl_frequency_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    last_checked: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_successful_check: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    docs_discovered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    docs_changed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    response_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Discovery(Base):
    """A discovered document awaiting admin review (Phase 6).

    One row per candidate document discovered from a monitored source. Tracks
    the extraction/validation state, the extracted structured data, validation
    errors and a resolved duplicate reference when applicable.
    """

    __tablename__ = "discoveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("source_registry.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=DISCOVERY_DISCOVERED, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    extracted_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    validation_errors: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    duplicate_of: Mapped[Optional[int]] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    confidence: Mapped[Optional[float]] = mapped_column(Numeric, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class DiscoveryDocument(Base):
    """The stored payload behind a discovery (Phase 6).

    Keeps provenance (origin URL, size, type, hash) and the on-disk location
    of the fetched bytes so historical versions remain available after approval
    and are re-usable for re-processing.
    """

    __tablename__ = "discovery_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    discovery_id: Mapped[int] = mapped_column(
        ForeignKey("discoveries.id"), nullable=False, index=True
    )
    document_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("documents.id"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False, default="txt")
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    payload_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fetch_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )
    fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class OpportunityChange(Base):
    """A detected change to a published opportunity (Phase 6).

    Created when a newly discovered document differs from the currently
    published structured data. An admin approves or rejects each change; on
    approval the opportunity field is updated and a new document version is
    ingested and made the active retrieval source.
    """

    __tablename__ = "opportunity_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id"), nullable=False, index=True
    )
    document_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("documents.id"), nullable=True, index=True
    )
    discovery_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("discoveries.id"), nullable=True, index=True
    )
    change_type: Mapped[str] = mapped_column(String(30), nullable=False)
    field_name: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    old_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Numeric, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=CHANGE_DETECTED, index=True
    )
    detected_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class AuditLog(Base):
    """An immutable record of admin/discovery actions (Phase 6)."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    admin_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    opportunity_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    discovery_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("discoveries.id"), nullable=True, index=True
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("source_registry.id"), nullable=True, index=True
    )
    change_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("opportunity_changes.id"), nullable=True, index=True
    )
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class UserOpportunity(Base):
    """A user's saved/tracked opportunity (Phase 7).

    ``status`` reflects the *user's* own application stage - never assumed by
    the system. ``tracking_enabled`` opts the record into deadline and change
    monitoring.
    """

    __tablename__ = "user_opportunities"
    __table_args__ = (
        UniqueConstraint("user_id", "opportunity_id", name="uq_user_opportunity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id"), nullable=False, index=True
    )
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=TRACKING_SAVED, index=True
    )
    tracking_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    saved_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Notification(Base):
    """A user notification (Phase 7).

    ``in_app_enabled`` always happens (``in_app_enabled``). ``priority`` controls
    quiet-hour and external-delivery behaviour. Records delivery state so admin
    analytics can report delivered/failed/read/clicked counts.
    """

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    opportunity_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    priority: Mapped[str] = mapped_column(
        String(10), nullable=False, default=PRIORITY_NORMAL, index=True
    )
    read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    clicked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    delivered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    delivery_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="created"
    )
    delivery_provider: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), index=True
    )


class NotificationPreferences(Base):
    """Per-user notification preferences (Phase 7)."""

    __tablename__ = "notification_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id"), nullable=False, unique=True, index=True
    )
    new_matches: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deadline_reminders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deadline_changes: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    eligibility_changes: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    benefit_changes: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    opportunity_updates: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    expired_opportunities: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    quiet_hours_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    quiet_hours_start: Mapped[str] = mapped_column(String(5), nullable=False, default="22:00")
    quiet_hours_end: Mapped[str] = mapped_column(String(5), nullable=False, default="07:00")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )
class NotificationEvent(Base):
    """Ledger of notification events (Phase 7)."""

    __tablename__ = "notification_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id"), nullable=False, index=True
    )
    opportunity_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    event_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
