"""Tests for the health endpoint."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_healthy() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["database"] in ("connected", "disconnected")


def test_database_connection_is_reported() -> None:
    response = client.get("/api/health")
    assert response.json()["database"] == "connected"