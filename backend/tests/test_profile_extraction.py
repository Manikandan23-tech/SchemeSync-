"""Tests for deterministic profile extraction from free text."""

from app.services.profile_extraction import extract_profile


def test_age_extraction():
    assert extract_profile("I'm 21")["age"] == 21
    assert extract_profile("I am 24 years old")["age"] == 24
    assert extract_profile("Age is 19")["age"] == 19


def test_age_not_extracted_from_percentage():
    assert "age" not in extract_profile("I scored 82%")


def test_education_and_course_extraction():
    updates = extract_profile("I'm doing MSc Data Analytics")
    assert updates["education_level"] == "Postgraduate"
    assert updates["course"] == "MSc Data Analytics"


def test_course_stops_at_boundary_word():
    updates = extract_profile("I'm doing MSc Data Analytics in Tamil Nadu")
    assert updates["course"] == "MSc Data Analytics"
    assert updates["state"] == "Tamil Nadu"


def test_btech_is_undergraduate():
    assert extract_profile("I study B.Tech Computer Science")["education_level"] == "Undergraduate"


def test_phd_is_doctoral():
    assert extract_profile("I'm doing a PhD")["education_level"] == "Doctoral"


def test_state_extraction():
    assert extract_profile("I'm from Tamil Nadu")["state"] == "Tamil Nadu"
    assert extract_profile("I am studying in Kerala")["state"] == "Kerala"


def test_income_in_lakhs():
    assert extract_profile("My family income is 2.5 lakhs")["annual_income"] == 250000


def test_income_in_thousands():
    assert extract_profile("My income is 200 thousand")["annual_income"] == 200000


def test_income_plain_number():
    assert extract_profile("My annual income is 250000")["annual_income"] == 250000


def test_income_correction_overrides():
    assert extract_profile("Actually it's 2.5 lakh")["annual_income"] == 250000


def test_percentage_extraction():
    assert extract_profile("I scored 82%")["percentage"] == 82.0
    assert extract_profile("My percentage is 78")["percentage"] == 78.0


def test_gender_extraction():
    assert extract_profile("I am a girl")["gender"] == "Female"
    assert extract_profile("I am a male student")["gender"] == "Male"


def test_category_extraction():
    assert extract_profile("I belong to SC category")["category"] == "SC"
    assert extract_profile("I belong to OBC")["category"] == "OBC"


def test_category_requires_context():
    # Two-letter codes alone are not trusted unless in a category context.
    assert "category" not in extract_profile("I scored 82 in SC")


def test_institution_type_extraction():
    assert extract_profile("I study in a private college")["institution_type"] == "Private"
    assert extract_profile("I study in government college")["institution_type"] == "Government"
    assert extract_profile("Government-aided")["institution_type"] == "Government-aided"


def test_rural_urban_extraction():
    assert extract_profile("I live in a rural area")["rural_urban"] == "Rural"


def test_empty_message_returns_no_updates():
    assert extract_profile("") == {}


def test_no_personal_inference_from_university():
    # "I study at XYZ University" must NOT infer category/gender/institution.
    updates = extract_profile("I study at ABC University")
    assert "category" not in updates
    assert "gender" not in updates
    assert "institution_type" not in updates


def test_education_level_literal_words():
    # Guided-chat option labels must be extractable as profile values.
    assert extract_profile("Postgraduate")["education_level"] == "Postgraduate"
    assert extract_profile("Undergraduate")["education_level"] == "Undergraduate"
    assert extract_profile("higher secondary")["education_level"] == "Secondary"


def test_income_range_options():
    # Guided-chat income range chips map to a representative annual income.
    assert extract_profile("Below ₹1L")["annual_income"] == 100000
    assert extract_profile("₹1–2L")["annual_income"] == 150000
    assert extract_profile("₹2–3L")["annual_income"] == 250000
    assert extract_profile("₹3–5L")["annual_income"] == 400000
    assert extract_profile("Above ₹5L")["annual_income"] == 500000


def test_category_short_answer():
    # A bare category token (guided-chat option) is trusted.
    assert extract_profile("OBC")["category"] == "OBC"
    assert extract_profile("General")["category"] == "General"


def test_category_exact_only():
    # Non-exact messages with category codes still require context.
    assert "category" not in extract_profile("The SC students study hard")