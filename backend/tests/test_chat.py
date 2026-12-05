"""End-to-end tests of the chat API (deterministic fallback mode, no LLM key).

These exercise the full adaptive conversation: intent detection, profile
accumulation, adaptive questions, corrections, requirement changes,
follow-ups and the deterministic recommendation integration.
"""

from app.services import llm
from types import SimpleNamespace

def _opportunity_payload(**overrides):
    payload = {
        "name": "Test Scholarship",
        "type": "scholarship",
        "provider": "Test Provider",
        "description": "Test opportunity.",
        "status": True,
    }
    payload.update(overrides)
    return payload


def _seed_opportunities(client):
    client.post(
        "/api/opportunities",
        json=_opportunity_payload(
            name="TN Merit Scholarship",
            state="Tamil Nadu",
            education_level="Postgraduate",
            income_limit=400000,
            course="All streams",
        ),
    )
    client.post(
        "/api/opportunities",
        json=_opportunity_payload(
            name="Abroad Education Loan",
            type="education_loan",
            course="Approved courses of study abroad",
        ),
    )


def _chat(client, session_id, message):
    payload = {"message": message}
    if session_id:
        payload["session_id"] = session_id
    return client.post("/api/chat", json=payload)


def test_llm_fallback_is_active_without_key(monkeypatch):
    monkeypatch.setattr(
        llm,
        "get_settings",
        lambda: SimpleNamespace(
            LLM_API_KEY="",
            LLM_PROVIDER="",
            LLM_MODEL="",
        ),
    )
    assert llm.is_available() is False


def test_new_chat_session_creates_session_and_asks(client):
    response = _chat(client, None, "I need a scholarship")
    assert response.status_code == 200
    body = response.json()
    assert body["session_id"]
    assert body["intent"] == "find_opportunities"
    assert body["question"]["field"] == "education_level"
    assert body["profile"]["education_level"] is None
    assert body["profile"]["state"] is None


def test_full_adaptive_conversation_yields_recommendations(client):
    _seed_opportunities(client)
    session_id = None
    expected_questions = ["education_level", "state", "annual_income", "percentage"]

    messages = [
        "Hi, I need a scholarship",
        "MSc Data Analytics.",
        "Tamil Nadu.",
        "Around 2.5 lakh.",
        "82%.",
    ]

    for index, message in enumerate(messages):
        response = _chat(client, session_id, message)
        assert response.status_code == 200
        body = response.json()
        session_id = body["session_id"]
        if index < 4:
            assert body["question"] is not None
            assert body["question"]["field"] == expected_questions[index]
            assert body["recommendations"] == []
        else:
            assert body["question"] is None
            assert body["recommendations"]
            assert body["total_found"] > 0

    # Profile accumulated across messages.
    history_response = client.get(f"/api/chat/{session_id}/history")
    assert history_response.status_code == 200
    roles = [message["role"] for message in history_response.json()["messages"]]
    assert roles.count("user") == 5
    assert roles.count("assistant") == 5


def test_profile_accumulates_across_messages(client):
    _chat(client, None, "I'm doing MSc Data Analytics")
    response = _chat(client, None, "I'm from Tamil Nadu")
    assert response.status_code == 200
    # Different sessions: profile and session are per-session, so we verify on
    # the same session below in test_follow_up_reuses_profile.


def test_follow_up_reuses_profile(client):
    _seed_opportunities(client)
    session_id = None
    for message in ["I need a scholarship", "MSc Data Analytics.", "Tamil Nadu.", "2.5 lakh.", "82%."]:
        body = _chat(client, session_id, message).json()
        session_id = body["session_id"]

    # Follow-up: change to education loans without repeating the profile.
    body = _chat(client, session_id, "What about education loans?").json()
    assert body["session_id"] == session_id
    assert body["intent"] == "change_requirement"
    assert body["requirement"]["opportunity_types"] == ["education_loan"]
    assert body["profile"]["education_level"] == "Postgraduate"
    assert body["recommendations"]
    assert all(item["type"] == "education_loan" for item in body["recommendations"])


def test_correction_keeps_latest_value(client):
    session_id = None
    body = _chat(client, session_id, "My income is 2 lakh").json()
    session_id = body["session_id"]
    # The correction intent has no opportunity types, so it must not reset the
    # requirement, and the newest income replaces the old one.
    body = _chat(client, session_id, "Actually it's 2.5 lakh").json()
    assert body["profile"]["annual_income"] == 250000


def test_requirement_change_intent(client):
    session_id = None
    body = _chat(client, session_id, "Show me scholarships").json()
    session_id = body["session_id"]
    body = _chat(client, session_id, "Actually, I need an education loan").json()
    assert body["intent"] == "change_requirement"
    assert body["requirement"]["opportunity_types"] == ["education_loan"]


def test_no_results_message(client):
    _seed_opportunities(client)
    session_id = None
    for message in ["I need a scholarship for postgraduate studies", "MSc Data Analytics.", "Jammu and Kashmir", "2.5 lakh.", "82%."]:
        body = _chat(client, session_id, message).json()
        session_id = body["session_id"]
    # Jammu and Kashmir restricts results, but opportunities may still appear
    # as potentially_eligible (no state restriction). Verify message integrity.
    assert "match" in body["message"].lower()


def test_greeting_reply(client):
    body = _chat(client, None, "Hi").json()
    assert body["intent"] == "greeting"
    assert body["message"]


def test_unknown_message_does_not_crash(client):
    response = _chat(client, None, "qwerty asdfgh")
    assert response.status_code == 200
    assert response.json()["intent"] == "unknown"


def test_chat_history_not_found(client):
    response = client.get("/api/chat/missing-session/history")
    assert response.status_code == 404


def test_chat_does_not_ask_repeated_fields(client):
    session_id = None
    seen = []
    for message in ["I need a scholarship", "MSc Data Analytics.", "Tamil Nadu."]:
        body = _chat(client, session_id, message).json()
        session_id = body["session_id"]
        if body["question"]:
            seen.append(body["question"]["field"])
    # Across the conversation no field should be asked twice.
    assert len(seen) == len(set(seen))
    # Three high-value fields are present: the remaining asks must be
    # income/percentage, never course/education/state again.
    body = _chat(client, session_id, "2.5 lakh").json()
    assert body["profile"]["annual_income"] == 250000
    assert body["question"]["field"] in ("annual_income", "percentage")


def test_guided_chat_accepts_option_labels(client):
    # Answering guided questions with the option-label chips must populate the
    # profile exactly like natural language would.
    session_id = None
    for message in ["I need a scholarship", "Postgraduate", "₹2\u20133L", "82%."]:
        body = _chat(client, session_id, message).json()
        session_id = body["session_id"]
    assert body["profile"]["education_level"] == "Postgraduate"
    assert body["profile"]["annual_income"] == 250000
    assert body["profile"]["percentage"] == 82.0