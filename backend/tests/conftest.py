
"""Shared pytest fixtures using a dedicated PostgreSQL test database.

A separate database (eduguide_test) is created so that tests never touch
development data.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401 (register models on Base.metadata)
from app.config import get_settings
from app.database import Base, get_db
from app.main import app


TEST_DB_NAME = "eduguide_test"

# Reuse PostgreSQL credentials from backend/.env
database_url = make_url(get_settings().DATABASE_URL)

# Allow an optional test-specific port override
test_port = int(
    os.environ.get("EDUGUIDE_TEST_DB_PORT", database_url.port or 5432)
)

ADMIN_URL = database_url.set(
    database="postgres",
    port=test_port,
)

TEST_DATABASE_URL = database_url.set(
    database=TEST_DB_NAME,
    port=test_port,
)


def _ensure_test_database() -> None:
    admin_engine = create_engine(
        ADMIN_URL,
        isolation_level="AUTOCOMMIT",
    )
    try:
        with admin_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DB_NAME},
            ).scalar()

            if not exists:
                conn.execute(
                    text(f'CREATE DATABASE "{TEST_DB_NAME}"')
                )
    finally:
        admin_engine.dispose()


_ensure_test_database()

engine = create_engine(TEST_DATABASE_URL)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


@pytest.fixture(scope="session", autouse=True)
def create_test_tables():
    """Create all tables once for the session."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    """A session tied to a transaction that is rolled back after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    """TestClient whose database dependency is the rollback session."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def opportunity_payload(**overrides):
    """A valid opportunity payload that can be customised per test."""
    payload = {
        "name": "Test Scholarship",
        "type": "scholarship",
        "provider": "Test Provider",
        "description": "A test opportunity.",
        "state": "Tamil Nadu",
        "education_level": "Undergraduate",
        "income_limit": 450000,
        "status": True,
    }

    payload.update(overrides)
    return payload

@pytest.fixture(autouse=True)
def disable_external_llm_calls(monkeypatch):
    """Keep automated tests deterministic and avoid external LLM API calls."""
    from app.services import llm

    monkeypatch.setattr(
        llm,
        "generate_text",
        lambda *args, **kwargs: None,
    )