"""Tests for the profiles API."""


def _sample_profile(**overrides):
    payload = {
        "age": 21,
        "state": "Tamil Nadu",
        "district": "Coimbatore",
        "gender": "Female",
        "category": "BC",
        "education_level": "Undergraduate",
        "course": "BSc Computer Science",
        "institution_type": "Private",
        "current_year": 2,
        "percentage": 82,
        "annual_income": 250000,
        "rural_urban": "Urban",
        "disability_status": "No",
    }
    payload.update(overrides)
    return payload


def test_create_profile(client) -> None:
    response = client.post("/api/profiles", json=_sample_profile())
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["age"] == 21
    assert body["state"] == "Tamil Nadu"
    assert body["percentage"] == 82


def test_create_profile_with_minimal_data(client) -> None:
    response = client.post("/api/profiles", json={})
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["age"] is None


def test_retrieve_profile(client) -> None:
    created = client.post("/api/profiles", json=_sample_profile())
    profile_id = created.json()["id"]

    response = client.get(f"/api/profiles/{profile_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == profile_id
    assert body["course"] == "BSc Computer Science"
    assert body["annual_income"] == 250000


def test_retrieve_profile_not_found(client) -> None:
    response = client.get("/api/profiles/99999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Profile not found"


def test_update_profile_partial(client) -> None:
    created = client.post("/api/profiles", json=_sample_profile())
    profile_id = created.json()["id"]

    response = client.put(
        f"/api/profiles/{profile_id}", json={"percentage": 91, "annual_income": 320000}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["percentage"] == 91
    assert body["annual_income"] == 320000
    assert body["age"] == 21


def test_update_profile_not_found(client) -> None:
    response = client.put("/api/profiles/99999", json={"age": 20})
    assert response.status_code == 404


def test_profile_age_validation(client) -> None:
    response = client.post("/api/profiles", json={"age": 150})
    assert response.status_code == 422


def test_profile_percentage_validation(client) -> None:
    response = client.post("/api/profiles", json={"percentage": 120})
    assert response.status_code == 422


def test_profile_income_validation(client) -> None:
    response = client.post("/api/profiles", json={"annual_income": -10})
    assert response.status_code == 422


def test_profile_strings_are_trimmed(client) -> None:
    response = client.post("/api/profiles", json={"state": "  Tamil Nadu  "})
    assert response.status_code == 201
    assert response.json()["state"] == "Tamil Nadu"