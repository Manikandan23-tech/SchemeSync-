"""Data-access functions for chat sessions and messages."""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChatMessage, ChatSession


def get_session(db: Session, session_id: str) -> Optional[ChatSession]:
    """Return a chat session by external session id or None."""
    return db.scalar(select(ChatSession).where(ChatSession.session_id == session_id))


def create_session(db: Session, session_id: str) -> ChatSession:
    """Persist a new chat session."""
    session = ChatSession(session_id=session_id, requirement={}, asked_fields=[])
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def save_message(db: Session, session_id: str, role: str, content: str) -> ChatMessage:
    """Store a single conversational turn."""
    message = ChatMessage(session_id=session_id, role=role, content=content)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def list_messages(db: Session, session_id: str, limit: int = 200) -> list[ChatMessage]:
    """Return recent messages for a session, oldest first."""
    return list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.id)
            .limit(limit)
        ).all()
    )


def save_state(
    db: Session,
    session: ChatSession,
    profile_id: Optional[int],
    requirement: dict,
    asked_fields: list,
) -> None:
    """Persist a session's structured state in a single commit."""
    session.profile_id = profile_id
    session.requirement = requirement
    session.asked_fields = asked_fields
    db.commit()


def update_requirement(db: Session, session: ChatSession, requirement: dict) -> None:
    session.requirement = requirement
    db.commit()


def update_asked_fields(db: Session, session: ChatSession, asked_fields: list) -> None:
    session.asked_fields = asked_fields
    db.commit()


def update_topic(db: Session, session: ChatSession, topic: Optional[str]) -> None:
    """Persist the currently discussed opportunity for follow-up questions."""
    session.topic = topic
    db.commit()