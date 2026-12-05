"""Health check endpoint."""

from fastapi import APIRouter
from sqlalchemy import text

from app.database import engine
from app.services import llm

router = APIRouter(tags=["Health"])


def _database_status() -> str:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return "connected"
    except Exception:
        return "disconnected"


@router.get("/api/health")
def health_check() -> dict[str, object]:
    """Return service health status."""
    return {
        "status": "healthy",
        "database": _database_status(),
        "llm_available": llm.is_available(),
    }