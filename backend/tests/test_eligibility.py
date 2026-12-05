"""Unit tests for the eligibility engine.

The engine works on plain dicts so no database is required here.
"""

from app.services.eligibility import (
    ELIGIBLE,
    FAILED,
    MATCHED,
    MISSING,
    NOT_APPLICABLE,
    NOT_ELIGIBLE,
    POTENTIALLY_ELIGIBLE,
    evaluate_eligibility,
)


def _opportunity(**overrides):
    payload = {
        "name": "Test Opp",
        "type": "scholarship",
        "provider": "Provider",
        "description": "Test",
        "state": None,
        "district": None,
        "education_level": None,
        "course": None,
        "institution_type": None,
        "category": None,
        "gender": None,
        "income_limit": None,
        "minimum_percentage": None,
        "age_min": None,
        "age_max": None,
    }
    payload.update(overrides)
    return payload


def _profile(**overrides):
    payload = {
        "age": None,
        "state": None,
        "district": None,
        "gender": None,
        "category": None,
        "education_level": None,
        "course": None,
        "institution_type": None,
        "percentage": None,
        "annual_income": None,
    }
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# Income
# ---------------------------------------------------------------------------


def test_income_below_limit_matched():
    result = evaluate_eligibility(
        _profile(annual_income=250000), _opportunity(income_limit=300000)
    )
    assert result.criteria["income"] == MATCHED
    assert result.status == ELIGIBLE


def test_income_equal_to_limit_matched():
    result = evaluate_eligibility(
        _profile(annual_income=300000), _opportunity(income_limit=300000)
    )
    assert result.criteria["income"] == MATCHED


def test_income_above_limit_failed():
    result = evaluate_eligibility(
        _profile(annual_income=400000), _opportunity(income_limit=300000)
    )
    assert result.criteria["income"] == FAILED
    assert result.status == NOT_ELIGIBLE
    assert any("income" in message.lower() for message in result.failed_criteria)


def test_income_missing_is_potentially_eligible():
    result = evaluate_eligibility(
        _profile(annual_income=None), _opportunity(income_limit=300000)
    )
    assert result.criteria["income"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE
    assert "Income" in result.missing_information


def test_no_income_restriction_not_applicable():
    result = evaluate_eligibility(
        _profile(annual_income=900000), _opportunity(income_limit=None)
    )
    assert result.criteria["income"] == NOT_APPLICABLE
    assert result.status == ELIGIBLE


# ---------------------------------------------------------------------------
# Age
# ---------------------------------------------------------------------------


def test_age_within_range_matched():
    result = evaluate_eligibility(
        _profile(age=21), _opportunity(age_min=18, age_max=25)
    )
    assert result.criteria["age"] == MATCHED


def test_age_at_minimum_matched():
    result = evaluate_eligibility(_profile(age=18), _opportunity(age_min=18, age_max=25))
    assert result.criteria["age"] == MATCHED


def test_age_at_maximum_matched():
    result = evaluate_eligibility(_profile(age=25), _opportunity(age_min=18, age_max=25))
    assert result.criteria["age"] == MATCHED


def test_age_below_minimum_failed():
    result = evaluate_eligibility(_profile(age=17), _opportunity(age_min=18, age_max=25))
    assert result.criteria["age"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_age_above_maximum_failed():
    result = evaluate_eligibility(_profile(age=28), _opportunity(age_min=18, age_max=25))
    assert result.criteria["age"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_age_missing_not_failed():
    result = evaluate_eligibility(_profile(age=None), _opportunity(age_max=25))
    assert result.criteria["age"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


def test_age_not_applicable_when_unset():
    result = evaluate_eligibility(_profile(age=50), _opportunity(age_min=None, age_max=None))
    assert result.criteria["age"] == NOT_APPLICABLE
    assert result.status == ELIGIBLE


# ---------------------------------------------------------------------------
# Academic percentage
# ---------------------------------------------------------------------------


def test_percentage_above_minimum_matched():
    result = evaluate_eligibility(
        _profile(percentage=82), _opportunity(minimum_percentage=75)
    )
    assert result.criteria["percentage"] == MATCHED


def test_percentage_equal_minimum_matched():
    result = evaluate_eligibility(
        _profile(percentage=75), _opportunity(minimum_percentage=75)
    )
    assert result.criteria["percentage"] == MATCHED


def test_percentage_below_minimum_failed():
    result = evaluate_eligibility(
        _profile(percentage=68), _opportunity(minimum_percentage=75)
    )
    assert result.criteria["percentage"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_percentage_missing_missing():
    result = evaluate_eligibility(
        _profile(percentage=None), _opportunity(minimum_percentage=75)
    )
    assert result.criteria["percentage"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


def test_percentage_not_applicable():
    result = evaluate_eligibility(
        _profile(percentage=40), _opportunity(minimum_percentage=None)
    )
    assert result.criteria["percentage"] == NOT_APPLICABLE


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


def test_state_exact_match_matched():
    result = evaluate_eligibility(
        _profile(state="Tamil Nadu"), _opportunity(state="Tamil Nadu")
    )
    assert result.criteria["state"] == MATCHED


def test_state_different_case_matched():
    result = evaluate_eligibility(
        _profile(state="tamil nadu"), _opportunity(state="TAMIL NADU")
    )
    assert result.criteria["state"] == MATCHED


def test_state_wrong_state_failed():
    result = evaluate_eligibility(
        _profile(state="Kerala"), _opportunity(state="Tamil Nadu")
    )
    assert result.criteria["state"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_state_missing_missing():
    result = evaluate_eligibility(_profile(state=None), _opportunity(state="Tamil Nadu"))
    assert result.criteria["state"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


def test_state_not_applicable_for_national_scheme():
    result = evaluate_eligibility(_profile(state="Kerala"), _opportunity(state=None))
    assert result.criteria["state"] == NOT_APPLICABLE
    assert result.status == ELIGIBLE


# ---------------------------------------------------------------------------
# Education level
# ---------------------------------------------------------------------------


def test_education_matching_level_matched():
    result = evaluate_eligibility(
        _profile(education_level="Postgraduate"),
        _opportunity(education_level="Undergraduate, Postgraduate"),
    )
    assert result.criteria["education_level"] == MATCHED


def test_education_alias_matched():
    result = evaluate_eligibility(
        _profile(education_level="PG"), _opportunity(education_level="Postgraduate")
    )
    assert result.criteria["education_level"] == MATCHED


def test_education_different_level_failed():
    result = evaluate_eligibility(
        _profile(education_level="Undergraduate"), _opportunity(education_level="Doctoral")
    )
    assert result.criteria["education_level"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_education_missing_missing():
    result = evaluate_eligibility(
        _profile(education_level=None), _opportunity(education_level="Postgraduate")
    )
    assert result.criteria["education_level"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


def test_education_not_applicable():
    result = evaluate_eligibility(
        _profile(education_level="Undergraduate"), _opportunity(education_level=None)
    )
    assert result.criteria["education_level"] == NOT_APPLICABLE


# ---------------------------------------------------------------------------
# Course
# ---------------------------------------------------------------------------


def test_course_exact_match_matched():
    result = evaluate_eligibility(
        _profile(course="Computer Science"), _opportunity(course="Computer Science")
    )
    assert result.criteria["course"] == MATCHED


def test_course_normalized_match_matched():
    result = evaluate_eligibility(
        _profile(course="MSc Data Science"), _opportunity(course="Data Science")
    )
    assert result.criteria["course"] == MATCHED


def test_course_keyword_match_matched():
    result = evaluate_eligibility(
        _profile(course="MSc Environmental Science"),
        _opportunity(course="Natural and basic sciences"),
    )
    assert result.criteria["course"] == MATCHED


def test_course_any_matches_everything():
    result = evaluate_eligibility(
        _profile(course="Anything At All"), _opportunity(course="All streams")
    )
    assert result.criteria["course"] == NOT_APPLICABLE
    assert result.status == ELIGIBLE


def test_course_missing_missing():
    result = evaluate_eligibility(
        _profile(course=None), _opportunity(course="Technical and professional courses")
    )
    assert result.criteria["course"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


def test_course_different_course_failed():
    result = evaluate_eligibility(
        _profile(course="MSc Data Analytics"),
        _opportunity(course="Natural and basic sciences"),
    )
    assert result.criteria["course"] == FAILED
    assert result.status == NOT_ELIGIBLE


# ---------------------------------------------------------------------------
# Category
# ---------------------------------------------------------------------------


def test_category_match_matched():
    result = evaluate_eligibility(_profile(category="SC"), _opportunity(category="SC, ST"))
    assert result.criteria["category"] == MATCHED


def test_category_alias_match_matched():
    result = evaluate_eligibility(
        _profile(category="Scheduled Caste"), _opportunity(category="SC")
    )
    assert result.criteria["category"] == MATCHED


def test_category_mismatch_failed():
    result = evaluate_eligibility(
        _profile(category="General"), _opportunity(category="SC, ST")
    )
    assert result.criteria["category"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_category_missing_missing():
    result = evaluate_eligibility(_profile(category=None), _opportunity(category="Minority"))
    assert result.criteria["category"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


# ---------------------------------------------------------------------------
# Gender
# ---------------------------------------------------------------------------


def test_gender_match_matched():
    result = evaluate_eligibility(_profile(gender="female"), _opportunity(gender="Female"))
    assert result.criteria["gender"] == MATCHED


def test_gender_mismatch_failed():
    result = evaluate_eligibility(_profile(gender="Male"), _opportunity(gender="Female"))
    assert result.criteria["gender"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_gender_missing_missing():
    result = evaluate_eligibility(_profile(gender=None), _opportunity(gender="Female"))
    assert result.criteria["gender"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


# ---------------------------------------------------------------------------
# Institution type
# ---------------------------------------------------------------------------


def test_institution_type_match_matched():
    result = evaluate_eligibility(
        _profile(institution_type="Government"),
        _opportunity(institution_type="Government / Government-aided"),
    )
    assert result.criteria["institution_type"] == MATCHED


def test_institution_type_clear_mismatch_failed():
    result = evaluate_eligibility(
        _profile(institution_type="Private"),
        _opportunity(institution_type="Government / Government-aided"),
    )
    assert result.criteria["institution_type"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_institution_type_accreditation_marker_is_missing():
    result = evaluate_eligibility(
        _profile(institution_type="Private"), _opportunity(institution_type="AICTE-approved")
    )
    assert result.criteria["institution_type"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


def test_institution_type_missing_missing():
    result = evaluate_eligibility(
        _profile(institution_type=None), _opportunity(institution_type="AICTE-approved")
    )
    assert result.criteria["institution_type"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE


# ---------------------------------------------------------------------------
# Aggregation / status
# ---------------------------------------------------------------------------


def test_fully_matching_profile_is_eligible():
    result = evaluate_eligibility(
        _profile(
            age=21,
            state="Tamil Nadu",
            education_level="Postgraduate",
            annual_income=250000,
            percentage=82,
        ),
        _opportunity(
            state="Tamil Nadu",
            education_level="Postgraduate",
            income_limit=300000,
            minimum_percentage=75,
            age_min=18,
            age_max=25,
        ),
    )
    assert result.status == ELIGIBLE
    assert set(result.matched_criteria) == {"Income", "Education level", "State", "Academic percentage", "Age"}
    assert result.failed_criteria == []
    assert result.missing_information == []


def test_single_failure_overrides_missing_to_not_eligible():
    result = evaluate_eligibility(
        _profile(annual_income=500000, age=None),
        _opportunity(income_limit=300000, age_max=25),
    )
    assert result.status == NOT_ELIGIBLE
    assert result.criteria["age"] == MISSING


def test_no_restrictions_is_eligible():
    result = evaluate_eligibility(_profile(age=30, state="Kerala"), _opportunity())
    assert result.status == ELIGIBLE
    assert result.messages == {}

# ---------------------------------------------------------------------------
# Additional scheme-specific requirements
# ---------------------------------------------------------------------------


def test_additional_requirement_missing_is_potentially_eligible():
    result = evaluate_eligibility(
        _profile(percentage=90),
        _opportunity(
            additional_requirements={
                "class_12_percentage": {
                    "label": "Class XII percentage",
                    "operator": "gte",
                    "value": 80,
                    "required": True,
                }
            }
        ),
    )

    assert result.criteria["additional:class_12_percentage"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE
    assert "Class XII percentage" in result.missing_information


def test_additional_requirement_gte_matched():
    result = evaluate_eligibility(
        _profile(
            additional_profile_data={"class_12_percentage": 85}
        ),
        _opportunity(
            additional_requirements={
                "class_12_percentage": {
                    "label": "Class XII percentage",
                    "operator": "gte",
                    "value": 80,
                    "required": True,
                }
            }
        ),
    )

    assert result.criteria["additional:class_12_percentage"] == MATCHED
    assert result.status == ELIGIBLE


def test_additional_requirement_gte_failed():
    result = evaluate_eligibility(
        _profile(
            additional_profile_data={"class_12_percentage": 75}
        ),
        _opportunity(
            additional_requirements={
                "class_12_percentage": {
                    "label": "Class XII percentage",
                    "operator": "gte",
                    "value": 80,
                    "required": True,
                }
            }
        ),
    )

    assert result.criteria["additional:class_12_percentage"] == FAILED
    assert result.status == NOT_ELIGIBLE


def test_optional_additional_requirement_missing_does_not_block_eligibility():
    result = evaluate_eligibility(
        _profile(),
        _opportunity(
            additional_requirements={
                "hostel_required": {
                    "label": "Hostel requirement",
                    "operator": "equals",
                    "value": True,
                    "required": False,
                }
            }
        ),
    )

    assert result.criteria["additional:hostel_required"] == NOT_APPLICABLE
    assert result.status == ELIGIBLE


def test_general_percentage_is_not_used_as_class_12_percentage():
    result = evaluate_eligibility(
        _profile(
            percentage=95,
            additional_profile_data={},
        ),
        _opportunity(
            additional_requirements={
                "class_12_percentage": {
                    "label": "Class XII percentage",
                    "operator": "gte",
                    "value": 80,
                    "required": True,
                }
            }
        ),
    )

    assert result.criteria["additional:class_12_percentage"] == MISSING
    assert result.status == POTENTIALLY_ELIGIBLE
