"""Tests for the knowledge-base (RAG) layer: retrieval reranking, grounded
answer generation and the end-to-end knowledge pipeline through the chat API."""

from datetime import date

from app.rag import generator, pipeline, query_classifier, reranker
from app.rag.embedding_service import embed_text
from app.rag.ingestion import ingest_document
from app.rag.retriever import RetrievalResult, retrieve
from app.repositories import knowledge as knowledge_repo
from app.repositories import opportunities as opportunity_repo


def _chunk_result(
    content="BNB test chunk content.",
    section="Deadline",
    page=1,
    score=0.5,
    is_stale=False,
    title="Official Guidelines",
    source_name="Official Gazette",
):
    return RetrievalResult(
        chunk_id=1,
        document_id=1,
        opportunity_id=1,
        content=content,
        section=section,
        page_number=page,
        title=title,
        source_name=source_name,
        source_url="https://example.gov/guidelines",
        last_verified=date(2026, 1, 1),
        score=score,
        is_stale=is_stale,
    )


def _seed_knowledge(db_session, opportunity, chunks):
    document = knowledge_repo.create_document(
        db_session,
        {
            "opportunity_id": opportunity.id,
            "title": "Official Guidelines",
            "source_name": "Official Gazette",
            "source_url": "https://example.gov/guidelines",
            "document_type": "txt",
            "last_verified": date(2026, 1, 1),
            "processing_status": "completed",
        },
    )
    knowledge_repo.add_chunks(
        db_session,
        [
            {
                "document_id": document.id,
                "opportunity_id": opportunity.id,
                "content": chunk["content"],
                "embedding": embed_text(chunk["content"]),
                "section": chunk.get("section"),
                "page_number": chunk.get("page", 1),
            }
            for chunk in chunks
        ],
    )
    return document


def _opportunity(db_session, **overrides):
    payload = {
        "name": "TN Merit Scholarship",
        "type": "scholarship",
        "provider": "TN Government",
        "description": "Merit scholarship for postgraduate students in Tamil Nadu.",
        "state": "Tamil Nadu",
        "education_level": "Postgraduate",
        "income_limit": 400000,
        "status": True,
    }
    payload.update(overrides)
    return opportunity_repo.create_opportunity(db_session, payload)


# ---------------------------------------------------------------------------
# Reranker
# ---------------------------------------------------------------------------


def test_rerank_boosts_relevant_section():
    relevant = _chunk_result(section="Deadline", content="The deadline is 31 March 2026.", score=0.6)
    irrelevant = _chunk_result(
        section="Benefits", content="The benefit amount is 50000 rupees.", score=0.7, page=2
    )
    ranked = reranker.rerank("what is the deadline?", [irrelevant, relevant])
    assert [r.section for r in ranked] == ["Deadline", "Benefits"]


def test_rerank_fresh_wins_ties():
    stale = _chunk_result(score=0.7, is_stale=True, content="Old deadline text.")
    fresh = _chunk_result(score=0.7, is_stale=False, content="Fresh deadline text.")
    ranked = reranker.rerank("what is the deadline?", [stale, fresh])
    assert [r.is_stale for r in ranked] == [False, True]


def test_rerank_is_deterministic_and_clamped():
    results = [
        _chunk_result(content=f"chunk number {i}", score=0.9 - i * 0.1, page=i)
        for i in range(3)
    ]
    first = [r.page_number for r in reranker.rerank("what is the deadline?", results)]
    second = [r.page_number for r in reranker.rerank("what is the deadline?", results)]
    assert first == second
    ranked = reranker.rerank("x", [_chunk_result(score=5.0), _chunk_result(score=0.2)])
    assert [r.score for r in ranked] == [5.0, 0.2]


# ---------------------------------------------------------------------------
# Generator (deterministic templates)
# ---------------------------------------------------------------------------


def test_generator_conservative_when_no_evidence():
    class DummyOpportunity:
        name = "Test"
        deadline = None
        provider = "Test Provider"
        type = "scholarship"
        description = ""
        benefit = None
        documents = None
        application_url = None
        official_source = None
        source_url = None

    classification = query_classifier.Classification(query_classifier.DEADLINE, "Test")
    answer = generator.generate_answer(classification, DummyOpportunity(), [])
    assert answer["rag_confidence"] == "low"
    assert "official" in answer["message"].lower() or "couldn't find" in answer["message"].lower()


def test_generator_cites_chunk_source_and_date():
    classification = query_classifier.Classification(query_classifier.DEADLINE, "Test")
    answer = generator.generate_answer(
        classification,
        None,
        [_chunk_result(content="The final deadline for submission is 31 March 2026.", score=0.8)],
    )
    assert answer["rag_confidence"] == "high"
    assert answer["sources"]
    assert answer["sources"][0]["title"] == "Official Guidelines"
    assert answer["sources"][0]["url"] == "https://example.gov/guidelines"


def test_generator_never_invents_documents_or_deadlines():
    classification = query_classifier.Classification(query_classifier.DOCUMENT, None)
    answer = generator.generate_answer(classification, None, [])
    assert answer["rag_confidence"] == "low"
    assert "couldn't find" in answer["message"].lower()


# ---------------------------------------------------------------------------
# Pipeline / retrieval (db integration)
# ---------------------------------------------------------------------------


def test_retriever_filters_metadata(db_session):
    opportunity = _opportunity(db_session, income_limit=400000)
    _seed_knowledge(
        db_session,
        opportunity,
        [
            {"content": "The application deadline is 31 March 2026.", "section": "Deadline"},
            {"content": "Applicants must be from Tamil Nadu.", "section": "Eligibility", "page": 2},
        ],
    )
    deadline_chunks = retrieve(db_session, "deadline", opportunity_id=opportunity.id, section="Deadline")
    assert deadline_chunks and deadline_chunks[0].section == "Deadline"


def test_pipeline_deadline_answer_grounded(db_session):
    opportunity = _opportunity(db_session)
    _seed_knowledge(
        db_session,
        opportunity,
        [
            {"content": "The final application deadline is 31 March 2026 for all applicants.", "section": "Deadline"}
        ],
    )
    classification = query_classifier.classify(
        db_session, "What is the deadline for the TN Merit Scholarship?", None
    )
    assert classification.kind == query_classifier.DEADLINE
    answer = pipeline.answer_knowledge_question(db_session, classification, "What is the deadline for the TN Merit Scholarship?", {})
    assert answer is not None
    assert "31" in answer["message"]
    assert answer["sources"]
    assert answer["rag_confidence"] == "high"
    assert answer["opportunity_id"] == opportunity.id


def test_pipeline_eligibility_self_evaluation(db_session):
    opportunity = _opportunity(db_session, income_limit=300000)
    classification = query_classifier.classify(
        db_session, "Am I eligible for the TN Merit Scholarship?", None
    )
    assert classification.is_self_eligibility is True
    answer = pipeline.answer_knowledge_question(
        db_session,
        classification,
        "Am I eligible for the TN Merit Scholarship?",
        {"annual_income": 200000, "education_level": "Postgraduate", "state": "Tamil Nadu"},
    )
    assert answer is not None
    assert "eligible" in answer["message"].lower()


def test_pipeline_not_verified_without_knowledge(db_session):
    opportunity = _opportunity(db_session, name="Unknown Scheme")
    classification = query_classifier.Classification(
        query_classifier.DEADLINE, opportunity.name
    )
    answer = pipeline.answer_knowledge_question(
        db_session, classification, "When does Unknown Scheme close?", {}
    )
    assert answer["rag_confidence"] == "low"


# ---------------------------------------------------------------------------
# End-to-end through the chat API
# ---------------------------------------------------------------------------


def test_chat_knowledge_question_returns_sources(client, db_session):
    opportunity = _opportunity(db_session)
    _seed_knowledge(
        db_session,
        opportunity,
        [{"content": "The application deadline is 31 March 2026.", "section": "Deadline"}],
    )
    response = client.post(
        "/api/chat", json={"message": "What is the deadline for the TN Merit Scholarship?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "knowledge_question"
    assert body["sources"]
    assert body["rag_confidence"] == "high"


def test_chat_follow_up_uses_session_topic(client, db_session):
    opportunity = _opportunity(db_session)
    _seed_knowledge(
        db_session,
        opportunity,
        [
            {"content": "The application deadline is 31 March 2026.", "section": "Deadline"},
            {
                "content": "Required documents: income certificate, marksheet, and ID proof.",
                "section": "Documents Required",
            },
        ],
    )

    body = client.post(
        "/api/chat",
        json={"message": "What is the deadline for the TN Merit Scholarship?"},
    ).json()

    session_id = body["session_id"]

    follow_up = client.post(
        "/api/chat",
        json={
            "session_id": session_id,
            "message": "What documents do I need for this scholarship?",
        },
    ).json()

    assert follow_up["intent"] == "knowledge_question"
    assert "income certificate" in follow_up["message"].lower()

def test_chat_comparison_answer(client, db_session):
    left = _opportunity(db_session, name="Alpha Scholarship", provider="Alpha Trust")
    right = _opportunity(
        db_session, name="Beta Scheme", type="government_scheme", provider="Beta Govt"
    )
    response = client.post(
        "/api/chat", json={"message": "Compare Alpha Scholarship and Beta Scheme"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "knowledge_question"
    assert "Alpha Scholarship" in body["message"] and "Beta Scheme" in body["message"]


def test_regular_recommendation_flow_unaffected(client, db_session):
    _opportunity(db_session)
    response = client.post("/api/chat", json={"message": "I need a scholarship"})
    assert response.status_code == 200
    body = response.json()
    assert body["intent"] != "knowledge_question"


# ---------------------------------------------------------------------------
# Ingestion (document upload -> chunk -> embed -> store)
# ---------------------------------------------------------------------------

_SAMPLE_DOCUMENT = """Eligibility Criteria
Applicants must be postgraduate students from Tamil Nadu.

Benefits
The scholarship provides 50000 rupees per year.

Documents Required
Income certificate, marksheet, and ID proof.

Deadline
The application deadline is 31 March 2026.
"""


def test_ingestion_chunks_and_stores_document(db_session):
    opportunity = _opportunity(db_session)
    result = ingest_document(
        db_session,
        raw=_SAMPLE_DOCUMENT.encode("utf-8"),
        filename="tn_merit.txt",
        opportunity_id=opportunity.id,
        source_name="Official Gazette",
        source_url="https://example.gov/guidelines",
    )
    assert result["status"] == "completed"
    assert result["chunk_count"] > 1

    document = knowledge_repo.get_document(db_session, result["document_id"])
    assert document.processing_status == "completed"
    assert document.source_name == "Official Gazette"

    chunks = knowledge_repo.list_chunks(db_session, opportunity_id=opportunity.id)
    assert len(chunks) == result["chunk_count"]
    sections = {chunk.section for chunk in chunks}
    assert "Eligibility Criteria" in sections
    assert "Deadline" in sections


def test_ingestion_dedupe_returns_unchanged(db_session):
    opportunity = _opportunity(db_session)
    first = ingest_document(
        db_session, raw=b"A unique document body.", filename="doc.txt", opportunity_id=opportunity.id
    )
    second = ingest_document(
        db_session, raw=b"A unique document body.", filename="doc.txt", opportunity_id=opportunity.id
    )
    assert first["status"] == "completed"
    assert second["status"] == "unchanged"
    assert knowledge_repo.count_chunks(db_session) == first["chunk_count"]


def test_ingestion_fails_safely_for_unsupported_type(db_session):
    result = ingest_document(
        db_session, raw=b"\x00\x01", filename="data.xyz", document_type="xyz"
    )
    assert result["status"] == "failed"
    document = knowledge_repo.get_document(db_session, result["document_id"])
    assert document.processing_status == "failed"


def test_admin_upload_requires_admin_key(client, db_session, monkeypatch):
    from app import config as config_module

    fake_settings = config_module.Settings(ADMIN_API_KEY="secret-test-key")
    monkeypatch.setattr(config_module, "get_settings", lambda: fake_settings)

    opportunity = _opportunity(db_session)

    no_key = client.post("/api/admin/knowledge/upload")
    assert no_key.status_code == 403

    wrong_key = client.post(
        "/api/admin/knowledge/upload",
        headers={"X-Admin-Key": "nope"},
    )
    assert wrong_key.status_code == 403

    upload = client.post(
        "/api/admin/knowledge/upload",
        headers={"X-Admin-Key": "secret-test-key"},
        data={"opportunity_id": str(opportunity.id), "source_name": "Official Gazette"},
        files={"file": ("tn_merit.txt", _SAMPLE_DOCUMENT.encode("utf-8"), "text/plain")},
    )
    assert upload.status_code == 201
    body = upload.json()
    assert body["status"] == "completed"
    assert body["chunk_count"] > 0

    listing = client.get(
        "/api/admin/knowledge/documents", headers={"X-Admin-Key": "secret-test-key"}
    )
    assert listing.status_code == 200
    assert any(doc["id"] == body["document_id"] for doc in listing.json()["documents"])