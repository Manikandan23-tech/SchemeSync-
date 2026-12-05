
"""Adaptive question engine.

Selects the single most useful missing piece of information to ask next.
Priorities are contextual: they depend on the opportunity types the user is
looking for and on which fields are still missing.

Supports both standard profile questions and metadata-driven,
opportunity-specific additional requirements.
"""

from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Base priorities
# ---------------------------------------------------------------------------

QUESTION_PRIORITY = {
    "opportunity_type": 100,
    "education_level": 90,
    "course": 85,
    "study_destination": 80,
    "state": 80,
    "annual_income": 75,
    "percentage": 70,
    "institution_type": 60,
    "category": 55,
    "age": 50,
    "district": 40,
    "gender": 30,
    "purpose": 45,
}

_CONTEXT_TUNING = {
    "scholarship": {
        "percentage": 0,
        "category": 0,
        "annual_income": 0,
    },
    "education_loan": {
        "study_destination": 20,
        "purpose": 10,
        "course": 5,
        "percentage": -15,
    },
    "government_scheme": {
        "state": 10,
        "district": 20,
        "annual_income": 5,
        "category": 5,
        "age": 10,
    },
    "fellowship": {
        "purpose": 25,
        "education_level": 5,
        "course": 5,
    },
    "grant": {
        "purpose": 25,
        "education_level": 5,
        "course": 5,
    },
}

_QUESTION_SPECS = {
    "opportunity_type": {
        "message": "What kind of opportunity are you looking for?",
        "reason": "Helps me focus the search on the right opportunities",
        "input_type": "quick_replies",
        "options": [
            "Scholarships",
            "Education Loans",
            "Government Schemes",
            "Fellowships",
            "All",
        ],
        "required": True,
    },
    "education_level": {
        "message": "What are you currently studying?",
        "reason": "Most scholarships are limited to specific study levels",
        "input_type": "select",
        "options": [
            "Secondary",
            "Undergraduate",
            "Postgraduate",
            "Doctoral",
            "Diploma",
            "ITI",
        ],
    },
    "course": {
        "message": "What course or field are you studying?",
        "reason": "Helps match course-specific opportunities",
        "input_type": "text",
    },
    "study_destination": {
        "message": "Are you planning to study in India or abroad?",
        "reason": "Some loans and schemes are specific to overseas studies",
        "input_type": "quick_replies",
        "options": ["Study in India", "Study Abroad"],
    },
    "state": {
        "message": "Which state are you studying or living in?",
        "reason": "Several schemes are state-specific",
        "input_type": "text",
    },
    "annual_income": {
        "message": "What's your approximate annual family income?",
        "reason": "Many scholarships have family income limits",
        "input_type": "ranges",
        "options": [
            "Below ₹1L",
            "₹1–2L",
            "₹2–3L",
            "₹3–5L",
            "Above ₹5L",
        ],
    },
    "percentage": {
        "message": "What percentage did you score in your previous qualification?",
        "reason": "Used to check minimum academic criteria",
        "input_type": "number",
    },
    "institution_type": {
        "message": "Is your institution government, government-aided, or private?",
        "reason": "Some schemes require a specific institution type",
        "input_type": "select",
        "options": ["Private", "Government", "Government-aided"],
    },
    "category": {
        "message": "Which category do you belong to?",
        "reason": "Some scholarships are reserved for specific categories",
        "input_type": "select",
        "options": [
            "General",
            "SC",
            "ST",
            "BC",
            "MBC",
            "DNC",
            "OBC",
            "Minority",
        ],
    },
    "age": {
        "message": "How old are you?",
        "reason": "A few schemes have age limits",
        "input_type": "number",
    },
    "district": {
        "message": "Which district are you in?",
        "reason": "A few state schemes are limited to specific areas",
        "input_type": "text",
    },
    "gender": {
        "message": "Which gender do you identify as?",
        "reason": "A few scholarships are for specific genders",
        "input_type": "select",
        "options": ["Female", "Male", "Other"],
    },
    "purpose": {
        "message": "What do you need the funding for?",
        "reason": "Helps pick the right type of support",
        "input_type": "text",
    },
}


@dataclass
class Question:
    """A question to ask the user, with structured metadata."""

    field: str
    message: str
    priority: int
    required: bool = False
    reason: str = ""
    input_type: str = "text"
    options: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "field": self.field,
            "message": self.message,
            "priority": self.priority,
            "required": self.required,
            "reason": self.reason,
            "input_type": self.input_type,
            "options": self.options,
        }


# ---------------------------------------------------------------------------
# Askable fields
# ---------------------------------------------------------------------------

_ASKABLE_FIELDS = (
    "education_level",
    "course",
    "state",
    "annual_income",
    "percentage",
    "institution_type",
    "category",
    "age",
    "district",
    "gender",
)

_RICH_PROFILE_MIN_PRIORITY = 60


def _context_priorities(opportunity_types: list) -> dict:
    """Return the contextual priority map for the requested types."""

    priorities = dict(QUESTION_PRIORITY)

    for opp_type in opportunity_types or []:
        if opp_type not in _CONTEXT_TUNING:
            continue

        for profile_field, delta in _CONTEXT_TUNING[opp_type].items():
            priorities[profile_field] = (
                priorities.get(profile_field, 50) + delta
            )

    return priorities


# ---------------------------------------------------------------------------
# Additional requirement questions
# ---------------------------------------------------------------------------


def _additional_requirement_question(
    profile: dict,
    additional_requirements: Optional[dict],
    asked: set,
) -> Optional[Question]:
    """Build a question for a missing mandatory additional requirement.

    Each requirement is identified by its metadata key.

    Example:

        {
            "class_12_percentage": {
                "label": "Class XII percentage",
                "question": "What percentage did you score in Class XII?",
                "operator": "gte",
                "value": 80,
                "required": True,
                "input_type": "number"
            }
        }

    The corresponding profile answer is stored under:

        profile["additional_profile_data"]["class_12_percentage"]

    The question field is returned as:

        additional:class_12_percentage
    """

    if not isinstance(additional_requirements, dict):
        return None

    profile_data = profile.get("additional_profile_data") or {}

    if not isinstance(profile_data, dict):
        profile_data = {}

    for key, config in additional_requirements.items():

        if not isinstance(config, dict):
            continue

        question_field = f"additional:{key}"

        # Do not ask the same question repeatedly.
        if question_field in asked or key in asked:
            continue

        # Optional requirements do not need to be asked.
        if config.get("required", True) is False:
            continue

        # Already answered.
        answer = profile_data.get(key)

        if answer is not None and answer != "":
            continue

        label = config.get("label") or key.replace("_", " ").title()

        message = (
            config.get("question")
            or config.get("message")
            or f"What is your {label.lower()}?"
        )

        return Question(
            field=question_field,
            message=message,
            priority=int(config.get("priority", 65)),
            required=True,
            reason=config.get(
                "reason",
                f"Required to determine eligibility for {label}.",
            ),
            input_type=config.get("input_type", "text"),
            options=config.get("options") or [],
        )

    return None


# ---------------------------------------------------------------------------
# Main question selection
# ---------------------------------------------------------------------------


def next_question(
    profile: dict,
    requirement: dict,
    asked_fields: Optional[list] = None,
    additional_requirements: Optional[dict] = None,
) -> Optional[Question]:
    """Pick the most valuable unanswered question.

    Parameters
    ----------
    profile:
        Current structured user profile.

    requirement:
        Holds opportunity_types, purpose and study_destination.

    asked_fields:
        Fields already asked by the chatbot.

    additional_requirements:
        Optional metadata from relevant opportunities. Only missing mandatory
        additional requirements are considered.

    The additional_requirements argument is optional to preserve compatibility
    with existing callers.
    """

    asked = set(asked_fields or [])

    priorities = _context_priorities(
        requirement.get("opportunity_types") or []
    )

    # Ask opportunity type first when the user has not specified a goal.
    if (
        not requirement.get("opportunity_types")
        and "opportunity_type" not in asked
    ):
        spec = _QUESTION_SPECS["opportunity_type"]

        return Question(
            field="opportunity_type",
            message=spec["message"],
            priority=priorities["opportunity_type"],
            required=True,
            reason=spec["reason"],
            input_type=spec["input_type"],
            options=spec["options"],
        )

    # Requirement-level questions.
    req_field = _missing_requirement_field(
        requirement,
        priorities,
        asked,
    )

    if req_field:
        return _build(req_field, priorities)

    # Opportunity-specific questions.
    additional_question = _additional_requirement_question(
        profile,
        additional_requirements,
        asked,
    )

    if additional_question:
        return additional_question

    # Standard profile questions.
    rich = sum(
        1
        for profile_field in HIGH_VALUE_FIELDS
        if profile.get(profile_field) is not None
    )

    rich = rich >= MIN_READY_FIELDS

    for profile_field, priority in sorted(
        priorities.items(),
        key=lambda item: item[1],
        reverse=True,
    ):
        if profile_field not in _ASKABLE_FIELDS:
            continue

        if profile_field in asked:
            continue

        if profile.get(profile_field) is None:

            if rich and priority < _RICH_PROFILE_MIN_PRIORITY:
                continue

            spec = _QUESTION_SPECS[profile_field]

            return Question(
                field=profile_field,
                message=spec["message"],
                priority=priority,
                required=False,
                reason=spec.get("reason", ""),
                input_type=spec.get("input_type", "text"),
                options=spec.get("options", []),
            )

    return None


def _missing_requirement_field(
    requirement: dict,
    priorities: dict,
    asked: set,
) -> Optional[str]:
    """Return a missing requirement-level field worth asking about."""

    opportunity_types = requirement.get("opportunity_types") or []

    if "education_loan" in opportunity_types:
        if (
            requirement.get("study_destination") is None
            and "study_destination" not in asked
        ):
            return "study_destination"

    if (
        requirement.get("purpose") is None
        and "purpose" not in asked
    ):
        if any(
            opp_type in opportunity_types
            for opp_type in (
                "fellowship",
                "grant",
                "education_loan",
            )
        ):
            return "purpose"

    return None


def _build(profile_field: str, priorities: dict) -> Question:
    """Build a standard question from its specification."""

    spec = _QUESTION_SPECS[profile_field]

    return Question(
        field=profile_field,
        message=spec["message"],
        priority=priorities.get(profile_field, 50),
        required=False,
        reason=spec.get("reason", ""),
        input_type=spec.get("input_type", "text"),
        options=spec.get("options", []),
    )


# ---------------------------------------------------------------------------
# Recommendation readiness
# ---------------------------------------------------------------------------

HIGH_VALUE_FIELDS = (
    "education_level",
    "course",
    "state",
    "annual_income",
    "percentage",
)

MIN_READY_FIELDS = 5
MAX_QUESTIONS_BEFORE_FALLBACK = 6


def is_ready_for_recommendation(
    profile: dict,
    requirement: dict,
    questions_asked: int = 0,
) -> bool:
    """Return True when enough information exists for a useful search.

    Requires an opportunity type (or purpose) and a reasonable number of
    high-value profile fields. After too many questions, fall back to a
    search rather than interrogating the user further.
    """

    has_goal = bool(
        requirement.get("opportunity_types")
        or requirement.get("purpose")
        or requirement.get("study_destination")
    )

    if not has_goal:
        return False

    present = sum(
        1
        for profile_field in HIGH_VALUE_FIELDS
        if profile.get(profile_field) is not None
    )

    if present >= MIN_READY_FIELDS:
        return True

    if questions_asked >= MAX_QUESTIONS_BEFORE_FALLBACK:
        return True

    return False


def remaining_high_value(profile: dict) -> list[str]:
    """Return high-value fields still missing from the profile."""

    return [
        profile_field
        for profile_field in HIGH_VALUE_FIELDS
        if profile.get(profile_field) is None
    ]
