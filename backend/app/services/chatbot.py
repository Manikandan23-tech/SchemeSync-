"""Chatbot orchestration.

Coordinates intent detection, profile/requirement extraction, adaptive
questioning and the deterministic Phase 3 recommendation engine. The AI/LLM
is only ever a conversational layer; eligibility, scores and rankings come
from the deterministic engine.
"""

from typing import Optional
from uuid import uuid4

from sqlalchemy.orm import Session

from app.repositories import chat as chat_repo
from app.repositories import profiles as profile_repo
from app.services import intent, question_engine
from app.services.intent import (
    INTENT_ASK_ABOUT,
    INTENT_CHANGE_REQUIREMENT,
    INTENT_COMPARE,
    INTENT_EXPLAIN,
    INTENT_FIND,
    INTENT_GREETING,
    INTENT_HELP,
    INTENT_KNOWLEDGE,
    INTENT_PROFILE_UPDATE,
    INTENT_UNKNOWN,
)
from app.services.profile_extraction import extract_profile
from app.services.recommendation import (
    generate_recommendations,
    get_candidate_additional_requirements,
)

PROFILE_FIELDS = (
    "age",
    "state",
    "district",
    "gender",
    "category",
    "education_level",
    "course",
    "institution_type",
    "current_year",
    "percentage",
    "annual_income",
    "rural_urban",
    "disability_status",
)

_FIELD_LABELS = {
    "age": "age",
    "state": "state",
    "district": "district",
    "gender": "gender",
    "category": "category",
    "education_level": "education level",
    "course": "course",
    "institution_type": "institution type",
    "percentage": "percentage",
    "annual_income": "annual income",
    "rural_urban": "area",
}


def _clean_value(value):
    """Normalise DB values for JSON responses (Decimal -> int/float)."""
    from decimal import Decimal

    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def _profile_dict(profile) -> dict:
    data = {
        field: _clean_value(getattr(profile, field)) for field in PROFILE_FIELDS
    }

    data["additional_profile_data"] = dict(
        getattr(profile, "additional_profile_data", None) or {}
    )
    data["id"] = getattr(profile, "id", None)
    return data


def _format_income(value) -> str:
    try:
        return f"₹{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def _format_profile_value(field: str, value):
    if field == "annual_income":
        return _format_income(value)
    return str(value)


def _get_or_create_session(db: Session, session_id: Optional[str], profile_row):
    """Return an existing chat session or create a new one."""
    if session_id:
        existing = chat_repo.get_session(db, session_id)
        if existing and existing.profile_id is None and profile_row.id is not None:
            existing.profile_id = profile_row.id
            chat_repo.save_state(
                db, existing, profile_row.id, dict(existing.requirement or {}),
                list(existing.asked_fields or []),
            )
        if existing:
            return existing

    new_id = session_id or uuid4().hex
    session = chat_repo.create_session(db, new_id)
    if profile_row.id is not None:
        chat_repo.save_state(db, session, profile_row.id, {}, [])
    return session


def _apply_profile_updates(profile_row, updates: dict) -> list[str]:
    """Write extracted updates onto the profile; return correction notes."""
    notes = []

    for field, value in updates.items():
        if field == "additional_profile_data":
            previous = getattr(profile_row, field, None) or {}
            new_answers = value or {}

            if not isinstance(previous, dict):
                previous = {}

            if not isinstance(new_answers, dict):
                continue

            merged = {**previous, **new_answers}
            setattr(profile_row, field, merged)

            for key, new_value in new_answers.items():
                if key in previous and previous[key] != new_value:
                    label = key.replace("_", " ")
                    notes.append(f"I've updated your {label} to {new_value}.")
            continue

        previous = getattr(profile_row, field, None)

        if not hasattr(profile_row, field):
            continue

        setattr(profile_row, field, value)

        if previous is not None and previous != value:
            label = _FIELD_LABELS.get(field, field)
            notes.append(
                f"I've updated your {label} to "
                f"{_format_profile_value(field, value)}."
            )

    return notes


def _parse_additional_answer(message: str, config: dict):
    """Parse an answer according to its configured requirement type."""
    import re

    value = message.strip()
    if not value:
        return False, None

    answer_type = str(
        config.get("type") or config.get("input_type") or "text"
    ).lower()

    if answer_type in ("number", "numeric", "percentage"):
        cleaned = value.replace(",", "")
        match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
        if not match:
            return False, None

        number = float(match.group())
        return True, int(number) if number.is_integer() else number

    if answer_type in ("boolean", "bool"):
        normalised = value.lower().strip(" .!?")
        yes_values = {"yes", "y", "true", "eligible", "i am"}
        no_values = {"no", "n", "false", "not eligible", "i am not"}

        if normalised in yes_values:
            return True, True
        if normalised in no_values:
            return True, False
        return False, None

    options = config.get("options") or []
    if isinstance(options, list) and options:
        for option in options:
            if isinstance(option, dict):
                label = str(option.get("label", "")).strip()
                option_value = option.get("value", label)
            else:
                label = str(option).strip()
                option_value = option

            if value.casefold() == label.casefold():
                return True, option_value

        return False, None

    return True, value


def _merge_requirement(requirement: dict, extracted) -> None:
    """Merge newly extracted requirement data into the stored requirement."""
    if extracted.opportunity_types:
        current = requirement.get("opportunity_types") or []
        merged = list(dict.fromkeys(current + extracted.opportunity_types))
        requirement["opportunity_types"] = merged
    if extracted.purpose:
        requirement["purpose"] = extracted.purpose
    if extracted.study_destination:
        requirement["study_destination"] = extracted.study_destination


def _replace_requirement(requirement: dict, extracted) -> None:
    """Replace the requirement with explicitly requested values."""
    if extracted.opportunity_types:
        requirement["opportunity_types"] = list(
            dict.fromkeys(extracted.opportunity_types)
        )
    if extracted.purpose:
        requirement["purpose"] = extracted.purpose
    if extracted.study_destination:
        requirement["study_destination"] = extracted.study_destination
    elif extracted.opportunity_types:
        requirement.pop("study_destination", None)


def _recommendation_reply(recommendations: list, total_found: int) -> str:
    if not recommendations:
        return (
            "I couldn't find a strong match based on the information currently "
            "available.\n\nYou can try broadening your requirements or updating "
            "your profile."
        )

    best = recommendations[0]
    reply = (
        f"I found {total_found} opportunities that look relevant to your "
        f"profile. Your strongest match is {best['name']} with a "
        f"{best['match_score']}% match score."
    )

    missing = set()
    for item in recommendations:
        missing.update(item.get("missing_information") or [])

    if missing:
        preview = ", ".join(sorted(missing)[:3])
        reply += (
            f"\n\nSome matches need a little more information to confirm final "
            f"eligibility (for example, {preview}). You can share those details "
            f"and I'll refine the results."
        )

    return reply


def _explain_reply(profile: dict, requirement: dict, recommendations: list) -> str:
    if not recommendations:
        return (
            "I don't have recommendations to explain yet. Tell me what you're "
            "looking for and a bit about your profile, and I'll find matches."
        )

    best = recommendations[0]
    reasons = best.get("matched_criteria") or []
    reasons_text = (
        ", ".join(reason.lower() for reason in reasons)
        if reasons else "the available criteria"
    )

    return (
        f"{best['name']} is a strong match because your {reasons_text} meet the "
        f"available criteria. This is a recommendation, not an approval — "
        f"please verify the latest criteria on the official source before applying."
    )


_GREETING_REPLY = (
    "Hi! I'm SchemeSync. I can help you find scholarships, education loans, "
    "government schemes, fellowships and grants. Tell me what you're looking "
    "for (for example, \"a scholarship\") or describe your studies and income, "
    "and I'll find the best matches for you."
)

_HELP_REPLY = (
    "I can help you find scholarships, education loans, government schemes, "
    "fellowships and grants. Just tell me what you need, for example "
    "\"I need a scholarship for my MSc\" or \"my income is 2.5 lakh\". "
    "You can also use the Profile page to fill in your details manually."
)

_UNKNOWN_REPLY = (
    "I didn't quite understand that. Try describing what you're looking for, "
    "for example \"I need a scholarship\" or \"I'm doing MSc Data Analytics "
    "in Tamil Nadu\"."
)

_ASK_ABOUT_REPLY = (
    "You can browse all opportunities on the Opportunities page. If you tell "
    "me what you're looking for and a little about your profile, I'll find "
    "the ones that match you best."
)


def handle_turn(db: Session, session_id: Optional[str], user_message: str) -> dict:
    """Process one user message and return the full chat response."""
    profile_row = None

    if session_id:
        session = chat_repo.get_session(db, session_id)
        if session and session.profile_id:
            profile_row = profile_repo.get_profile(db, session.profile_id)

    if profile_row is None:
        profile_row = profile_repo.create_profile(db, {})

    session = _get_or_create_session(db, session_id, profile_row)
    requirement = dict(session.requirement or {})
    asked_fields = list(session.asked_fields or [])

    chat_repo.save_message(db, session.session_id, "user", user_message)

    detected = intent.detect_intent(user_message)

    # ------------------------------------------------------------------
    # Knowledge questions: grounded, source-cited answers.
    # Recommendation/search intents stay on the conversational flow below.
    # ------------------------------------------------------------------
    from app.config import get_settings
    from app.rag import pipeline as rag_pipeline
    from app.rag import query_classifier

    _SKIP_KNOWLEDGE = {
        INTENT_FIND,
        INTENT_CHANGE_REQUIREMENT,
        INTENT_GREETING,
        INTENT_HELP,
        INTENT_ASK_ABOUT,
    }

    if get_settings().RAG_ENABLED:
        profile_now = _profile_dict(profile_row)
        classification = query_classifier.classify(
            db, user_message, session.topic
        )

        detail_kind = (
            query_classifier.is_knowledge_kind(classification.kind)
            and classification.kind != query_classifier.GENERAL
        )

        if detail_kind or (
            detected.intent not in _SKIP_KNOWLEDGE
            and classification.kind != query_classifier.NONE
        ):
            knowledge = rag_pipeline.answer_knowledge_question(
                db, classification, user_message, profile_now
            )

            if knowledge is not None:
                if knowledge.get("topic"):
                    chat_repo.update_topic(db, session, knowledge["topic"])

                _save_assistant(db, session, knowledge["message"])

                return _result(
                    session,
                    detected,
                    profile_now,
                    requirement,
                    knowledge["message"],
                    asked_fields,
                    intent=INTENT_KNOWLEDGE,
                    sources=knowledge.get("sources") or [],
                    rag_confidence=knowledge.get("rag_confidence"),
                )

    # ------------------------------------------------------------------
    # Lightweight intents that do not need profile processing.
    # ------------------------------------------------------------------
    if detected.intent == INTENT_GREETING:
        reply = _GREETING_REPLY
        _save_assistant(db, session, reply)
        return _result(
            session, detected, _profile_dict(profile_row),
            requirement, reply, asked_fields,
        )

    if detected.intent == INTENT_HELP:
        reply = _HELP_REPLY
        _save_assistant(db, session, reply)
        return _result(
            session, detected, _profile_dict(profile_row),
            requirement, reply, asked_fields,
        )

    # ------------------------------------------------------------------
    # Find the metadata for the last unanswered scheme-specific question.
    # ------------------------------------------------------------------
    pending_additional_key = None
    pending_additional_config = None
    additional_updates = {}

    if (
        asked_fields
        and asked_fields[-1].startswith("additional:")
        and detected.intent not in (
            INTENT_CHANGE_REQUIREMENT,
            INTENT_FIND,
            INTENT_ASK_ABOUT,
            INTENT_GREETING,
            INTENT_HELP,
            INTENT_KNOWLEDGE,
        )
    ):
        pending_additional_key = asked_fields[-1].split(":", 1)[1]
        current_profile = _profile_dict(profile_row)

        candidate_requirements = get_candidate_additional_requirements(
            db,
            current_profile,
            opportunity_types=requirement.get("opportunity_types"),
            purpose=requirement.get("purpose"),
            study_destination=requirement.get("study_destination"),
        )

        pending_additional_config = candidate_requirements.get(
            pending_additional_key
        )

        if pending_additional_config:
            valid, parsed_value = _parse_additional_answer(
                user_message, pending_additional_config
            )

            if valid:
                additional_updates = {
                    "additional_profile_data": {
                        pending_additional_key: parsed_value
                    }
                }
            else:
                prompt = (
                    pending_additional_config.get("question")
                    or pending_additional_config.get("message")
                    or f"Please provide your {pending_additional_key.replace('_', ' ')}."
                )
                reply = f"I couldn't interpret that answer. {prompt}"
                _save_assistant(db, session, reply)

                return _result(
                    session, detected, current_profile, requirement,
                    reply, asked_fields,
                )

    # ------------------------------------------------------------------
    # Unknown/ask-about handling.
    # ------------------------------------------------------------------
    if detected.intent in (INTENT_UNKNOWN, INTENT_ASK_ABOUT):
        if detected.intent == INTENT_ASK_ABOUT:
            reply = _ASK_ABOUT_REPLY
            _save_assistant(db, session, reply)

            return _result(
                session, detected, _profile_dict(profile_row),
                requirement, reply, asked_fields,
            )

        if not additional_updates:
            updates = extract_profile(user_message)

            if not updates:
                reply = _UNKNOWN_REPLY
                _save_assistant(db, session, reply)

                return _result(
                    session, detected, _profile_dict(profile_row),
                    requirement, reply, asked_fields,
                )

    # ------------------------------------------------------------------
    # Requirement changes.
    # ------------------------------------------------------------------
    if detected.intent == INTENT_CHANGE_REQUIREMENT and detected.opportunity_types:
        _replace_requirement(requirement, detected)

        asked_fields = [
            field for field in asked_fields
            if not field.startswith("additional:")
        ]

    elif detected.intent == INTENT_FIND:
        _merge_requirement(requirement, detected)

    # ------------------------------------------------------------------
    # Profile updates.
    # ------------------------------------------------------------------
    updates = (
        additional_updates
        if additional_updates
        else extract_profile(user_message)
    )

    correction_notes = _apply_profile_updates(profile_row, updates)
    db.commit()
    db.refresh(profile_row)

    profile = _profile_dict(profile_row)

    chat_repo.save_state(
        db, session, profile_row.id, requirement, asked_fields,
    )

    prefix = ""

    if detected.intent == INTENT_CHANGE_REQUIREMENT and detected.opportunity_types:
        requested = ", ".join(
            rt.replace("_", " ").title()
            for rt in detected.opportunity_types
        )
        prefix = (
            f"Sure, I'll check {requested} options using your profile. "
        )

    # ------------------------------------------------------------------
    # Decide: ask one question or run the recommendation engine.
    # ------------------------------------------------------------------
    additional_requirements = get_candidate_additional_requirements(
        db,
        profile,
        opportunity_types=requirement.get("opportunity_types"),
        purpose=requirement.get("purpose"),
        study_destination=requirement.get("study_destination"),
    )

    questions_asked = len(asked_fields)

    question = question_engine.next_question(
        profile,
        requirement,
        asked_fields,
        additional_requirements=additional_requirements,
    )

    ready = question_engine.is_ready_for_recommendation(
        profile, requirement, questions_asked
    )

    if question and (
        question.field.startswith("additional:") or not ready
    ):
        asked_fields.append(question.field)
        chat_repo.update_asked_fields(db, session, asked_fields)

        reply = prefix + question.message
        _save_assistant(db, session, reply)

        return _result(
            session, detected, profile, requirement, reply,
            asked_fields, question=question,
        )

    # ------------------------------------------------------------------
    # Explanation / comparison.
    # ------------------------------------------------------------------
    if detected.intent in (INTENT_EXPLAIN, INTENT_COMPARE):
        recommendations, total = generate_recommendations(
            db,
            profile,
            opportunity_types=requirement.get("opportunity_types"),
            purpose=requirement.get("purpose"),
            study_destination=requirement.get("study_destination"),
        )

        reply = _explain_reply(profile, requirement, recommendations)
        _save_assistant(db, session, reply)

        return _result(
            session, detected, profile, requirement, reply, asked_fields,
            recommendations=recommendations,
            total_found=total,
        )

    # ------------------------------------------------------------------
    # Run the deterministic recommendation engine.
    # ------------------------------------------------------------------
    recommendations, total = generate_recommendations(
        db,
        profile,
        opportunity_types=requirement.get("opportunity_types"),
        purpose=requirement.get("purpose"),
        study_destination=requirement.get("study_destination"),
    )

    reply = _recommendation_reply(recommendations, total)

    if correction_notes and (recommendations or total == 0):
        if "I'll check" not in reply:
            reply = (
                " ".join(correction_notes)
                + " I'll recalculate your recommendations.\n\n"
                + reply
            )

    _save_assistant(db, session, reply)

    return _result(
        session, detected, profile, requirement, reply, asked_fields,
        recommendations=recommendations,
        total_found=total,
    )


def _save_assistant(db: Session, session, content: str) -> None:
    chat_repo.save_message(db, session.session_id, "assistant", content)


def _result(
    session,
    detected,
    profile: dict,
    requirement: dict,
    message: str,
    asked_fields: list,
    intent: Optional[str] = None,
    question=None,
    recommendations=None,
    total_found: int = 0,
    sources=None,
    rag_confidence=None,
) -> dict:
    return {
        "session_id": session.session_id,
        "message": message,
        "intent": intent or detected.intent,
        "requirement": requirement or {},
        "profile": profile,
        "asked_fields": asked_fields,
        "question": question.as_dict() if question else None,
        "recommendations": recommendations or [],
        "total_found": total_found,
        "sources": sources or [],
        "rag_confidence": rag_confidence,
    }
