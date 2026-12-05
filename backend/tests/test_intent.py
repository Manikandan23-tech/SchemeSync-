"""Tests for deterministic intent classification and requirement extraction."""

from app.services import intent
from app.services.intent import IntentResult


def _find(message: str) -> IntentResult:
    return intent.detect_intent(message)


def test_intent_for_scholarship():
    result = _find("I need a scholarship")
    assert result.intent == intent.INTENT_FIND
    assert result.opportunity_types == ["scholarship"]


def test_intent_for_education_loan():
    result = _find("I need an education loan")
    assert result.intent == intent.INTENT_FIND
    assert result.opportunity_types == ["education_loan"]


def test_intent_for_government_schemes():
    result = _find("Show me government schemes")
    assert result.intent == intent.INTENT_FIND
    assert result.opportunity_types == ["government_scheme"]


def test_intent_for_research_funding():
    result = _find("I need funding for research")
    assert result.intent == intent.INTENT_FIND
    assert result.purpose == "research"


def test_intent_for_everything():
    result = _find("Show me everything")
    assert result.intent == intent.INTENT_FIND


def test_multiple_types_are_all_extracted():
    result = _find("Show me scholarships and government schemes")
    assert result.opportunity_types == ["scholarship", "government_scheme"]


def test_greeting_detected():
    assert _find("Hi").intent == intent.INTENT_GREETING
    assert _find("Hello there").intent == intent.INTENT_GREETING


def test_greeting_with_request_is_find():
    assert _find("Hi, I need a scholarship").intent == intent.INTENT_FIND


def test_profile_update_intent_for_self_description():
    result = _find("I'm doing MSc Data Analytics")
    assert result.intent == intent.INTENT_PROFILE_UPDATE


def test_profile_update_intent_for_scored():
    assert _find("I scored 82%").intent == intent.INTENT_PROFILE_UPDATE


def test_profile_update_intent_for_income():
    assert _find("My family income is around 2.5 lakhs").intent == intent.INTENT_PROFILE_UPDATE


def test_change_requirement_detected():
    result = _find("Actually, I need an education loan instead")
    assert result.intent == intent.INTENT_CHANGE_REQUIREMENT
    assert result.opportunity_types == ["education_loan"]


def test_what_about_follow_up():
    result = _find("What about education loans?")
    assert result.intent == intent.INTENT_CHANGE_REQUIREMENT
    assert result.opportunity_types == ["education_loan"]


def test_study_destination_abroad():
    result = _find("I need an education loan to study abroad")
    assert result.study_destination == "abroad"
    assert "education_loan" in result.opportunity_types


def test_general_help_intent():
    assert _find("What can you do?").intent == intent.INTENT_HELP


def test_unknown_intent():
    assert _find("asdfghjkl qwerty").intent == intent.INTENT_UNKNOWN


def test_explain_intent():
    assert _find("Why did you recommend this?").intent == intent.INTENT_EXPLAIN


def test_ask_about_opportunity():
    assert _find("Tell me about CSSS").intent == intent.INTENT_ASK_ABOUT