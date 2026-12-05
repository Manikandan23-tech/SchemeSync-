"""Phase 6 + Phase 7 integration: publishing/approval triggers notifications."""

from datetime import date

import pytest

from app.discovery import constants, service
from app.discovery.fetcher import FetchError, FetchResult
from app.discovery.pipeline import approve_discovery, check_source, monitor_deadlines
from app.discovery.scheduler import run_scheduled_checks
from app.notifications import notification_service as notif_service
from app.repositories import notifications as notif_repo
from app.repositories import profiles as profile_repo
from app.repositories import tracking as tracking_repo
from tests.test_discovery import _entry_html, _scheme_html, _configure_discovery_settings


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


def _mock_fetch(monkeypatch):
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


def _seed_matching_profile(db, **overrides) -> int:
    data = {
        "age": 21,
        "state": "Tamil Nadu",
        "education_level": "Undergraduate",
        "annual_income": 300000,
        "percentage": 75,
    }
    data.update(overrides)
    return profile_repo.create_profile(db, data).id


def _seed_source(db):
    return service.create_source(
        db,
        {
            "name": "Integration Scholarship Board",
            "base_url": "https://scholarships.example.gov.in",
            "organization": "Integration Scholarship Board",
            "trust_level": 2,
            "crawl_frequency_hours": 24,
        },
    )


def test_approve_published_opportunity_notifies_matching_profile(
    db_session, monkeypatch, tmp_path
):
    _configure_discovery_settings(monkeypatch, tmp_path)
    user_id = _seed_matching_profile(db_session)

    source = _seed_source(db_session)
    add = _mock_fetch(monkeypatch)
    add(source.base_url, _entry_html())
    add(
        "https://scholarships.example.gov.in/scheme-bright.html",
        _scheme_html("Bright Scholars Scheme"),
    )

    check_source(db_session, source.id)
    discovery = db_session.query(service.Discovery).one()

    outcome = approve_discovery(db_session, discovery.id, admin_id="integ")
    assert outcome["created"] is True

    # The Phase 7 dispatcher must have created a new_match notification.
    notifications = notif_repo.list_notifications(db_session, user_id)
    assert len(notifications) >= 1
    assert notifications[0].type == "new_match"
    assert notif_service.unread_count(db_session, user_id) >= 1


def test_approved_change_notifies_trackers_only(db_session, monkeypatch, tmp_path):
    _configure_discovery_settings(monkeypatch, tmp_path)
    tracker = _seed_matching_profile(db_session)
    source = _seed_source(db_session)

    add = _mock_fetch(monkeypatch)
    add(source.base_url, _entry_html())
    add(
        "https://scholarships.example.gov.in/scheme-bright.html",
        _scheme_html("Bright Scholars Scheme"),
    )
    check_source(db_session, source.id)
    first = db_session.query(service.Discovery).one()
    outcome = approve_discovery(db_session, first.id, admin_id="integ")

    # Tracker sets monitoring on the published opportunity.
    record = tracking_repo.set_tracking(
        db_session, tracker, outcome["opportunity_id"], True
    )
    assert record.tracking_enabled is True

    # A revised document changes the benefit -> change-set -> approve.
    add(
        "https://scholarships.example.gov.in/scheme-bright.html",
        _scheme_html("Bright Scholars Scheme", benefit="Rs 25,000 per year"),
    )
    second = check_source(db_session, source.id)
    assert second["flagged_changes"] == 1

    from app.discovery.service import get_change

    # Discoveries for the same URL: the latest one carries the change.
    latest = db_session.query(service.Discovery).order_by(service.Discovery.id.desc()).first()
    from app.discovery import service as dsvc

    changes = dsvc.list_changes_for_discovery(db_session, latest.id)
    assert len(changes) >= 1
    approved = approve_discovery(db_session, latest.id, admin_id="integ")

    notifications = notif_repo.list_notifications(db_session, tracker)
    assert any(n.type == "benefit_changed" for n in notifications)


def test_scheduler_runs_deadline_reminders(db_session, monkeypatch, tmp_path):
    _configure_discovery_settings(monkeypatch, tmp_path)
    user_id = _seed_matching_profile(db_session)
    source = _seed_source(db_session)

    add = _mock_fetch(monkeypatch)
    add(source.base_url, _entry_html())
    add(
        "https://scholarships.example.gov.in/scheme-bright.html",
        _scheme_html("Bright Scholars Scheme", deadline="31 December 2030"),
    )
    check_source(db_session, source.id)
    discovery = db_session.query(service.Discovery).one()
    outcome = approve_discovery(db_session, discovery.id, admin_id="integ")
    tracking_repo.set_tracking(db_session, user_id, outcome["opportunity_id"], True)

    # Simulate a scheduler run on a date exactly 7 days before the deadline.
    # 31 Dec 2030 -> 24 Dec 2030 (7 days).
    from datetime import datetime

    result = run_scheduled_checks(db_session, now=datetime(2030, 12, 24, 10, 0))
    assert result["notifications"]["deadline_reminders_created"] >= 1
    assert notif_service.unread_count(db_session, user_id) >= 1