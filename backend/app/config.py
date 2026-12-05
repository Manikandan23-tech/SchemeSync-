"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SchemeSync"
    APP_VERSION: str = "0.1.0"
    API_PREFIX: str = "/api"
    DATABASE_URL: str = (
        "postgresql+psycopg2://postgres:postgres@localhost:5433/eduguide"
    )
    # LLM provider integration (optional). When no API key is configured the
    # application runs in deterministic fallback mode and remains fully usable.
    LLM_PROVIDER: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""
    # RAG / knowledge-base settings. Embeddings fall back to a deterministic
    # local hashing model when no provider key is configured, so the pipeline
    # works end-to-end without keys. Vectors are stored as JSON arrays and
    # searched with in-process cosine similarity, so no pgvector or separate
    # vector database is required.
    EMBEDDING_PROVIDER: str = ""
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_API_KEY: str = ""
    RAG_ENABLED: bool = True
    RAG_TOP_K: int = 5
    RAG_CHUNK_SIZE: int = 800
    RAG_CHUNK_OVERLAP: int = 100
    KNOWLEDGE_STALE_DAYS: int = 90
    # Admin document ingestion is protected by this key. Uploads are rejected
    # (HTTP 403) when the key is unset or does not match the X-Admin-Key header.
    ADMIN_API_KEY: str = ""
    # Phase 6: source discovery / monitoring. ``DATA_DIR`` stores fetched
    # discovery payloads so historical versions remain available after approval.
    DATA_DIR: str = "data"
    DISCOVERY_ENABLED: bool = True
    DISCOVERY_MAX_DOCUMENTS_PER_RUN: int = 50
    DISCOVERY_FETCH_TIMEOUT_SECONDS: int = 30
    DISCOVERY_MAX_BYTES: int = 15 * 1024 * 1024
    DISCOVERY_MAX_REDIRECTS: int = 5
    DISCOVERY_RETRY_ATTEMPTS: int = 2
    DISCOVERY_RETRY_BACKOFF_SECONDS: float = 0.5
    DISCOVERY_RELEVANT_EXTENSIONS: str = "pdf,html,htm,txt,docx"
    # Phase 7: personalised tracking + notifications. In-app notifications are
    # always available; email delivery is only activated when a provider is
    # configured (``EMAIL_DELIVERY_ENABLED``). ``NEW_MATCH_THRESHOLD`` is the
    # 0-100 match score a new opportunity must reach before a user is notified.
    NOTIFICATIONS_ENABLED: bool = True
    NEW_MATCH_THRESHOLD: int = 80
    DEADLINE_REMINDER_DAYS: str = "30,14,7,3,1"
    EMAIL_DELIVERY_ENABLED: bool = False
    EMAIL_FROM: str = "notifications@eduguide.local"
    # Phase 8: BERT-based intent classification (optional enhancement). The
    # model only chooses the *intent* label; requirement extraction and the
    # deterministic recommendation engine are untouched. When the model is
    # disabled, missing or not confident, ``intent.detect_intent`` falls back
    # to the rule-based engine so chat keeps working with no ML dependencies.
    BERT_INTENT_ENABLED: bool = True
    BERT_INTENT_MODEL_DIR: str = "models/intent_classifier"
    BERT_INTENT_MIN_CONFIDENCE: float = 0.70
    BERT_INTENT_MAX_LENGTH: int = 128
    BERT_INTENT_BATCH_SIZE: int = 16


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
