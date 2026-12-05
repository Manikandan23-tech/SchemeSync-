"""Tests for the opportunities API and repository."""

from sqlalchemy.orm import Session

from app.models import Opportunity
from tests.conftest import opportunity_payload


def _seed_opportunities(client, count: int) -> list[int]:
    ids = []
    for index in range(count):
        payload = opportunity_payload(
            name=f"Scholarship {index}",
            type="scholarship" if index % 2 == 0 else "government_scheme",
            state="Tamil Nadu" if index % 2 == 0 else "Kerala",
        )
        response = client.post("/api/opportunities", json=payload)
        assert response.status_code == 201
        ids.append(response.json()["id"])
    return ids


def test_get_opportunities_returns_paginated_list(client) -> None:
    _seed_opportunities(client, 5)
    response = client.get("/api/opportunities")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 5
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["total_pages"] == 1
    assert len(body["items"]) == 5
    assert body["items"][0]["name"] == "Scholarship 0"


def test_get_opportunity_by_id(client) -> None:
    created = client.post("/api/opportunities", json=opportunity_payload())
    assert created.status_code == 201
    opp_id = created.json()["id"]

    response = client.get(f"/api/opportunities/{opp_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == opp_id
    assert body["name"] == "Test Scholarship"
    assert body["type"] == "scholarship"
    assert body["state"] == "Tamil Nadu"
    assert body["income_limit"] == 450000


def test_opportunity_not_found(client) -> None:
    response = client.get("/api/opportunities/99999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Opportunity not found"


def test_filter_opportunities_by_type(client) -> None:
    _seed_opportunities(client, 6)
    response = client.get("/api/opportunities", params={"type": "scholarship"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert all(item["type"] == "scholarship" for item in body["items"])


def test_filter_opportunities_by_state(client) -> None:
    _seed_opportunities(client, 6)
    response = client.get("/api/opportunities", params={"state": "Tamil Nadu"})
    assert response.status_code == 200
    assert response.json()["total"] == 3


def test_filter_opportunities_by_education_level(client) -> None:
    client.post(
        "/api/opportunities",
        json=opportunity_payload(
            name="UG Opp", education_level="Undergraduate"
        ),
    )
    client.post(
        "/api/opportunities",
        json=opportunity_payload(
            name="PG Opp", education_level="Postgraduate"
        ),
    )
    response = client.get(
        "/api/opportunities", params={"education_level": "Postgraduate"}
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["name"] == "PG Opp"


def test_pagination(client) -> None:
    _seed_opportunities(client, 25)
    response = client.get(
        "/api/opportunities", params={"page": 2, "page_size": 10}
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 10
    assert body["page"] == 2
    assert body["page_size"] == 10
    assert body["total"] == 25
    assert body["total_pages"] == 3


def test_page_size_capped(client) -> None:
    response = client.get("/api/opportunities", params={"page_size": 500})
    assert response.status_code == 422


def test_create_opportunity_validates_type(client) -> None:
    response = client.post(
        "/api/opportunities",
        json=opportunity_payload(type="not_a_real_type"),
    )
    assert response.status_code == 422


def test_documents_stored_as_json(db_session: Session) -> None:
    docs = ["Income Certificate", "Mark Sheet", "Aadhaar"]
    opportunity = Opportunity(
        name="Docs Opp",
        type="grant",
        provider="Provider",
        description="Has documents.",
        documents=docs,
    )
    db_session.add(opportunity)
    db_session.flush()

    stored = db_session.get(Opportunity, opportunity.id)
    assert stored.documents == docs
    assert isinstance(stored.documents, list)