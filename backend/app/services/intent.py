"""Intent classification and requirement extraction.

The rule-based engine below is what actually drives the application: it works
with no ML dependencies and no API key. An optional BERT classifier (Phase 8,
``app.services.bert_intent``) can *propose* an intent label, but only when it
is trained, enabled and confident, and only after consistency guards that keep
the existing rule behaviour authoritative. Requirement extraction (opportunity
types, purpose, study destination) always comes from the deterministic rules.
"""

import re
from dataclasses import dataclass, field
from typing import Optional

from app.config import get_settings
from app.services.normalization import normalize_text

# ---------------------------------------------------------------------------
# Intents
# ---------------------------------------------------------------------------

INTENT_GREETING = "greeting"
INTENT_FIND = "find_opportunities"
INTENT_PROFILE_UPDATE = "profile_update"
INTENT_ASK_ABOUT = "ask_about_opportunity"
INTENT_EXPLAIN = "explain_recommendation"
INTENT_COMPARE = "compare_opportunities"
INTENT_CHANGE_REQUIREMENT = "change_requirement"
INTENT_HELP = "general_help"
INTENT_KNOWLEDGE = "knowledge_question"
INTENT_UNKNOWN = "unknown"

_GREETING_WORDS = {
    "hi", "hello", "hey", "hii", "heyy", "yo", "namaste", "namaskar",
    "greetings", "howdy", "hola",
}

_RE_COMPARE = re.compile(r"\b(compare|comparison|difference|which is better|vs)\b", re.I)
_RE_EXPLAIN = re.compile(r"\b(why|how did you (rank|score|pick|choose)|explain this|explain that)\b", re.I)
_RE_ASK_ABOUT = re.compile(r"\b(tell me about|what is|what's|more about|learn more about|details about)\b", re.I)
_RE_CHANGE = re.compile(
    r"\b(actually|wait|instead|rather|change|switch|not\s+(the\s+)?(scholarships?|loans?|schemes?|fellowships?|grants?)|i\s+don'?t\s+(want|need)|i\s+do\s+not\s+(want|need)|no\s+(more\s+)?(scholarships?|loans?|schemes?))\b",
    re.I,
)
_RE_WHAT_ABOUT = re.compile(r"\bwhat about\b", re.I)
_RE_FIND = re.compile(
    r"\b(find|finding|looking for|show( me)?|apply for|fund|funding|financial|money|need (a|an|the|some|any)|want (a|an|the|some|any)|help me (find|get|apply))\b",
    re.I,
)
_RE_PROFILE = re.compile(
    r"\b(i am|i'm|im |my |i study|i scored|i belong|from |doing|studying|pursuing|years old|income|percentage|marks|category|age)\b",
    re.I,
)
_RE_HELP = re.compile(r"\b(help|what can you do|how (to|does|do)|how should i)\b", re.I)

# ---------------------------------------------------------------------------
# Requirement extraction
# ---------------------------------------------------------------------------

TYPE_KEYWORDS = {
    "scholarship": ("scholarship", "scholarships", "merit"),
    "education_loan": ("education loan", "educational loan", "student loan", "study loan", "loan", "loans"),
    "government_scheme": (
        "government scheme", "government schemes", "central scheme", "state scheme",
        "government scheme", "scheme", "schemes", "subsidy", "subvention",
    ),
    "fellowship": ("fellowship", "fellowships", "research funding", "phd stipend", "doctorate funding"),
    "grant": ("grant", "grants"),
}

_RE_RESEARCH = re.compile(r"\b(research|phd|doctorate|thesis|publication)\b", re.I)
_RE_TUITION = re.compile(r"\b(tuition|fees?|course fee|college fee)\b", re.I)
_RE_ABROAD = re.compile(r"\b(abroad|overseas|foreign|outside india)\b", re.I)
_RE_INDIA = re.compile(r"\b(in india|domestic|within india)\b", re.I)


@dataclass
class IntentResult:
    """Result of classifying a user message."""

    intent: str
    opportunity_types: list[str] = field(default_factory=list)
    purpose: Optional[str] = None
    study_destination: Optional[str] = None


def extract_opportunity_types(message: str) -> list[str]:
    """Return the opportunity types mentioned in the message (substring match)."""
    text = normalize_text(message)
    types: list[str] = []
    for opp_type, keywords in TYPE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text:
                types.append(opp_type)
                break
    return types


def extract_purpose(message: str) -> Optional[str]:
    """Return the funding purpose if mentioned."""
    text = normalize_text(message)
    if _RE_RESEARCH.search(text):
        return "research"
    if _RE_TUITION.search(text):
        return "tuition_fees"
    return None


def extract_study_destination(message: str) -> Optional[str]:
    """Return the study destination if mentioned."""
    text = normalize_text(message)
    if _RE_ABROAD.search(text):
        return "abroad"
    if _RE_INDIA.search(text):
        return "india"
    return None


#: Intents the BERT override may return when requirement data is present.
#: Mirrors the rule engine, where requirement text always leads to a search,
#: a requirement change, a comparison or an explanation.
_BERT_INTENTS_VALID_WITH_REQUIREMENT = {
    INTENT_FIND,
    INTENT_CHANGE_REQUIREMENT,
    INTENT_COMPARE,
    INTENT_EXPLAIN,
}


def _bert_intent(
    text: str,
    types: list[str],
    purpose: Optional[str],
    destination: Optional[str],
) -> Optional[str]:
    """Return a BERT-predicted intent, or None to keep the rule-based answer.

    Guards make the rule engine authoritative whenever the model's answer
    would contradict requirement data already extracted from the message.
    """
    if not get_settings().BERT_INTENT_ENABLED:
        return None
    from app.services import bert_intent

    if not bert_intent.is_trained():
        return None

    prediction = bert_intent.classify_intent(text)
    if prediction is None:
        return None
    label, _confidence = prediction

    # "unknown" adds nothing over the rules' own default, so never let it
    # override a definite keyword match.
    if label == INTENT_UNKNOWN:
        return None

    # "actually / wait / instead / switch to" marks a requirement change, which
    # only makes sense relative to the previous turn. The model sees this
    # message alone, so the contextual rule stays authoritative.
    if label != INTENT_CHANGE_REQUIREMENT and _RE_CHANGE.search(text):
        return None

    has_requirement_data = bool(types or purpose or destination)
    if has_requirement_data:
        # A greeting on top of requirement text ("Hi, I need a scholarship")
        # is a search, not a greeting.
        if label == INTENT_GREETING:
            return None
        if label not in _BERT_INTENTS_VALID_WITH_REQUIREMENT:
            return None
    elif label == INTENT_GREETING and not _is_greeting_shaped(text):
        # Greetings are short; a long chatty sentence is not one.
        return None

    return label


def _is_greeting_shaped(text: str) -> bool:
    word_count = len(text.split())
    if word_count > 6:
        return False
    return bool(_GREETING_WORDS & set(text.split())) or bool(
        re.search(r"\bgood\s+(morning|afternoon|evening)\b", text)
    )


def detect_intent(message: str) -> IntentResult:
    """Classify a user message into an intent plus any requirement data."""
    text = normalize_text(message)

    # Requirement extraction is deterministic in every path.
    types = extract_opportunity_types(message)
    purpose = extract_purpose(message)
    destination = extract_study_destination(message)

    # Optional BERT override (Phase 8); None means "use the rules".
    bert_label = _bert_intent(text, types, purpose, destination)
    if bert_label is not None:
        return IntentResult(bert_label, types, purpose, destination)

    return _rule_based_intent(text, types, purpose, destination)


def _rule_based_intent(
    text: str,
    types: list[str],
    purpose: Optional[str],
    destination: Optional[str],
) -> IntentResult:
    """Deterministic intent classification (the authoritative fallback)."""
    word_count = len(text.split())

    has_requirement_data = bool(types or purpose or destination)

    # Greeting: short, contains a greeting word, and no task-related content.
    if word_count <= 4 and (
        _GREETING_WORDS & set(text.split())
        or re.search(r"\bgood\s+(morning|afternoon|evening)\b", text)
    ):
        if not (_RE_FIND.search(text) or _RE_PROFILE.search(text) or has_requirement_data):
            return IntentResult(INTENT_GREETING, [], None, None)

    if _RE_COMPARE.search(text):
        return IntentResult(INTENT_COMPARE, types, purpose, destination)

    if _RE_EXPLAIN.search(text):
        return IntentResult(INTENT_EXPLAIN, types, purpose, destination)

    # "What about education loans?" is a requirement change/re-run request.
    if _RE_WHAT_ABOUT.search(text) and types:
        return IntentResult(INTENT_CHANGE_REQUIREMENT, types, purpose, destination)

    if _RE_ASK_ABOUT.search(text) and not has_requirement_data:
        return IntentResult(INTENT_ASK_ABOUT, [], None, None)

    if _RE_CHANGE.search(text):
        return IntentResult(INTENT_CHANGE_REQUIREMENT, types, purpose, destination)

    if has_requirement_data or _RE_FIND.search(text):
        return IntentResult(INTENT_FIND, types, purpose, destination)

    if _RE_PROFILE.search(text):
        return IntentResult(INTENT_PROFILE_UPDATE, [], None, None)

    if _RE_HELP.search(text):
        return IntentResult(INTENT_HELP, [], None, None)

    return IntentResult(INTENT_UNKNOWN, [], None, None)