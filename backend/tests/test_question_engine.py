"""Tests for the adaptive question engine."""

from app.services import question_engine as qe


def _profile(**overrides):
    profile = {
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
        "rural_urban": None,
        "disability_status": None,
    }
    profile.update(overrides)
    return profile


def _requirement(**overrides):
    requirement = {"opportunity_types": [], "purpose": None, "study_destination": None}
    requirement.update(overrides)
    return requirement


def test_asks_opportunity_type_first():
    question = qe.next_question(_profile(), _requirement())
    assert question is not None
    assert question.field == "opportunity_type"
    assert question.input_type == "quick_replies"
    assert question.options


def test_asks_education_level_for_scholarship():
    question = qe.next_question(
        _profile(), _requirement(opportunity_types=["scholarship"])
    )
    assert question.field == "education_level"


def test_does_not_repeat_course():
    # Profile already has education + course -> the next question must not be
    # "course" or "education_level".
    question = qe.next_question(
        _profile(education_level="Postgraduate", course="MSc Data Analytics"),
        _requirement(opportunity_types=["scholarship"]),
    )
    assert question.field in ("state", "annual_income")


def test_does_not_repeat_asked_fields():
    question = qe.next_question(
        _profile(),
        _requirement(opportunity_types=["scholarship"]),
        asked_fields=["education_level"],
    )
    assert question.field != "education_level"


def test_loan_asks_study_destination():
    question = qe.next_question(
        _profile(education_level="Postgraduate", course="MSc", state="Tamil Nadu", annual_income=250000, percentage=82),
        _requirement(opportunity_types=["education_loan"]),
    )
    assert question.field == "study_destination"


def test_no_question_when_nothing_missing():
    full = _profile(
        age=21, state="Tamil Nadu", education_level="Postgraduate", course="MSc",
        institution_type="Private", category="General", annual_income=250000,
        percentage=82, gender="Female",
    )
    assert qe.next_question(full, _requirement(opportunity_types=["scholarship"])) is None


def test_government_scheme_prioritizes_state():
    question = qe.next_question(
        _profile(education_level="Postgraduate", course="MSc"),
        _requirement(opportunity_types=["government_scheme"]),
    )
    assert question.field == "state"


def test_ready_for_recommendation_full_info():
    assert qe.is_ready_for_recommendation(
        _profile(education_level="Postgraduate", course="MSc Data Analytics", state="Tamil Nadu", annual_income=250000, percentage=82),
        _requirement(opportunity_types=["scholarship"]),
    )


def test_not_ready_without_goal():
    assert not qe.is_ready_for_recommendation(
        _profile(education_level="Postgraduate", course="MSc", state="Tamil Nadu", annual_income=250000, percentage=82),
        _requirement(),
    )


def test_not_ready_with_little_profile():
    assert not qe.is_ready_for_recommendation(
        _profile(education_level="Postgraduate"),
        _requirement(opportunity_types=["scholarship"]),
    )


def test_ready_after_too_many_questions():
    assert qe.is_ready_for_recommendation(
        _profile(education_level="Postgraduate"),
        _requirement(opportunity_types=["scholarship"]),
        questions_asked=qe.MAX_QUESTIONS_BEFORE_FALLBACK,
    )


def test_remaining_high_value_fields():
    remaining = qe.remaining_high_value(
        _profile(education_level="Postgraduate", course="MSc")
    )
    assert "state" in remaining
    assert "annual_income" in remaining
    assert "percentage" in remaining
    assert "education_level" not in remaining

def test_asks_missing_mandatory_additional_requirement():
    question = qe.next_question(
        _profile(additional_profile_data={}),
        _requirement(opportunity_types=["scholarship"]),
        additional_requirements={
            "class_12_percentage": {
                "label": "Class 12 percentage",
                "question": "What was your Class 12 percentage?",
                "required": True,
                "operator": "gte",
                "value": 80,
                "type": "number",
            }
        },
    )

    assert question is not None
    assert question.field == "additional:class_12_percentage"
    assert question.required is True


def test_skips_optional_additional_requirement():
    question = qe.next_question(
        _profile(additional_profile_data={}),
        _requirement(opportunity_types=["scholarship"]),
        additional_requirements={
            "class_12_percentage": {
                "label": "Class 12 percentage",
                "required": False,
                "value": 80,
            }
        },
    )

    assert question is None or question.field != "additional:class_12_percentage"


def test_skips_answered_additional_requirement():
    question = qe.next_question(
        _profile(
            additional_profile_data={"class_12_percentage": 85}
        ),
        _requirement(opportunity_types=["scholarship"]),
        additional_requirements={
            "class_12_percentage": {
                "label": "Class 12 percentage",
                "required": True,
                "value": 80,
            }
        },
    )

    assert question is None or question.field != "additional:class_12_percentage"


def test_does_not_repeat_asked_additional_requirement():
    question = qe.next_question(
        _profile(additional_profile_data={}),
        _requirement(opportunity_types=["scholarship"]),
        asked_fields=["additional:class_12_percentage"],
        additional_requirements={
            "class_12_percentage": {
                "label": "Class 12 percentage",
                "required": True,
                "value": 80,
            }
        },
    )

    assert question is None or question.field != "additional:class_12_percentage"
