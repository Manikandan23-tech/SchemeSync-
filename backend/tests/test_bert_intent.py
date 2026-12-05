"""Tests for the optional BERT intent classifier (Phase 8).

The contract under test: BERT may *propose* an intent, but the rule-based
engine stays authoritative whenever the model is disabled, missing, not
confident, or contradicting requirement data extracted from the message.
"""

import pytest

from app.config import get_settings
from app.services import bert_intent, intent
from app.services.intent import (
    INTENT_CHANGE_REQUIREMENT,
    INTENT_FIND,
    INTENT_GREETING,
    INTENT_PROFILE_UPDATE,
    INTENT_UNKNOWN,
)

ALL_INTENTS = {
    intent.INTENT_GREETING,
    intent.INTENT_FIND,
    intent.INTENT_PROFILE_UPDATE,
    intent.INTENT_ASK_ABOUT,
    intent.INTENT_EXPLAIN,
    intent.INTENT_COMPARE,
    intent.INTENT_CHANGE_REQUIREMENT,
    intent.INTENT_HELP,
    intent.INTENT_KNOWLEDGE,
    intent.INTENT_UNKNOWN,
}


def _disable_bert(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "BERT_INTENT_ENABLED", False)


def _force_trained(monkeypatch) -> None:
    monkeypatch.setattr(bert_intent, "is_trained", lambda: True)


def _predict(monkeypatch, label: str, confidence: float = 0.95) -> None:
    """Make the classifier always return ``label`` with ``confidence``."""
    monkeypatch.setattr(
        bert_intent, "classify_intent", lambda _text: (label, confidence)
    )


# ---------------------------------------------------------------------------
# Fail-soft behaviour
# ---------------------------------------------------------------------------


def test_detect_intent_uses_rules_when_bert_disabled(monkeypatch):
    _disable_bert(monkeypatch)
    assert intent.detect_intent("I need a scholarship").intent == INTENT_FIND
    assert intent.detect_intent("Hi").intent == INTENT_GREETING


def test_detect_intent_uses_rules_when_model_not_trained(monkeypatch):
    # Model never trained -> classify_intent must never even be called.
    monkeypatch.setattr(bert_intent, "is_trained", lambda: False)
    calls = []
    monkeypatch.setattr(
        bert_intent, "classify_intent", lambda text: calls.append(text) or None
    )
    assert intent.detect_intent("Hi").intent == INTENT_GREETING
    assert intent.detect_intent("I need a scholarship").intent == INTENT_FIND
    assert calls == []


def test_detect_intent_uses_rules_when_prediction_below_confidence(monkeypatch):
    _force_trained(monkeypatch)
    _predict(monkeypatch, INTENT_GREETING, confidence=0.20)
    assert intent.detect_intent("Hi").intent == INTENT_GREETING
    assert intent.detect_intent("I need a scholarship").intent == INTENT_FIND


def test_classify_intent_returns_none_when_disabled(monkeypatch):
    _disable_bert(monkeypatch)
    _force_trained(monkeypatch)
    assert bert_intent.classify_intent("I need a scholarship") is None


def test_classify_intent_returns_none_for_blank_text():
    assert bert_intent.classify_intent("") is None
    assert bert_intent.classify_intent("   ") is None


def test_is_available_false_without_model(monkeypatch):
    monkeypatch.setattr(bert_intent, "is_trained", lambda: False)
    assert bert_intent.is_available() is False


# ---------------------------------------------------------------------------
# BERT override
# ---------------------------------------------------------------------------


def test_bert_override_applies_when_confident(monkeypatch):
    _force_trained(monkeypatch)
    # A paraphrase the rules send to UNKNOWN becomes a profile update.
    _predict(monkeypatch, INTENT_PROFILE_UPDATE)
    result = intent.detect_intent("pursuing btech right now")
    assert result.intent == INTENT_PROFILE_UPDATE


def test_requirement_extraction_stays_deterministic(monkeypatch):
    _force_trained(monkeypatch)
    _predict(monkeypatch, INTENT_FIND)
    result = intent.detect_intent("I need a scholarship")
    # The label may come from BERT, but the type comes from the rules.
    assert result.opportunity_types == ["scholarship"]


def test_bert_greeting_is_rejected_when_requirement_present(monkeypatch):
    _force_trained(monkeypatch)
    _predict(monkeypatch, INTENT_GREETING)
    result = intent.detect_intent("Hi, I need a scholarship")
    assert result.intent == INTENT_FIND
    assert result.opportunity_types == ["scholarship"]


def test_bert_profile_update_is_rejected_when_requirement_present(monkeypatch):
    _force_trained(monkeypatch)
    _predict(monkeypatch, INTENT_PROFILE_UPDATE)
    result = intent.detect_intent("I am21 and I need an education loan")
    assert result.intent == INTENT_FIND
    assert result.opportunity_types == ["education_loan"]


def test_bert_unknown_never_overrides_rules(monkeypatch):
    _force_trained(monkeypatch)
    _predict(monkeypatch, INTENT_UNKNOWN, confidence=0.99)
    assert intent.detect_intent("I need a scholarship").intent == INTENT_FIND
    assert intent.detect_intent("Hi").intent == INTENT_GREETING


def test_bert_greeting_is_rejected_for_long_messages(monkeypatch):
    _force_trained(monkeypatch)
    _predict(monkeypatch, INTENT_GREETING)
    long_text = "hello there I was just wondering if you happen to know about scholarships"
    assert intent.detect_intent(long_text).intent != INTENT_GREETING


def test_bert_compare_is_accepted_with_requirement_data(monkeypatch):
    _force_trained(monkeypatch)
    _predict(monkeypatch, intent.INTENT_COMPARE)
    result = intent.detect_intent("scholarships vs education loans")
    assert result.intent == intent.INTENT_COMPARE
    assert "scholarship" in result.opportunity_types


def test_bert_search_is_rejected_when_change_marker_present(monkeypatch):
    # "Actually, I need an education loan" reads as a plain search in
    # isolation, but "actually" makes it a change of requirement, so the
    # contextual rule must win over the model.
    _force_trained(monkeypatch)
    _predict(monkeypatch, INTENT_FIND)
    result = intent.detect_intent("Actually, I need an education loan")
    assert result.intent == INTENT_CHANGE_REQUIREMENT
    assert result.opportunity_types == ["education_loan"]

    _predict(monkeypatch, INTENT_FIND)
    assert (
        intent.detect_intent("switch to scholarships instead").intent
        == INTENT_CHANGE_REQUIREMENT
    )


# ---------------------------------------------------------------------------
# Rule engine (unchanged authoritative behaviour)
# ---------------------------------------------------------------------------


def test_rule_engine_keeps_authoritative_knowledge_fallback():
    # The rules classify this as ask-about; the RAG layer (not detect_intent)
    # is what routes genuine knowledge questions.
    result = intent._rule_based_intent(
        "what is the last date to apply", [], None, None
    )
    assert result.intent == intent.INTENT_ASK_ABOUT
    assert intent._rule_based_intent("asdfghjkl", [], None, None).intent == (
        intent.INTENT_UNKNOWN
    )


def test_rule_engine_is_deterministic_for_find():
    for message in ("I need a scholarship", "show me government schemes"):
        first = intent.detect_intent(message)
        second = intent.detect_intent(message)
        assert first.intent == second.intent == INTENT_FIND


# ---------------------------------------------------------------------------
# Training data
# ---------------------------------------------------------------------------


def test_training_data_covers_every_intent():
    from scripts.train_intent import build_dataset

    texts, labels = build_dataset(samples_per_class=5, seed=1)
    assert set(labels) == ALL_INTENTS
    assert len(texts) == len(labels) == len(ALL_INTENTS) * 5
    assert all(text.strip() for text in texts)


def test_training_data_is_reproducible():
    from scripts.train_intent import build_dataset

    first = build_dataset(samples_per_class=4, seed=7)
    second = build_dataset(samples_per_class=4, seed=7)
    assert first == second


# ---------------------------------------------------------------------------
# Real model (only when it has been trained)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not bert_intent.is_trained(), reason="model not trained")
def test_trained_model_classifies_a_clear_find():
    prediction = bert_intent.classify_intent("I need a scholarship")
    assert prediction is not None
    label, confidence = prediction
    assert label == INTENT_FIND
    assert 0.0 <= confidence <= 1.0


@pytest.mark.skipif(not bert_intent.is_trained(), reason="model not trained")
def test_trained_model_detect_intent_agrees_with_rules_on_find():
    assert intent.detect_intent("I need an education loan").intent == INTENT_FIND
    assert intent.detect_intent("Hi").intent == INTENT_GREETING
