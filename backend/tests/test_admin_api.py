"""Phase 6 API tests: admin console endpoints (sources/discoveries/changes)."""

import pytest

from app.config import get_settings
from app.discovery.fetcher import FetchError, FetchResult
from app.models import SourceRegistry
from app.repositories import opportunities as opportunity_repo

ADMIN_KEY = "test-secret-key"


@pytest.fixture
def source(db_session) -> SourceRegistry:
    from app.discovery import service

    return service.create_source(
        db_session,
        {
            "name": "Test Scholarship Board",
            "base_url": "https://scholarships.example.gov.in",
            "organization": "Test Scholarship Board",
            "trust_level": 2,
        },
    )


@pytest.fixture
def admin_client(client, monkeypatch, tmp_path):
    """TestClient with a valid admin key and an isolated discovery data dir."""
    monkeypatch.setenv("ADMIN_API_KEY", ADMIN_KEY)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()

    def fake_resolve(host):
        if host in ("127.0.0.1", "localhost", "::1"):
            return ["127.0.0.1"]
        return ["93.184.216.34"]

    monkeypatch.setattr("app.discovery.urls.resolve_host", fake_resolve)
    client.headers.update({"X-Admin-Key": ADMIN_KEY})
    return client


def _entry_html():
    return (
        "<html><body>"
        "<a href='https://scholarships.example.gov.in/neat-scheme.html'>Neat</a>"
        "</body></html>"
    )


def _scheme_html():
    return (
        "Neat Scholarship 2026 for students.\n\n"
        "Ministry of Education launched this scheme.\n\n"
        "Eligibility: Undergraduate students in Karnataka with annual family "
        "income less than Rs 4 lakh.\n\n"
        "Last Date to Apply: 31 December 2026\n\n"
        "The scholarship amount is Rs 12,000 per year.\n"
    )


def _mock_network(monkeypatch, tmp_path, pages):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()

    def fake(url, **kwargs):
        if url not in pages:
            raise FetchError(f"no mock page for {url}")
        return FetchResult(
            content=pages[url].encode("utf-8"),
            content_type="text/html",
            final_url=url,
            status_code=200,
            response_time_ms=5,
        )

    monkeypatch.setattr("app.discovery.pipeline.fetch_url", fake)


def test_admin_requires_key(client):
    response = client.get("/api/admin/sources")
    assert response.status_code == 403


def test_admin_sources_crud(source, admin_client):
    response = admin_client.get("/api/admin/sources")
    assert response.status_code == 200
    assert response.json()["count"] == 1

    created = admin_client.post(
        "/api/admin/sources",
        json={
            "name": "Another Board",
            "base_url": "https://another.example.gov.in",
            "organization": "Another Board",
            "source_type": "rss",
            "crawl_frequency_hours": 48,
        },
    )
    assert created.status_code == 201
    payload = created.json()
    assert payload["source_type"] == "rss"

    updated = admin_client.put(
        f"/api/admin/sources/{payload['id']}",
        json={"crawl_frequency_hours": 72},
    )
    assert updated.status_code == 200
    assert updated.json()["crawl_frequency_hours"] == 72

    toggled = admin_client.post(
        f"/api/admin/sources/{source.id}/monitor?enabled=false"
    )
    assert toggled.json()["monitoring_enabled"] is False


def test_admin_source_rejects_bad_url(source, admin_client):
    response = admin_client.post(
        "/api/admin/sources",
        json={"name": "Bad", "base_url": "http://127.0.0.1/internal"},
    )
    assert response.status_code == 422


def test_admin_check_and_approve_flow(db_session, source, admin_client, monkeypatch, tmp_path):
    pages = {
        source.base_url: _entry_html(),
        "https://scholarships.example.gov.in/neat-scheme.html": _scheme_html(),
    }
    _mock_network(monkeypatch, tmp_path, pages)

    response = admin_client.post(f"/api/admin/sources/{source.id}/check")
    assert response.status_code == 200, response.text
    assert response.json()["new_discoveries"] == 1

    discoveries = admin_client.get("/api/admin/discoveries").json()
    assert discoveries["total"] == 1
    discovery = discoveries["discoveries"][0]
    assert discovery["status"] == "validation_pending"

    detail = admin_client.get(f"/api/admin/discoveries/{discovery['id']}").json()
    assert detail["extracted_data"]["deadline"] == "2026-12-31"

    approved = admin_client.post(f"/api/admin/discoveries/{discovery['id']}/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["created"] is True

    opportunity = admin_client.get(
        f"/api/opportunities/{approved.json()['opportunity_id']}"
    )
    assert opportunity.status_code == 200
    assert opportunity.json()["name"].startswith("Neat Scholarship 2026")

    summary = admin_client.get("/api/admin/summary").json()
    assert summary["opportunities"]["published"] == 1
    assert summary["discoveries"]["pending"] == 0


def test_admin_reject_and_reprocess(source, admin_client, monkeypatch, tmp_path):
    pages = {
        source.base_url: _entry_html(),
        "https://scholarships.example.gov.in/neat-scheme.html": _scheme_html(),
    }
    _mock_network(monkeypatch, tmp_path, pages)

    admin_client.post(f"/api/admin/sources/{source.id}/check")
    discovery_id = admin_client.get("/api/admin/discoveries").json()["discoveries"][0]["id"]

    rejected = admin_client.post(f"/api/admin/discoveries/{discovery_id}/reject")
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    reprocessed = admin_client.post(
        f"/api/admin/discoveries/{discovery_id}/reprocess"
    )
    assert reprocessed.status_code == 200
    assert reprocessed.json()["status"] == "validation_pending"


def test_admin_audit_log_exists(source, admin_client):
    response = admin_client.get("/api/admin/audit-log")
    assert response.status_code == 200
    assert response.json()["count"] >= 0


def test_public_listing_gated_by_lifecycle(db_session, source, admin_client):
    opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Draft Only",
            "type": "scholarship",
            "provider": "P",
            "description": "D",
            "lifecycle_status": "draft",
        },
    )
    listed = admin_client.get("/api/opportunities").json()
    names = [item["name"] for item in listed["items"]]
    assert "Draft Only" not in names


def test_change_review_endpoints(db_session, source, admin_client):
    opportunity = opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Existing Scheme",
            "type": "scholarship",
            "provider": "Ministry of Education",
            "description": "Old benefit.",
            "benefit": "Rs 5,000",
        },
    )
    from app.discovery import service

    change = service.create_change(
        db_session,
        {
            "opportunity_id": opportunity.id,
            "change_type": "field",
            "field_name": "benefit",
            "old_value": "Rs 5,000",
            "new_value": "Rs 9,000",
            "status": "review_required",
        },
    )
    pending = admin_client.get("/api/admin/changes?status=review_required").json()
    assert pending["total"] == 1

    approved = admin_client.post(f"/api/admin/changes/{change.id}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    refreshed = admin_client.get(f"/api/opportunities/{opportunity.id}")
    assert refreshed.json()["benefit"] == "Rs 9,000"