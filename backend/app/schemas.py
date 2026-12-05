
"""Pydantic schemas for API request/response validation."""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import (
    NOTIFICATION_PRIORITIES,
    NOTIFICATION_TYPES,
    OPPORTUNITY_TYPES,
    TRACKING_STATUSES,
)

# ---------------------------------------------------------------------------
# Phase 7: tracking
# ---------------------------------------------------------------------------


class TrackedOpportunitySummary(BaseModel):
    """A tracked opportunity with deadline + user status (dashboard/list)."""

    opportunity_id: int
    name: str
    type: str
    provider: str
    status: str
    tracking_enabled: bool
    deadline: Optional[date] = None
    deadline_bucket: str = "later"
    deadline_label: str = ""
    days_remaining: Optional[int] = None
    saved_at: datetime
    updated_at: datetime


class TrackedOpportunityDetail(TrackedOpportunitySummary):
    """Full detail: includes opportunity fields for a detail/list row."""

    description: str = ""
    benefit: Optional[str] = None
    application_url: Optional[str] = None
    official_source: Optional[str] = None
    source_url: Optional[str] = None


class TrackedOpportunityListResponse(BaseModel):
    items: list[TrackedOpportunityDetail]
    total: int


class TrackedOpportunityStatusRequest(BaseModel):
    status: str = Field(min_length=1, max_length=20)


class TrackingUpdateResponse(BaseModel):
    user_id: int
    opportunity_id: int
    status: str
    tracking_enabled: bool
    message: str


# ---------------------------------------------------------------------------
# Phase 7: notifications
# ---------------------------------------------------------------------------


class NotificationItem(BaseModel):
    id: int
    user_id: int
    type: str
    title: str
    message: str
    opportunity_id: Optional[int] = None
    priority: str
    read: bool
    clicked: bool = False
    delivered: bool = False
    delivery_status: str = "created"
    delivery_provider: Optional[str] = None
    expires_at: Optional[datetime] = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationItem]
    total: int
    unread: int


class NotificationPatch(BaseModel):
    read: Optional[bool] = None


class NotificationMarkAllReadResponse(BaseModel):
    marked: int


class NotificationUnreadCount(BaseModel):
    user_id: int
    unread: int


class NotificationPreferencesModel(BaseModel):
    """Per-user notification preferences."""

    user_id: int
    new_matches: bool = True
    deadline_reminders: bool = True
    deadline_changes: bool = True
    eligibility_changes: bool = True
    benefit_changes: bool = True
    opportunity_updates: bool = True
    expired_opportunities: bool = True
    in_app_enabled: bool = True
    email_enabled: bool = False
    quiet_hours_enabled: bool = False
    quiet_hours_start: str = "22:00"
    quiet_hours_end: str = "07:00"


class NotificationPreferencesUpdate(BaseModel):
    new_matches: Optional[bool] = None
    deadline_reminders: Optional[bool] = None
    deadline_changes: Optional[bool] = None
    eligibility_changes: Optional[bool] = None
    benefit_changes: Optional[bool] = None
    opportunity_updates: Optional[bool] = None
    expired_opportunities: Optional[bool] = None
    in_app_enabled: Optional[bool] = None
    email_enabled: Optional[bool] = None
    quiet_hours_enabled: Optional[bool] = None
    quiet_hours_start: Optional[str] = Field(default=None, min_length=5, max_length=5)
    quiet_hours_end: Optional[str] = Field(default=None, min_length=5, max_length=5)


# ---------------------------------------------------------------------------
# Admin analytics
# ---------------------------------------------------------------------------


class NotificationAnalytics(BaseModel):
    total: int
    read: int
    unread: int
    delivered: int
    failed: int
    clicked: int
    by_type: dict = {}
    recent: list[NotificationItem] = []


# ---------------------------------------------------------------------------
# Opportunities
# ---------------------------------------------------------------------------


class OpportunityBase(BaseModel):
    """Shared opportunity fields."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    type: str
    provider: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    state: Optional[str] = Field(default=None, max_length=100)
    district: Optional[str] = Field(default=None, max_length=100)
    education_level: Optional[str] = Field(default=None, max_length=255)
    course: Optional[str] = Field(default=None, max_length=255)
    institution_type: Optional[str] = Field(default=None, max_length=100)
    category: Optional[str] = Field(default=None, max_length=100)
    gender: Optional[str] = Field(default=None, max_length=20)
    income_limit: Optional[float] = Field(default=None, ge=0)
    minimum_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    age_min: Optional[int] = Field(default=None, ge=0)
    age_max: Optional[int] = Field(default=None, ge=0)
    benefit: Optional[str] = None
    documents: Optional[list[str]] = None

    # Scheme-specific eligibility conditions.
    additional_requirements: Optional[dict] = None

    application_url: Optional[str] = None
    official_source: Optional[str] = Field(default=None, max_length=255)
    source_url: Optional[str] = None
    deadline: Optional[date] = None
    last_verified: Optional[date] = None
    status: bool = True

    @field_validator("type")
    @classmethod
    def validate_type(cls, value: str) -> str:
        value = value.strip()
        if value not in OPPORTUNITY_TYPES:
            raise ValueError(
                f"type must be one of: {', '.join(OPPORTUNITY_TYPES)}"
            )
        return value

    @field_validator("age_min", "age_max")
    @classmethod
    def validate_age(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and not (0 <= value <= 120):
            raise ValueError("age must be between 0 and 120")
        return value


class OpportunityCreate(OpportunityBase):
    """Fields accepted when creating an opportunity."""


class OpportunityUpdate(OpportunityBase):
    """Fields accepted when updating an opportunity."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    provider: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, min_length=1)


class OpportunityResponse(OpportunityBase):
    """Opportunity as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class OpportunityListResponse(BaseModel):
    """Paginated opportunity listing."""

    items: list[OpportunityResponse]
    page: int
    page_size: int
    total: int
    total_pages: int


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------


class ProfileBase(BaseModel):
    """Shared profile fields. All fields are optional so that a profile can
    be built up gradually (a future chatbot may collect information in
    steps)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    age: Optional[int] = Field(default=None, ge=0, le=120)
    state: Optional[str] = Field(default=None, max_length=100)
    district: Optional[str] = Field(default=None, max_length=100)
    gender: Optional[str] = Field(default=None, max_length=20)
    category: Optional[str] = Field(default=None, max_length=100)
    education_level: Optional[str] = Field(default=None, max_length=100)
    course: Optional[str] = Field(default=None, max_length=255)
    institution_type: Optional[str] = Field(default=None, max_length=100)
    current_year: Optional[int] = Field(default=None, gt=0, le=10)
    percentage: Optional[float] = Field(default=None, ge=0, le=100)
    annual_income: Optional[float] = Field(default=None, ge=0)
    rural_urban: Optional[str] = Field(default=None, max_length=20)
    disability_status: Optional[str] = Field(default=None, max_length=50)

    # Scheme-specific answers supplied by the student.
    additional_profile_data: Optional[dict] = None


class ProfileCreate(ProfileBase):
    """Fields accepted when creating a profile."""


class ProfileUpdate(ProfileBase):
    """Fields accepted when updating a profile. All optional for partial updates."""


class ProfileResponse(ProfileBase):
    """Profile as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------


class RecommendationItem(BaseModel):
    """A single recommendation for a user profile."""

    opportunity_id: int
    name: str
    type: str
    provider: str
    eligibility_status: str
    match_score: int
    match_level: str
    matched_criteria: list[str] = []
    missing_information: list[str] = []
    failed_criteria: list[str] = []
    explanations: list[str] = []
    benefit: Optional[str] = None
    deadline: Optional[date] = None
    application_url: Optional[str] = None


class RecommendationResponse(BaseModel):
    """Ranked recommendation results."""

    recommendations: list[RecommendationItem]
    total_found: int


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    """A user message within a chat session."""

    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: Optional[str] = Field(default=None, max_length=64)
    message: str = Field(min_length=1)


class QuestionMeta(BaseModel):
    """Structured metadata describing a question being asked."""

    field: str
    message: str
    priority: int
    required: bool = False
    reason: str = ""
    input_type: str = "text"
    options: list[str] = []


class ChatResponse(BaseModel):
    """The full chat turn response."""

    session_id: str
    message: str
    intent: str
    requirement: dict = {}
    profile: dict = {}
    asked_fields: list[str] = []
    question: Optional[QuestionMeta] = None
    recommendations: list[RecommendationItem] = []
    total_found: int = 0
    sources: list[dict] = []
    rag_confidence: Optional[str] = None


class ChatHistoryItem(BaseModel):
    """A single stored conversational turn."""

    role: str
    content: str
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    """Stored message history for a session."""

    session_id: str
    messages: list[ChatHistoryItem]
