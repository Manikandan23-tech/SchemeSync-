"""Tests for Phase 7: tracking (save/track/status) API + dashboard."""

from datetime import date, timedelta

from tests.conftest import opportunity_payload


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
    payload = opportunity_payload(
        deadline=(date.today() + timedelta(days=10)).isoformat()
    )
    payload.update(overrides)
    response = client.post("/api/opportunities", json=payload)
    assert response.status_code == 201
    return response.json()["id"]


def test_save_opportunity_creates_record(client):
    user_id = _seed_user(client)
    opp_id = _seed_opportunity(client)

    response = client.post(
        f"/api/my-opportunities/{opp_id}/save?user_id={user_id}"
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "saved"
    assert body["tracking_enabled"] is False

    listed = client.get(f"/api/my-opportunities?user_id={user_id}").json()
    assert listed["total"] == 1
    assert listed["items"][0]["opportunity_id"] == opp_id
    assert listed["items"][0]["name"] == "Test Scholarship"


def test_save_is_idempotent(client):
    user_id = _seed_user(client)
    opp_id = _seed_opportunity(client)
    for _ in range(2):
        response = client.post(
            f"/api/my-opportunities/{opp_id}/save?user_id={user_id}"
        )
        assert response.status_code == 201
    assert client.get(f"/api/my-opportunities?user_id={user_id}").json()["total"] == 1


def test_unsave_removes_record(client):
    user_id = _seed_user(client)
    opp_id = _seed_opportunity(client)
    client.post(f"/api/my-opportunities/{opp_id}/save?user_id={user_id}")
    response = client.delete(f"/api/my-opportunities/{opp_id}/save?user_id={user_id}")
    assert response.status_code == 200
    assert response.json()["status"] == "unsaved"
    assert client.get(f"/api/my-opportunities?user_id={user_id}").json()["total"] == 0


def test_track_enables_monitoring(client):
    user_id = _seed_user(client)
    opp_id = _seed_opportunity(client)
    client.post(f"/api/my-opportunities/{opp_id}/save?user_id={user_id}")
    response = client.post(
        f"/api/my-opportunities/{opp_id}/track?user_id={user_id}&enabled=true"
    )
    assert response.status_code == 200
    assert response.json()["tracking_enabled"] is True

    tracked = client.get(
        f"/api/my-opportunities?user_id={user_id}&tracking_only=true"
    ).json()
    assert tracked["total"] == 1


def test_tracking_implicitly_saves(client):
    user_id = _seed_user(client)
    opp_id = _seed_opportunity(client)
    response = client.post(
        f"/api/my-opportunities/{opp_id}/track?user_id={user_id}"
    )
    assert response.status_code == 200
    assert response.json()["tracking_enabled"] is True
    assert client.get(f"/api/my-opportunities?user_id={user_id}").json()["total"] == 1


def test_untrack_disables_monitoring(client):
    user_id = _seed_user(client)
    opp_id = _seed_opportunity(client)
    client.post(f"/api/my-opportunities/{opp_id}/track?user_id={user_id}")
    response = client.post(
        f"/api/my-opportunities/{opp_id}/track?user_id={user_id}&enabled=false"
    )
    assert response.status_code == 200
    assert response.json()["tracking_enabled"] is False
    tracked = client.get(
        f"/api/my-opportunities?user_id={user_id}&tracking_only=true"
    ).json()
    assert tracked["total"] == 0


def test_set_status_is_user_owned(client):
    user_id = _seed_user(client)
    opp_id = _seed_opportunity(client)
    client.post(f"/api/my-opportunities/{opp_id}/save?user_id={user_id}")
    response = client.put(
        f"/api/my-opportunities/{opp_id}/status?user_id={user_id}",
        json={"status": "applied"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "applied"
    listed = client.get(f"/api/my-opportunities?user_id={user_id}").json()
    assert listed["items"][0]["status"] == "applied"


def test_status_filter(client):
    user_id = _seed_user(client)
    first = _seed_opportunity(client)
    second = _seed_opportunity(client, name="Second Scholarship")
    client.post(f"/api/my-opportunities/{first}/save?user_id={user_id}")
    client.post(f"/api/my-opportunities/{second}/save?user_id={user_id}")
    client.put(
        f"/api/my-opportunities/{second}/status?user_id={user_id}",
        json={"status": "rejected"},
    )
    applied = client.get(
        f"/api/my-opportunities?user_id={user_id}&status=rejected"
    ).json()
    assert applied["total"] == 1
    assert applied["items"][0]["opportunity_id"] == second


def test_unknown_user_gets_404(client):
    response = client.get("/api/my-opportunities?user_id=999")
    assert response.status_code == 404


def test_dashboard_returns_tracked_with_deadlines_first(client):
    user_id = _seed_user(client)
    near = _seed_opportunity(
        client, deadline=(date.today() + timedelta(days=2)).isoformat()
    )
    far = _seed_opportunity(
        client, deadline=(date.today() + timedelta(days=40)).isoformat()
    )
    client.post(f"/api/my-opportunities/{near}/save?user_id={user_id}")
    client.post(f"/api/my-opportunities/{far}/save?user_id={user_id}")
    client.post(f"/api/my-opportunities/{near}/track?user_id={user_id}")
    client.post(f"/api/my-opportunities/{far}/track?user_id={user_id}")

    dashboard = client.get(
        f"/api/my-opportunities/dashboard?user_id={user_id}"
    ).json()
    assert dashboard["total"] == 2
    ordered = [item["opportunity_id"] for item in dashboard["items"]]
    assert ordered[0] == near


def test_deadline_buckets_labeled(client):
    user_id = _seed_user(client)
    today = _seed_opportunity(client, deadline=date.today().isoformat())
    weekly = _seed_opportunity(
        client, deadline=(date.today() + timedelta(days=5)).isoformat()
    )
    client.post(f"/api/my-opportunities/{today}/save?user_id={user_id}")
    client.post(f"/api/my-opportunities/{weekly}/save?user_id={user_id}")
    listed = client.get(f"/api/my-opportunities?user_id={user_id}").json()
    by_id = {item["opportunity_id"]: item for item in listed["items"]}
    assert by_id[today]["deadline_bucket"] == "today"
    assert by_id[weekly]["deadline_bucket"] == "upcoming_week"