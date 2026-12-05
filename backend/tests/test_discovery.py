"""Phase 6 tests: source discovery, validation, changes, approval & gating."""

from datetime import date, datetime, timedelta

import pytest

from app.discovery import constants, duplicates, parser, service, storage, urls, validator
from app.discovery.changes import apply_field_change, detect_field_changes, has_substantive_change
from app.discovery.extractor import extract_structured
from app.discovery.pipeline import (
    PipelineError,
    approve_change,
    approve_discovery,
    check_source,
    monitor_deadlines,
    reject_change,
    reject_discovery,
    reprocess_discovery,
)
from app.discovery.scheduler import run_scheduled_checks
from app.discovery.fetcher import FetchResult, RetryPolicy
from app.models import (
    Discovery,
    DiscoveryDocument,
    KnowledgeChunk,
    KnowledgeDocument,
    LIFECYCLE_DRAFT,
    LIFECYCLE_EXPIRED,
    LIFECYCLE_PUBLISHED,
    Opportunity,
    OpportunityChange,
    SourceRegistry,
)
from app.repositories import opportunities as opportunity_repo


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def source(db_session) -> SourceRegistry:
    return service.create_source(
        db_session,
        {
            "name": "Test Scholarship Board",
            "base_url": "https://scholarships.example.gov.in",
            "organization": "Test Scholarship Board",
            "trust_level": 2,
            "crawl_frequency_hours": 24,
        },
    )


@pytest.fixture
def mock_fetch(monkeypatch):
    """Replace network fetching with canned HTML served at the requested URL."""
    pages = {}

    def add(url, html):
        pages[url] = html.encode("utf-8")

    def fake(url, **kwargs):
        if url not in pages:
            raise FetchError(f"no mock page for {url}")
        return FetchResult(
            content=pages[url],
            content_type="text/html",
            final_url=url,
            status_code=200,
            response_time_ms=12,
        )

    monkeypatch.setattr("app.discovery.pipeline.fetch_url", fake)
    return add


# ---------------------------------------------------------------------------
# URL validation / crawl scope
# ---------------------------------------------------------------------------


def test_validate_url_rejects_private_ip():
    from app.discovery.urls import URLValidationError, validate_url

    with pytest.raises(URLValidationError):
        validate_url("http://127.0.0.1/admin")


def test_validate_url_rejects_non_http():
    from app.discovery.urls import URLValidationError, validate_url

    with pytest.raises(URLValidationError):
        validate_url("file:///etc/passwd")
    with pytest.raises(URLValidationError):
        validate_url("javascript:alert(1)")


def test_validate_url_allows_public_ip():
    from app.discovery.urls import validate_url

    assert validate_url("http://93.184.216.34/help") == "http://93.184.216.34/help"


def test_is_allowed_path_scope():
    assert urls.is_allowed_path("https://x.example.gov.in/a/b.pdf", None)
    assert urls.is_allowed_path("https://x.example.gov.in/a/b.pdf", ["/a"])
    assert not urls.is_allowed_path("https://x.example.gov.in/c/b.pdf", ["/a"])


def test_is_document_url_and_filetype():
    ext = ("pdf", "html", "txt", "docx")
    assert urls.is_document_url("https://example.gov.in/scheme.pdf", ext)
    assert urls.is_document_url("https://example.gov.in/page", ext)
    assert not urls.is_document_url("mailto:a@b.c", ext)
    assert urls.classify_file_type("/x/scheme.PDF") == "pdf"
    assert urls.classify_file_type("/x/page") == "html"
    assert urls.classify_file_type("/x/photo.jpg") is None


def test_same_host_subdomain():
    assert urls.is_same_host("https://www.scholarships.example.gov.in/x", "https://scholarships.example.gov.in")
    assert not urls.is_same_host("https://evil.com/x", "https://scholarships.example.gov.in")


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def test_parse_html_links():
    html = """
    <html><body>
      <a href="/schemes/scholarship.pdf">A</a>
      <a href="https://scholarships.example.gov.in/apply">B</a>
      <a href="mailto:x@y.z">ignored</a>
      <a href="/relative">C</a>
    </body></html>
    """
    links = parser.parse_html_links(html, "https://scholarships.example.gov.in/index.html")
    assert "https://scholarships.example.gov.in/schemes/scholarship.pdf" in links
    assert "https://scholarships.example.gov.in/apply" in links
    assert "https://scholarships.example.gov.in/relative" in links
    assert not any("mailto" in link for link in links)


def test_parse_rss_and_sitemap():
    rss = """
    <rss><channel><item>
      <title>Scheme A</title>
      <link>https://site.gov.in/scheme-a.pdf</link>
    </item><item>
      <title>Enclosure</title>
      <enclosure url="https://site.gov.in/enclosed.docx" type="application/vnd"/>
    </item></channel></rss>
    """
    entries = parser.parse_rss_links(rss)
    assert len(entries) == 2
    assert entries[0]["title"] == "Scheme A"

    sitemap = '<urlset><url><loc>https://site.gov.in/a.pdf</loc></url><url><loc>https://site.gov.in/b.html</loc></url></urlset>'
    urls_found = parser.parse_sitemap_urls(sitemap)
    assert set(urls_found) == {"https://site.gov.in/a.pdf", "https://site.gov.in/b.html"}


def test_filter_candidate_urls_respects_paths_and_extensions():
    candidates = [
        "https://site.gov.in/schemes/a.pdf",
        "https://site.gov.in/other/b.html",
        "https://evil.com/ha.pdf",
        "https://site.gov.in/schemes/c.jpg",
    ]
    filtered = parser.filter_candidate_urls(
        candidates,
        "https://site.gov.in",
        ("pdf", "html", "docx", "txt"),
        allowed_paths=["/schemes"],
    )
    assert filtered == ["https://site.gov.in/schemes/a.pdf"]


# ---------------------------------------------------------------------------
# Extractor
# ---------------------------------------------------------------------------

SAMPLE_DOC = (
    "Bright Scholars Scheme 2026 for meritorious students.\n\n"
    "Ministry of Education has launched this scheme.\n\n"
    "Eligibility: students studying Undergraduate in Tamil Nadu with annual "
    "family income less than Rs. 6 lakh. Minimum aggregate 60 percent. Age "
    "between 16 and 25 years.\n\n"
    "Last Date to Apply: 31 December 2026\n\n"
    "The scholarship amount is Rs 10,000 per year.\n\n"
    "Documents Required:\n- Income certificate\n- Mark statement\n- College id card\n"
)


def test_extract_structured_fields():
    result = extract_structured(SAMPLE_DOC)
    fields = result["fields"]
    assert fields["deadline"] == "2026-12-31"
    assert fields["education_level"] == "Undergraduate"
    assert fields["minimum_percentage"] == 60.0
    assert fields["benefit"]
    assert "10,000" in fields["benefit"]
    assert fields["income_limit"] == 600000
    assert fields["age_min"] == 16 and fields["age_max"] == 25
    assert fields["state"] == "Tamil Nadu"
    assert fields["type"] == "government_scheme"
    assert "Ministry" in fields["provider"]
    assert len(fields["documents"]) == 3
    assert result["confidence"]["deadline"] >= 0.8


def test_extract_structured_missing_fields_stay_null():
    result = extract_structured("A generic paragraph about a scholarship for students.")
    assert result["fields"].get("deadline") is None
    assert result["fields"].get("income_limit") is None


def test_extract_type_inference():
    assert extract_structured("Full time research fellowship for PhD students.")["fields"]["type"] == "fellowship"
    assert extract_structured("Education loan scheme for professional courses.")["fields"]["type"] == "education_loan"


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------


def _valid_fields():
    return {
        "name": "Bright Scholars Scheme 2026",
        "type": "scholarship",
        "provider": "Ministry of Education",
        "description": "A scholarship for meritorious students.",
        "deadline": "2026-12-31",
        "benefit": "Rs 10,000 per year",
    }


def test_validate_passes():
    result = validator.validate_extraction(_valid_fields(), today=date(2026, 8, 19))
    assert result["status"] == constants.DISCOVERY_VALIDATION_PENDING
    assert result["errors"] == {}


def test_validate_missing_core_fields_needs_review():
    fields = {k: v for k, v in _valid_fields().items() if k != "provider"}
    result = validator.validate_extraction(fields)
    assert result["status"] == constants.DISCOVERY_REVIEW_REQUIRED
    assert "provider" in result["errors"]


def test_validate_past_deadline_needs_review():
    fields = dict(_valid_fields())
    fields["deadline"] = "2020-01-01"
    result = validator.validate_extraction(fields, today=date(2026, 8, 19))
    assert result["status"] == constants.DISCOVERY_REVIEW_REQUIRED


def test_validate_hard_failures():
    fields = dict(_valid_fields())
    fields["type"] = "lottery"
    result = validator.validate_extraction(fields)
    assert result["status"] == constants.DISCOVERY_VALIDATION_FAILED

    fields = dict(_valid_fields())
    fields["minimum_percentage"] = 500
    result = validator.validate_extraction(fields)
    assert result["status"] == constants.DISCOVERY_VALIDATION_FAILED


def test_validate_low_trust_source_requires_review():
    result = validator.validate_extraction(_valid_fields(), trust_level=1)
    assert result["status"] == constants.DISCOVERY_REVIEW_REQUIRED


# ---------------------------------------------------------------------------
# Duplicates
# ---------------------------------------------------------------------------


def test_find_duplicate_opportunity(db_session):
    opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Bright Scholars Scheme 2026",
            "type": "scholarship",
            "provider": "Ministry of Education",
            "description": "A scholarship for meritorious students in Tamil Nadu.",
            "lifecycle_status": LIFECYCLE_PUBLISHED,
        },
    )
    duplicate = duplicates.find_duplicate_opportunity(
        db_session, _valid_fields()
    )
    assert duplicate is not None

    other = duplicates.find_duplicate_opportunity(
        db_session,
        {"name": "Something Completely Different", "provider": "Other Board", "description": ""},
    )
    assert other is None


# ---------------------------------------------------------------------------
# Changes
# ---------------------------------------------------------------------------


def test_detect_field_changes(db_session):
    opportunity = opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Bright Scholars Scheme 2026",
            "type": "scholarship",
            "provider": "Ministry of Education",
            "description": "Old description.",
            "benefit": "Rs 10,000",
            "deadline": "2026-12-31",
        },
    )
    changes = detect_field_changes(
        opportunity,
        {"name": "Bright Scholars Scheme 2026", "benefit": "Rs 25,000", "deadline": "2027-01-31"},
    )
    assert [change["field_name"] for change in changes] == ["benefit", "deadline"]
    assert has_substantive_change(changes)


def test_apply_field_change(db_session):
    from app.models import OpportunityChange as OC

    opportunity = opportunity_repo.create_opportunity(
        db_session,
        {"name": "X", "type": "scholarship", "provider": "P", "description": "D", "income_limit": 100000},
    )
    change = service.create_change(
        db_session,
        {
            "opportunity_id": opportunity.id,
            "change_type": "field",
            "field_name": "income_limit",
            "old_value": "100000",
            "new_value": "800000",
            "status": constants.CHANGE_REVIEW_REQUIRED,
        },
    )
    apply_field_change(opportunity, change)
    assert opportunity.income_limit == 800000.0


# ---------------------------------------------------------------------------
# Pipeline: full source check
# ---------------------------------------------------------------------------


def _entry_html():
    return (
        "<html><body>"
        "<a href='https://scholarships.example.gov.in/scheme-bright.html'>Bright</a>"
        "</body></html>"
    )


def _scheme_html(name, deadline="31 December 2026", benefit="Rs 10,000 per year"):
    return (
        f"{name} 2026.\n\nMinistry of Education launched this scheme.\n\n"
        f"Eligibility: Undergraduate students in Tamil Nadu with annual family "
        f"income less than Rs 6 lakh. Minimum aggregate 60 percent.\n\n"
        f"Last Date to Apply: {deadline}\n\n"
        f"The scholarship amount is {benefit}.\n\n"
        f"Documents Required:\n- Income certificate\n- Mark statement\n"
    )


def _configure_discovery_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DISCOVERY_RETRY_ATTEMPTS", "1")
    from app.config import get_settings

    get_settings.cache_clear()


def test_check_source_discovers_and_validates(db_session, source, mock_fetch, monkeypatch, tmp_path):
    _configure_discovery_settings(monkeypatch, tmp_path)
    mock_fetch(source.base_url, _entry_html())
    mock_fetch(
        "https://scholarships.example.gov.in/scheme-bright.html",
        _scheme_html("Bright Scholars Scheme"),
    )

    result = check_source(db_session, source.id)
    assert result["new_discoveries"] == 1
    assert result["failures"] == 0

    discoveries = db_session.query(Discovery).all()
    assert len(discoveries) == 1
    discovery = discoveries[0]
    assert discovery.status == constants.DISCOVERY_VALIDATION_PENDING
    assert discovery.extracted_data["deadline"] == "2026-12-31"
    assert db_session.query(DiscoveryDocument).filter_by(discovery_id=discovery.id).count() == 1

    refreshed = service.get_source(db_session, source.id)
    assert refreshed.last_successful_check is not None
    assert refreshed.docs_discovered == 1
    assert storage.load_payload(
        db_session.query(DiscoveryDocument).one().payload_path
    ) is not None


def test_check_source_unchanged_content_is_skipped(
    db_session, source, mock_fetch, monkeypatch, tmp_path
):
    _configure_discovery_settings(monkeypatch, tmp_path)
    mock_fetch(source.base_url, _entry_html())
    url = "https://scholarships.example.gov.in/scheme-bright.html"
    mock_fetch(url, _scheme_html("Bright Scholars Scheme"))

    first = check_source(db_session, source.id)
    assert first["new_discoveries"] == 1

    second = check_source(db_session, source.id)
    assert second["new_discoveries"] == 0
    assert second["processed"] == 0
    assert db_session.query(Discovery).count() == 1


def test_check_source_reaches_approval_with_change_flow(
    db_session, source, mock_fetch, monkeypatch, tmp_path
):
    _configure_discovery_settings(monkeypatch, tmp_path)
    url = "https://scholarships.example.gov.in/scheme-bright.html"
    mock_fetch(source.base_url, _entry_html())
    mock_fetch(url, _scheme_html("Bright Scholars Scheme"))

    check_source(db_session, source.id)
    discovery = db_session.query(Discovery).one()

    outcome = approve_discovery(db_session, discovery.id)
    assert outcome["created"] is True
    opportunity = opportunity_repo.get_opportunity(db_session, outcome["opportunity_id"])
    assert opportunity.lifecycle_status == LIFECYCLE_PUBLISHED
    assert opportunity.deadline == date(2026, 12, 31)
    assert opportunity.official_source == "Test Scholarship Board"

    # A revised document for the same URL now becomes a change-set.
    mock_fetch(url, _scheme_html("Bright Scholars Scheme", deadline="31 March 2027", benefit="Rs 25,000 per year"))
    second = check_source(db_session, source.id)
    assert second["flagged_changes"] == 1

    changes = db_session.query(OpportunityChange).all()
    assert len(changes) >= 1
    revised = db_session.query(Discovery).order_by(Discovery.id.desc()).first()
    assert revised.status == constants.DISCOVERY_DUPLICATE_REVIEW
    assert revised.duplicate_of == opportunity.id

    approve_discovery(db_session, revised.id)
    db_session.refresh(opportunity)
    assert opportunity.deadline == date(2027, 3, 31)
    assert "25,000" in str(opportunity.benefit)
    assert db_session.get(Discovery, revised.id).status == constants.DISCOVERY_PUBLISHED


def test_approve_deactivates_superseded_chunks(
    db_session, source, mock_fetch, monkeypatch, tmp_path
):
    _configure_discovery_settings(monkeypatch, tmp_path)
    url = "https://scholarships.example.gov.in/scheme-bright.html"
    mock_fetch(source.base_url, _entry_html())
    mock_fetch(url, _scheme_html("Bright Scholars Scheme"))

    check_source(db_session, source.id)
    first = db_session.query(Discovery).one()
    approve_discovery(db_session, first.id)
    opportunity = opportunity_repo.get_opportunity(db_session, first.duplicate_of)
    first_document = db_session.query(KnowledgeDocument).filter_by(opportunity_id=opportunity.id).one()

    # Second version supersedes the first.
    mock_fetch(url, _scheme_html("Bright Scholars Scheme", deadline="31 March 2027"))
    check_source(db_session, source.id)
    revised = db_session.query(Discovery).order_by(Discovery.id.desc()).first()
    approve_discovery(db_session, revised.id)

    documents = db_session.query(KnowledgeDocument).filter_by(opportunity_id=opportunity.id).order_by(KnowledgeDocument.id).all()
    assert len(documents) == 2
    newest = max(documents, key=lambda d: d.id)
    chunks = db_session.query(KnowledgeChunk).filter_by(opportunity_id=opportunity.id).all()
    active_by_doc = {}
    for chunk in chunks:
        active_by_doc.setdefault(chunk.document_id, []).append(chunk.active)
    for doc in documents:
        flags = active_by_doc[doc.id]
        expected = doc.id == newest.id
        assert all(flag == expected for flag in flags)


def test_reject_and_reprocess_discovery(
    db_session, source, mock_fetch, monkeypatch, tmp_path
):
    _configure_discovery_settings(monkeypatch, tmp_path)
    mock_fetch(source.base_url, _entry_html())
    mock_fetch(
        "https://scholarships.example.gov.in/scheme-bright.html",
        _scheme_html("Bright Scholars Scheme"),
    )
    check_source(db_session, source.id)
    discovery = db_session.query(Discovery).one()

    rejected = reject_discovery(db_session, discovery.id, admin_id="k1")
    assert rejected["status"] == constants.DISCOVERY_REJECTED
    assert db_session.get(Discovery, discovery.id).status == constants.DISCOVERY_REJECTED

    processed = reprocess_discovery(db_session, discovery.id, admin_id="k1")
    assert processed["status"] == constants.DISCOVERY_VALIDATION_PENDING
    assert db_session.get(Discovery, discovery.id).status != constants.DISCOVERY_REJECTED


def test_approve_fails_for_extraction_failed_discovery(db_session, source):
    discovery = service.create_discovery(
        db_session,
        {
            "source_id": source.id,
            "status": constants.DISCOVERY_EXTRACTION_FAILED,
            "title": "Broken",
            "source_url": "https://x.example.gov.in/broken.pdf",
            "content_hash": "abc",
            "extracted_data": None,
        },
    )
    with pytest.raises(PipelineError):
        approve_discovery(db_session, discovery.id)


# ---------------------------------------------------------------------------
# Single change approval
# ---------------------------------------------------------------------------


def test_approve_and_reject_change(db_session):
    opportunity = opportunity_repo.create_opportunity(
        db_session,
        {"name": "X", "type": "scholarship", "provider": "P", "description": "D", "benefit": "Rs 10,000"},
    )
    change = service.create_change(
        db_session,
        {
            "opportunity_id": opportunity.id,
            "change_type": "field",
            "field_name": "benefit",
            "old_value": "Rs 10,000",
            "new_value": "Rs 50,000",
            "status": constants.CHANGE_REVIEW_REQUIRED,
        },
    )
    approve_change(db_session, change.id, admin_id="k1")
    db_session.refresh(opportunity)
    assert opportunity.benefit == "Rs 50,000"
    assert service.get_change(db_session, change.id).status == constants.CHANGE_APPROVED

    second = service.create_change(
        db_session,
        {
            "opportunity_id": opportunity.id,
            "change_type": "field",
            "field_name": "benefit",
            "old_value": "Rs 50,000",
            "new_value": "Rs 1,000",
            "status": constants.CHANGE_REVIEW_REQUIRED,
        },
    )
    reject_change(db_session, second.id, admin_id="k1")
    db_session.refresh(opportunity)
    assert opportunity.benefit == "Rs 50,000"


# ---------------------------------------------------------------------------
# Deadline monitoring + gating
# ---------------------------------------------------------------------------


def test_monitor_deadlines_expires_past_deadlines(db_session):
    opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Old Scheme",
            "type": "scholarship",
            "provider": "P",
            "description": "D",
            "deadline": date(2025, 1, 1),
            "lifecycle_status": LIFECYCLE_PUBLISHED,
        },
    )
    keep = opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Open Scheme",
            "type": "scholarship",
            "provider": "P",
            "description": "D",
            "deadline": date(2027, 1, 1),
            "lifecycle_status": LIFECYCLE_PUBLISHED,
        },
    )
    result = monitor_deadlines(db_session, today=date(2026, 8, 19))
    assert result["expired"] == 1

    assert db_session.query(Opportunity).filter_by(name="Old Scheme").one().lifecycle_status == LIFECYCLE_EXPIRED
    assert db_session.get(Opportunity, keep.id).lifecycle_status == LIFECYCLE_PUBLISHED


def test_draft_opportunities_hidden_from_students(db_session):
    opp = opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Draft Scheme",
            "type": "scholarship",
            "provider": "P",
            "description": "Not ready.",
            "lifecycle_status": LIFECYCLE_DRAFT,
        },
    )
    assert opportunity_repo.get_public_opportunity(db_session, opp.id) is None
    assert opp not in opportunity_repo.list_active_opportunities(db_session)


def test_published_opportunities_visible(db_session):
    opp = opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Live Scheme",
            "type": "scholarship",
            "provider": "P",
            "description": "Ready.",
            "lifecycle_status": LIFECYCLE_PUBLISHED,
        },
    )
    assert opportunity_repo.get_public_opportunity(db_session, opp.id) is not None
    assert opp in opportunity_repo.list_active_opportunities(db_session)


def test_recommendations_exclude_draft(db_session):
    from app.services.recommendation import generate_recommendations

    opportunity_repo.create_opportunity(
        db_session,
        {
            "name": "Draft Only",
            "type": "scholarship",
            "provider": "P",
            "description": "Not ready.",
            "lifecycle_status": LIFECYCLE_DRAFT,
        },
    )
    recommendations, total = generate_recommendations(
        db_session, {"education_level": "Undergraduate"}
    )
    assert total == 0
    assert recommendations == []


# ---------------------------------------------------------------------------
# Scheduler
# ---------------------------------------------------------------------------


def test_due_sources_selection(db_session, source):
    now = datetime.utcnow()
    assert source in service.due_sources(db_session, now)

    service.update_source(
        db_session, source, {"last_checked": now - timedelta(hours=1)}
    )
    assert source not in service.due_sources(db_session, now)

    service.update_source(
        db_session, source, {"last_checked": now - timedelta(hours=25)}
    )
    assert source in service.due_sources(db_session, now)


def test_due_sources_excludes_disabled(db_session, source):
    service.update_source(db_session, source, {"monitoring_enabled": False})
    assert source not in service.due_sources(db_session, datetime.utcnow())


def test_run_scheduled_checks(db_session, source, mock_fetch, monkeypatch, tmp_path):
    _configure_discovery_settings(monkeypatch, tmp_path)
    mock_fetch(source.base_url, _entry_html())
    mock_fetch(
        "https://scholarships.example.gov.in/scheme-bright.html",
        _scheme_html("Bright Scholars Scheme"),
    )
    result = run_scheduled_checks(db_session, datetime.utcnow())
    assert result["sources_due"] == 1
    assert result["results"][0]["new_discoveries"] == 1


# ---------------------------------------------------------------------------
# Auditing
# ---------------------------------------------------------------------------


def test_audit_trail_created_on_approval(db_session, source, mock_fetch, monkeypatch, tmp_path):
    _configure_discovery_settings(monkeypatch, tmp_path)
    mock_fetch(source.base_url, _entry_html())
    mock_fetch(
        "https://scholarships.example.gov.in/scheme-bright.html",
        _scheme_html("Bright Scholars Scheme"),
    )
    check_source(db_session, source.id)
    discovery = db_session.query(Discovery).one()
    approve_discovery(db_session, discovery.id, admin_id="audit-admin")

    logs = service.list_audit(db_session)
    assert any(
        entry.action == "discovery.approve" and entry.admin_id == "audit-admin"
        for entry in logs
    )


