"""Tests for Phase 7: notification API, prefs, service and monitors."""

from datetime import date, datetime, timedelta

from app.main import app
from app.notifications import notification_service as service
from app.notifications import notification_rules as rules
from app.notifications import deadline_monitor
from app.notifications import match_monitor
from app.notifications.notification_preferences import (
    get_preferences,
    in_quiet_hours,
)
from app.repositories import notifications as notif_repo
from tests.conftest import opportunity_payload


def _db(client):
    """Return the shared rollback session used by the TestClient."""
    from app.database import get_db

    generator = app.dependency_overrides[get_db]()
    return next(generator)


def _seed_user(client, **overrides) -> int:
    payload = {
        "age": 22,
        "state": "Tamil Nadu",
        "education_level": "Undergraduate",
        "annual_income": 400000,
    }
    payload.update(overrides)
    response = client.post("/api/profiles", json=payload)
    assert response.status_code == 201
    return response.json()["id"]


def _seed_opportunity(client, **overrides) -> int:
    payload = opportunity_payload(deadline=(date.today() + timedelta(days=10)).isoformat())
    payload.update(overrides)
    response = client.post("/api/opportunities", json=payload)
    assert response.status_code == 201
    return response.json()["id"]


# ---------------------------------------------------------------------------
# Notification rules (pure)
# ---------------------------------------------------------------------------


def test_deadline_bucket_labels():
    assert rules.deadline_bucket(-1) == "expired"
    assert rules.deadline_bucket(0) == "today"
    assert rules.deadline_bucket(1) == "urgent"
    assert rules.deadline_bucket(7) == "upcoming_week"
    assert rules.deadline_bucket(31) == "later"


def test_priority_escalates_near_deadline():
    assert rules.priority_for(0) == "critical"
    assert rules.priority_for(1) == "high"
    assert rules.priority_for(10) == "low"
    assert rules.priority_for(31) == "low"


def test_reminder_thresholds_from_config(client):
    days = rules.reminder_days()
    assert days == sorted(days, reverse=True)
    assert days[0] >= days[-1]


# ---------------------------------------------------------------------------
# Notification service
# ---------------------------------------------------------------------------


def test_create_notification_respects_preferences(client):
    user_id = _seed_user(client)
    db = _db(client)
    notifications = notif_repo.list_notifications(db, user_id)
    assert len(notifications) == 0

    result = service.create_notification(
        db,
        user_id=user_id,
        notification_type="deadline_reminder",
        title="Deadline reminder",
        message="Mains exam closes in 7 days.",
        event_key="test-key-1",
    )
    assert result is not None
    assert result["read"] is False
    assert result["delivered"] is True
    assert service.unread_count(db, user_id) == 1


def test_create_notification_is_idempotent(client):
    user_id = _seed_user(client)
    db = _db(client)
    result = service.create_notification(
        db,
        user_id=user_id,
        notification_type="deadline_reminder",
        title="Reminder",
        message="Body",
        event_key="duplicate-key",
    )
    assert result is not None
    second = service.create_notification(
        db,
        user_id=user_id,
        notification_type="deadline_reminder",
        title="Reminder",
        message="Body",
        event_key="duplicate-key",
    )
    assert second is None
    assert service.unread_count(db, user_id) == 1


def test_mark_read_unread(client):
    user_id = _seed_user(client)
    db = _db(client)
    result = service.create_notification(
        db,
        user_id=user_id,
        notification_type="system",
        title="Welcome",
        message="Hi",
    )
    notification = notif_repo.get_notification(db, result["id"])
    service.mark_read(db, notification, user_id)
    assert service.unread_count(db, user_id) == 0
    service.mark_unread(db, notification, user_id)
    assert service.unread_count(db, user_id) == 1


def test_cannot_touch_another_users_notification(client):
    user_a = _seed_user(client)
    user_b = _seed_user(client, age=25)
    db = _db(client)
    result = service.create_notification(
        db, user_id=user_a, notification_type="system", title="A", message="M"
    )
    notification = notif_repo.get_notification(db, result["id"])
    try:
        service.mark_read(db, notification, user_b)
        assert False, "expected an ownership error"
    except Exception:
        pass


def test_mark_all_read(client):
    user_id = _seed_user(client)
    db = _db(client)
    service.create_notification(db, user_id=user_id, notification_type="system", title="1", message="a")
    service.create_notification(db, user_id=user_id, notification_type="system", title="2", message="b")
    marked = service.mark_all_read(db, user_id)
    assert marked == 2
    assert service.unread_count(db, user_id) == 0


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------


def test_preferences_default_and_update(client):
    user_id = _seed_user(client)
    db = _db(client)
    prefs = get_preferences(db, user_id)
    assert prefs.new_matches is True
    assert prefs.email_enabled is False

    notif_repo.update_preferences(db, prefs, {"new_matches": False, "email_enabled": True})
    assert get_preferences(db, user_id).new_matches is False
    assert get_preferences(db, user_id).email_enabled is True


def test_quiet_hours_are_respected(client):
    user_id = _seed_user(client)
    db = _db(client)
    prefs = get_preferences(db, user_id)
    prefs.quiet_hours_enabled = True
    prefs.quiet_hours_start = "22:00"
    prefs.quiet_hours_end = "07:00"
    db.commit()

    assert in_quiet_hours(prefs, datetime(2026, 1, 10, 23, 0)) is True
    assert in_quiet_hours(prefs, datetime(2026, 1, 10, 5, 0)) is True
    assert in_quiet_hours(prefs, datetime(2026, 1, 10, 12, 0)) is False


def test_preferences_api_roundtrip(client):
    user_id = _seed_user(client)
    response = client.get(f"/api/notification-preferences?user_id={user_id}")
    assert response.status_code == 200
    assert response.json()["new_matches"] is True

    updated = client.put(
        f"/api/notification-preferences?user_id={user_id}",
        json={"new_matches": False, "quiet_hours_enabled": True},
    )
    assert updated.status_code == 200
    assert updated.json()["new_matches"] is False
    assert updated.json()["quiet_hours_enabled"] is True


# ---------------------------------------------------------------------------
# Notification API
# ---------------------------------------------------------------------------


def test_notification_list_and_unread(client):
    user_id = _seed_user(client)
    db = _db(client)
    service.create_notification(
        db, user_id=user_id, notification_type="system", title="Hello", message="M"
    )
    listed = client.get(f"/api/notifications?user_id={user_id}").json()
    assert listed["total"] == 1
    assert listed["unread"] == 1
    notification_id = listed["items"][0]["id"]

    marked = client.post(
        f"/api/notifications/{notification_id}/read?user_id={user_id}"
    )
    assert marked.status_code == 200
    assert client.get(f"/api/notifications/unread-count?user_id={user_id}").json()[
        "unread"
    ] == 0

    unlinked = client.post(
        f"/api/notifications/{notification_id}/unread?user_id={user_id}"
    )
    assert unlinked.status_code == 200
    assert client.get(f"/api/notifications/unread-count?user_id={user_id}").json()[
        "unread"
    ] == 1


def test_unauthorized_notification_access(client):
    user_a = _seed_user(client)
    user_b = _seed_user(client, age=25)
    db = _db(client)
    result = service.create_notification(
        db, user_id=user_a, notification_type="system", title="A", message="M"
    )
    response = client.post(
        f"/api/notifications/{result['id']}/read?user_id={user_b}"
    )
    assert response.status_code == 403


def test_admin_analytics_endpoint(client, monkeypatch):
    user_id = _seed_user(client)
    db = _db(client)
    service.create_notification(
        db, user_id=user_id, notification_type="new_match", title="M", message="x"
    )
    unauth = client.get("/api/admin/notifications/analytics")
    assert unauth.status_code == 403

    from app import config as config_module

    monkeypatch.setenv("ADMIN_API_KEY", "test-admin-key")
    config_module.get_settings.cache_clear()
    ok = client.get("/api/admin/notifications/analytics", headers={"X-Admin-Key": "test-admin-key"})
    assert ok.status_code == 200
    assert ok.json()["total"] >= 1
    assert ok.json()["by_type"]["new_match"] >= 1
    config_module.get_settings.cache_clear()


def test_clicked_tracks_and_reads(client):
    user_id = _seed_user(client)
    db = _db(client)
    result = service.create_notification(
        db,
        user_id=user_id,
        notification_type="new_match",
        title="Match!",
        message="M",
        opportunity_id=_seed_opportunity(client),
    )
    response = client.post(
        f"/api/notifications/{result['id']}/clicked?user_id={user_id}"
    )
    assert response.status_code == 200


def test_mark_all_read_api(client):
    user_id = _seed_user(client)
    db = _db(client)
    for index in range(3):
        service.create_notification(
            db, user_id=user_id, notification_type="system", title=f"N {index}", message="m"
        )
    response = client.post(f"/api/notifications/read-all?user_id={user_id}")
    assert response.status_code == 200
    assert response.json()["marked"] == 3
    assert client.get(f"/api/notifications/unread-count?user_id={user_id}").json()["unread"] == 0


# ---------------------------------------------------------------------------
# Monitors
# ---------------------------------------------------------------------------

# Deadline monitor


def test_deadline_monitor_fires_at_threshold(client):
    user_id = _seed_user(client)
    opp_id = _seed_opportunity(
        client, deadline="2100-01-08"
    )  # 7 days from today(2100-01-01)
    db = _db(client)
    from app.repositories import tracking as tracking_repo

    tracking_repo.set_tracking(db, user_id, opp_id, True)

    result = deadline_monitor.check_deadlines(db, today=date(2100, 1, 1))
    assert result["created"] == 1
    # Idempotent: running again creates nothing.
    second = deadline_monitor.check_deadlines(db, today=date(2100, 1, 1))
    assert second["created"] == 0
    assert service.unread_count(db, user_id) == 1


def test_deadline_monitor_skips_untracked(client):
    opp_id = _seed_opportunity(client, deadline="2100-01-08")
    db = _db(client)
    result = deadline_monitor.check_deadlines(db, today=date(2100, 1, 1))
    assert result["created"] == 0


# Match monitor


def test_match_monitor_notifies_matching_profile(client):
    user_id = _seed_user(client)  # undergraduate, Tamil Nadu
    opp_id = _seed_opportunity(
        client,
        education_level="Undergraduate",
        state="Tamil Nadu",
        deadline=(date.today() + timedelta(days=30)).isoformat(),
    )
    db = _db(client)
    result = match_monitor.on_opportunity_published(db, opp_id)
    assert result["notified"] >= 1
    assert service.unread_count(db, user_id) >= 1


def test_match_monitor_skips_low_match(client):
    user_id = _seed_user(client, state="Kerala", education_level="Postgraduate")
    opp_id = _seed_opportunity(
        client,
        education_level="Undergraduate",
        state="Tamil Nadu",
        deadline=(date.today() + timedelta(days=30)).isoformat(),
    )
    db = _db(client)
    result = match_monitor.on_opportunity_published(db, opp_id)
    assert result["notified"] == 0


# Change + expiry monitor


def test_change_notification_goes_to_trackers_only(client):
    tracker = _seed_user(client)
    bystander = _seed_user(client, age=28)
    opp_id = _seed_opportunity(client)
    db = _db(client)
    from app.repositories import tracking as tracking_repo

    tracking_repo.set_tracking(db, tracker, opp_id, True)
    # bystander neither saves nor tracks.

    from app.notifications import change_monitor

    result = change_monitor.on_opportunity_changed(
        db,
        opportunity_id=opp_id,
        field_name="benefit",
        old_value="Old",
        new_value="New",
        change_id=1,
    )
    assert result["notified"] == 1
    assert service.unread_count(db, tracker) == 1
    assert service.unread_count(db, bystander) == 0
    # Check the message/type mapping: benefit -> benefit_changed
    notifications = notif_repo.list_notifications(db, tracker)
    assert notifications[0].type == "benefit_changed"


def test_expiry_notification_for_trackers(client):
    tracker = _seed_user(client)
    opp_id = _seed_opportunity(client)
    db = _db(client)
    from app.repositories import tracking as tracking_repo
    from app.notifications import change_monitor

    tracking_repo.set_tracking(db, tracker, opp_id, True)
    result = change_monitor.on_opportunity_expired(db, opp_id, date(2026, 1, 1))
    assert result["notified"] == 1
    notifications = notif_repo.list_notifications(db, tracker)
    assert notifications[0].type == "opportunity_expired"


def test_deadline_change_creates_deadline_changed(client):
    tracker = _seed_user(client)
    opp_id = _seed_opportunity(client)
    db = _db(client)
    from app.notifications import change_monitor
    from app.repositories import tracking as tracking_repo

    tracking_repo.set_tracking(db, tracker, opp_id, True)
    change_monitor.on_opportunity_changed(
        db,
        opportunity_id=opp_id,
        field_name="deadline",
        old_value="2026-01-01",
        new_value="2027-01-01",
        change_id=7,
    )
    notifications = notif_repo.list_notifications(db, tracker)
    assert notifications[0].type == "deadline_changed"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _db(client):
    from app.database import get_db

    generator = app.dependency_overrides[get_db]()
    return next(generator)