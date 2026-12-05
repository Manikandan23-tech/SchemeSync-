
"""Deterministic eligibility engine.

Evaluates a user profile against an opportunity and returns one of:

    eligible
    potentially_eligible
    not_eligible

A criterion is only evaluated when the opportunity specifies it. Missing
user information never causes a failure — it produces ``potentially_eligible``
at most. This module is the single source of truth for eligibility and is
intentionally independent of the recommendation engine.

Scheme-specific conditions are supported through:
    Opportunity.additional_requirements
    UserProfile.additional_profile_data
"""

from dataclasses import dataclass

from app.services import normalization as norm


# Eligibility statuses
ELIGIBLE = "eligible"
POTENTIALLY_ELIGIBLE = "potentially_eligible"
NOT_ELIGIBLE = "not_eligible"

# Criterion states
MATCHED = "matched"
FAILED = "failed"
MISSING = "missing"
NOT_APPLICABLE = "not_applicable"

# Display labels (frontend-friendly)
_CRITERION_LABELS = {
    "age": "Age",
    "state": "State",
    "district": "District",
    "education_level": "Education level",
    "course": "Course",
    "institution_type": "Institution type",
    "category": "Category",
    "gender": "Gender",
    "income": "Income",
    "percentage": "Academic percentage",
}


@dataclass
class CriterionResult:
    """Outcome of a single eligibility criterion."""

    criterion: str
    state: str
    label: str = ""
    detail: str = ""


@dataclass
class EligibilityResult:
    """Aggregated eligibility outcome for one opportunity."""

    status: str
    criteria: dict
    matched_criteria: list
    failed_criteria: list
    missing_information: list
    messages: dict


def _field(obj, name: str):
    """Read a field from either a dict or an ORM object."""
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------


def _check_age(profile, opportunity) -> CriterionResult:
    age_min = _field(opportunity, "age_min")
    age_max = _field(opportunity, "age_max")

    if age_min is None and age_max is None:
        return CriterionResult("age", NOT_APPLICABLE)

    user_age = _field(profile, "age")

    if user_age is None:
        return CriterionResult(
            "age",
            MISSING,
            _CRITERION_LABELS["age"],
            "Age is required to determine eligibility.",
        )

    if age_min is not None and user_age < age_min:
        return CriterionResult(
            "age",
            FAILED,
            _CRITERION_LABELS["age"],
            "Your age is outside the allowed age range.",
        )

    if age_max is not None and user_age > age_max:
        return CriterionResult(
            "age",
            FAILED,
            _CRITERION_LABELS["age"],
            "Your age is outside the allowed age range.",
        )

    return CriterionResult(
        "age",
        MATCHED,
        _CRITERION_LABELS["age"],
        "Your age is within the allowed range.",
    )


def _check_state(profile, opportunity) -> CriterionResult:
    opp_state = _field(opportunity, "state")

    if not opp_state:
        return CriterionResult("state", NOT_APPLICABLE)

    user_state = _field(profile, "state")

    if not user_state:
        return CriterionResult(
            "state",
            MISSING,
            _CRITERION_LABELS["state"],
            "State is required to determine eligibility.",
        )

    if norm.normalize_state(user_state) == norm.normalize_state(opp_state):
        return CriterionResult(
            "state",
            MATCHED,
            _CRITERION_LABELS["state"],
            "Your state matches the required state.",
        )

    return CriterionResult(
        "state",
        FAILED,
        _CRITERION_LABELS["state"],
        "This opportunity is restricted to another state.",
    )


def _check_district(profile, opportunity) -> CriterionResult:
    opp_district = _field(opportunity, "district")

    if not opp_district:
        return CriterionResult("district", NOT_APPLICABLE)

    user_district = _field(profile, "district")

    if not user_district:
        return CriterionResult(
            "district",
            MISSING,
            _CRITERION_LABELS["district"],
            "District is required to determine eligibility.",
        )

    if norm.normalize_text(user_district) == norm.normalize_text(opp_district):
        return CriterionResult(
            "district",
            MATCHED,
            _CRITERION_LABELS["district"],
            "Your district matches the required district.",
        )

    return CriterionResult(
        "district",
        FAILED,
        _CRITERION_LABELS["district"],
        "This opportunity is restricted to another district.",
    )


def _check_education_level(profile, opportunity) -> CriterionResult:
    opp_levels = _field(opportunity, "education_level")

    if not opp_levels:
        return CriterionResult("education_level", NOT_APPLICABLE)

    user_level = _field(profile, "education_level")

    if not user_level:
        return CriterionResult(
            "education_level",
            MISSING,
            _CRITERION_LABELS["education_level"],
            "Education level is required to determine eligibility.",
        )

    required = norm.normalize_education_level_set(opp_levels)
    user_norm = norm.normalize_education_level(user_level)

    if user_norm in required:
        return CriterionResult(
            "education_level",
            MATCHED,
            _CRITERION_LABELS["education_level"],
            "Your education level matches the requirement.",
        )

    return CriterionResult(
        "education_level",
        FAILED,
        _CRITERION_LABELS["education_level"],
        "Your education level does not match the required level(s).",
    )


def _check_course(profile, opportunity) -> CriterionResult:
    opp_course = _field(opportunity, "course")

    if norm.is_any_course(opp_course):
        return CriterionResult("course", NOT_APPLICABLE)

    user_course = _field(profile, "course")

    if not user_course:
        return CriterionResult(
            "course",
            MISSING,
            _CRITERION_LABELS["course"],
            "Course is required to determine eligibility.",
        )

    if norm.courses_match(opp_course, user_course):
        return CriterionResult(
            "course",
            MATCHED,
            _CRITERION_LABELS["course"],
            "Your course falls within the eligible courses.",
        )

    return CriterionResult(
        "course",
        FAILED,
        _CRITERION_LABELS["course"],
        "Your course does not match the eligible course(s).",
    )


def _check_institution_type(profile, opportunity) -> CriterionResult:
    opp_inst = _field(opportunity, "institution_type")

    if not opp_inst:
        return CriterionResult("institution_type", NOT_APPLICABLE)

    user_inst = _field(profile, "institution_type")

    if not user_inst:
        return CriterionResult(
            "institution_type",
            MISSING,
            _CRITERION_LABELS["institution_type"],
            "Institution type is required to determine final eligibility.",
        )

    user_norm = norm.normalize_institution(user_inst)
    opp_set = {
        norm.normalize_institution(part)
        for part in norm.split_values(opp_inst)
    }

    if user_norm in opp_set:
        return CriterionResult(
            "institution_type",
            MATCHED,
            _CRITERION_LABELS["institution_type"],
            "Your institution type matches the requirement.",
        )

    if norm.is_accreditation_marker(opp_inst):
        return CriterionResult(
            "institution_type",
            MISSING,
            _CRITERION_LABELS["institution_type"],
            "Institution type is required to determine final eligibility.",
        )

    return CriterionResult(
        "institution_type",
        FAILED,
        _CRITERION_LABELS["institution_type"],
        "Your institution type does not match the requirement.",
    )


def _check_category(profile, opportunity) -> CriterionResult:
    opp_categories = _field(opportunity, "category")

    if not opp_categories:
        return CriterionResult("category", NOT_APPLICABLE)

    user_category = _field(profile, "category")

    if not user_category:
        return CriterionResult(
            "category",
            MISSING,
            _CRITERION_LABELS["category"],
            "Category is required to determine eligibility.",
        )

    required = norm.normalize_category_set(opp_categories)
    user_norm = norm.normalize_category(user_category)

    if user_norm in required:
        return CriterionResult(
            "category",
            MATCHED,
            _CRITERION_LABELS["category"],
            "Your category matches the eligibility category.",
        )

    return CriterionResult(
        "category",
        FAILED,
        _CRITERION_LABELS["category"],
        "Your category is not covered under this opportunity.",
    )


def _check_gender(profile, opportunity) -> CriterionResult:
    opp_gender = _field(opportunity, "gender")

    if not opp_gender:
        return CriterionResult("gender", NOT_APPLICABLE)

    user_gender = _field(profile, "gender")

    if not user_gender:
        return CriterionResult(
            "gender",
            MISSING,
            _CRITERION_LABELS["gender"],
            "Gender is required to determine eligibility.",
        )

    if norm.normalize_gender(user_gender) == norm.normalize_gender(opp_gender):
        return CriterionResult(
            "gender",
            MATCHED,
            _CRITERION_LABELS["gender"],
            "Your gender matches the eligibility requirement.",
        )

    return CriterionResult(
        "gender",
        FAILED,
        _CRITERION_LABELS["gender"],
        "Your gender is not eligible for this opportunity.",
    )


def _check_income(profile, opportunity) -> CriterionResult:
    income_limit = _field(opportunity, "income_limit")

    if income_limit is None:
        return CriterionResult("income", NOT_APPLICABLE)

    user_income = _field(profile, "annual_income")

    if user_income is None:
        return CriterionResult(
            "income",
            MISSING,
            _CRITERION_LABELS["income"],
            "Annual income is required to determine eligibility.",
        )

    if float(user_income) <= float(income_limit):
        return CriterionResult(
            "income",
            MATCHED,
            _CRITERION_LABELS["income"],
            "Your annual income is within the allowed limit.",
        )

    return CriterionResult(
        "income",
        FAILED,
        _CRITERION_LABELS["income"],
        "Your annual income exceeds the stated income limit.",
    )


def _check_percentage(profile, opportunity) -> CriterionResult:
    minimum_percentage = _field(opportunity, "minimum_percentage")

    if minimum_percentage is None:
        return CriterionResult("percentage", NOT_APPLICABLE)

    user_percentage = _field(profile, "percentage")

    if user_percentage is None:
        return CriterionResult(
            "percentage",
            MISSING,
            _CRITERION_LABELS["percentage"],
            "Academic percentage is required to determine eligibility.",
        )

    if float(user_percentage) >= float(minimum_percentage):
        return CriterionResult(
            "percentage",
            MATCHED,
            _CRITERION_LABELS["percentage"],
            "Your academic percentage satisfies the requirement.",
        )

    return CriterionResult(
        "percentage",
        FAILED,
        _CRITERION_LABELS["percentage"],
        "Your academic percentage is below the required minimum.",
    )


# ---------------------------------------------------------------------------
# Scheme-specific additional requirements
# ---------------------------------------------------------------------------


def _additional_values_equal(actual, expected) -> bool:
    """Compare additional answers without confusing booleans and numbers."""

    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected

    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return float(actual) == float(expected)

    if isinstance(actual, str) and isinstance(expected, str):
        return norm.normalize_text(actual) == norm.normalize_text(expected)

    return actual == expected


def _check_additional_requirements(profile, opportunity) -> list:
    """Evaluate metadata-defined scheme-specific eligibility conditions.

    Example opportunity metadata:

        {
            "class_12_percentage": {
                "label": "Class XII percentage",
                "operator": "gte",
                "value": 80,
                "required": True
            }
        }

    Corresponding profile data:

        {
            "class_12_percentage": 85
        }
    """

    requirements = _field(opportunity, "additional_requirements") or {}
    profile_data = _field(profile, "additional_profile_data") or {}

    if not isinstance(requirements, dict):
        return []

    if not isinstance(profile_data, dict):
        profile_data = {}

    results = []

    for key, config in requirements.items():
        criterion = f"additional:{key}"

        if not isinstance(config, dict):
            results.append(
                CriterionResult(
                    criterion,
                    MISSING,
                    key.replace("_", " ").title(),
                    f"The eligibility configuration for {key} is invalid.",
                )
            )
            continue

        label = config.get("label") or key.replace("_", " ").title()
        operator = config.get("operator", "equals")
        expected = config.get("value")
        required = config.get("required", True)
        actual = profile_data.get(key)

        # Missing user information
        if actual is None or actual == "":
            if required:
                results.append(
                    CriterionResult(
                        criterion,
                        MISSING,
                        label,
                        f"{label} is required to determine eligibility.",
                    )
                )
            else:
                results.append(
                    CriterionResult(criterion, NOT_APPLICABLE)
                )
            continue

        # Missing or invalid opportunity configuration
        if expected is None:
            results.append(
                CriterionResult(
                    criterion,
                    MISSING,
                    label,
                    f"The eligibility requirement for {label} is not configured.",
                )
            )
            continue

        matched = False

        if operator == "equals":
            matched = _additional_values_equal(actual, expected)

        elif operator in ("gte", "lte"):
            try:
                actual_number = float(actual)
                expected_number = float(expected)

                if operator == "gte":
                    matched = actual_number >= expected_number
                else:
                    matched = actual_number <= expected_number

            except (TypeError, ValueError):
                results.append(
                    CriterionResult(
                        criterion,
                        MISSING,
                        label,
                        f"A valid numeric answer is required for {label}.",
                    )
                )
                continue

        elif operator == "in":
            allowed_values = (
                expected if isinstance(expected, list) else [expected]
            )

            matched = any(
                _additional_values_equal(actual, item)
                for item in allowed_values
            )

        else:
            results.append(
                CriterionResult(
                    criterion,
                    MISSING,
                    label,
                    f"The eligibility condition for {label} cannot be verified.",
                )
            )
            continue

        if matched:
            results.append(
                CriterionResult(
                    criterion,
                    MATCHED,
                    label,
                    f"Your {label.lower()} satisfies the requirement.",
                )
            )
        else:
            results.append(
                CriterionResult(
                    criterion,
                    FAILED,
                    label,
                    f"Your {label.lower()} does not satisfy the requirement.",
                )
            )

    return results


# ---------------------------------------------------------------------------
# Evaluation order
# ---------------------------------------------------------------------------

_CHECKS = (
    _check_income,
    _check_education_level,
    _check_state,
    _check_district,
    _check_course,
    _check_institution_type,
    _check_category,
    _check_gender,
    _check_percentage,
    _check_age,
)


def evaluate_eligibility(profile, opportunity) -> EligibilityResult:
    """Evaluate a profile against an opportunity.

    Both ``profile`` and ``opportunity`` may be plain dicts or ORM objects.
    Returns an :class:`EligibilityResult`.
    """

    results = [
        check(profile, opportunity)
        for check in _CHECKS
    ]

    # Evaluate scheme-specific metadata conditions as well.
    results.extend(
        _check_additional_requirements(profile, opportunity)
    )

    criteria = {
        result.criterion: result.state
        for result in results
    }

    matched = [
        result.label
        for result in results
        if result.state == MATCHED
    ]

    failed = [
        result.detail
        for result in results
        if result.state == FAILED
    ]

    missing = [
        result.label
        for result in results
        if result.state == MISSING
    ]

    messages = {
        result.criterion: result.detail
        for result in results
        if result.state != NOT_APPLICABLE
    }

    if failed:
        status = NOT_ELIGIBLE
    elif missing:
        status = POTENTIALLY_ELIGIBLE
    else:
        status = ELIGIBLE

    return EligibilityResult(
        status=status,
        criteria=criteria,
        matched_criteria=matched,
        failed_criteria=failed,
        missing_information=missing,
        messages=messages,
    )
