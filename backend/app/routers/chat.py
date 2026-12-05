"""Chat endpoints.

The chat endpoint accepts a session_id + user message and returns the next
assistant turn. When no session_id is provided a new session is created.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories import chat as chat_repo
from app.schemas import (
    ChatHistoryItem,
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
    RecommendationItem,
)
from app.services import chatbot

router = APIRouter(tags=["Chat"])


@router.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    """Process one message in a chat session and return the assistant turn."""
    result = chatbot.handle_turn(db, payload.session_id, payload.message)
    return ChatResponse(
        session_id=result["session_id"],
        message=result["message"],
        intent=result["intent"],
        requirement=result["requirement"],
        profile=result["profile"],
        asked_fields=result["asked_fields"],
        question=result["question"],
        recommendations=[
            RecommendationItem(**item) for item in result["recommendations"]
        ],
        total_found=result["total_found"],
        sources=result.get("sources") or [],
        rag_confidence=result.get("rag_confidence"),
    )


@router.get("/api/chat/{session_id}/history", response_model=ChatHistoryResponse)
def chat_history(session_id: str, db: Session = Depends(get_db)) -> ChatHistoryResponse:
    """Return stored message history for a session."""
    session = chat_repo.get_session(db, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")
    messages = chat_repo.list_messages(db, session_id)
    return ChatHistoryResponse(
        session_id=session_id,
        messages=[
            ChatHistoryItem(
                role=message.role,
                content=message.content,
                created_at=message.created_at,
            )
            for message in messages
        ],
    )