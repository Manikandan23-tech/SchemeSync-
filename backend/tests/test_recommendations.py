"""Tests for the recommendation engine and API.

These exercise the service directly and through POST /api/recommendations
against a seeded test database.
"""

from datetime import date, timedelta

import pytest

from app.services import recommendation
from app.services.eligibility import (
    ELIGIBLE,
    FAILED,
    MATCHED,
    MISSING,
    NOT_APPLICABLE,
    POTENTIALLY_ELIGIBLE,
)


# ---------------------------------------------------------------------------
# Match scoring (pure unit tests, no DB)
# ---------------------------------------------------------------------------


def test_score_full_match_is_100():
    assert (
        recommendation.calculate_match_score(
            {
                "income": MATCHED,
                "education_level": MATCHED,
                "state": MATCHED,
            }
        )
        == 100
    )


def test_score_missing_reduces_score():
    score = recommendation.calculate_match_score(
        {
            "income": MISSING,
            "education_level": MATCHED,
            "state": MATCHED,
        }
    )
    assert 0 < score < 100


def test_score_only_applicable_criteria_count():
    # "income"/"education_level" applicable; everything else not applicable.
    score = recommendation.calculate_match_score(
        {
            "income": MATCHED,
            "education_level": MATCHED,
            "state": NOT_APPLICABLE,
            "course": NOT_APPLICABLE,
            "age": NOT_APPLICABLE,
        }
    )
    assert score == 100


def test_score_failed_earns_zero():
    score = recommendation.calculate_match_score(
        {"income": FAILED, "education_level": MATCHED}
    )
    assert score < 50


def test_score_no_applicable_criteria_is_100():
    assert recommendation.calculate_match_score({}) == 100


def test_match_level_boundaries():
    assert recommendation.match_level(100) == "excellent"
    assert recommendation.match_level(90) == "excellent"
    assert recommendation.match_level(89) == "strong"
    assert recommendation.match_level(75) == "strong"
    assert recommendation.match_level(74) == "moderate"
    assert recommendation.match_level(60) == "moderate"
    assert recommendation.match_level(59) == "low"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _opportunity_payload(**overrides):
    payload = {
        "name": "Test Opp",
        "type": "scholarship",
        "provider": "Test Provider",
        "description": "A test opportunity.",
        "status": True,
    }
    payload.update(overrides)
    return payload


def _profile_payload(**overrides):
    payload = {
        "age": 21,
        "state": "Tamil Nadu",
        "district": "Coimbatore",
        "gender": "Female",
        "category": "BC",
        "education_level": "Postgraduate",
        "course": "MSc Data Analytics",
        "institution_type": "Private",
        "percentage": 82,
        "annual_income": 250000,
    }
    payload.update(overrides)
    return payload


def _seed(client, payloads):
    ids = []
    for payload in payloads:
        response = client.post("/api/opportunities", json=payload)
        assert response.status_code == 201
        ids.append(response.json()["id"])
    return ids


def _recommend(client, profile=None, **params):
    return client.post(
        "/api/recommendations",
        json=profile if profile is not None else _profile_payload(),
        params=params or None,
    )


# ---------------------------------------------------------------------------
# Ranking / filtering behaviour
# ---------------------------------------------------------------------------


def test_eligible_opportunity_appears(client):
    _seed(
        client,
        [
            _opportunity_payload(
                name="TN PG Scholarship",
                state="Tamil Nadu",
                education_level="Postgraduate",
                income_limit=300000,
            )
        ],
    )
    response = _recommend(client)
    assert response.status_code == 200
    body = response.json()
    assert body["total_found"] == 1
    item = body["recommendations"][0]
    assert item["name"] == "TN PG Scholarship"
    assert item["eligibility_status"] == ELIGIBLE
    assert item["match_score"] == 100
    assert item["match_level"] == "excellent"
    assert "Income" in item["matched_criteria"]
    assert "Education level" in item["matched_criteria"]
    assert "State" in item["matched_criteria"]
    assert item["explanations"]


def test_potentially_eligible_opportunity_appears(client):
    _seed(client, [_opportunity_payload(name="SC Scholarship", category="SC")])
    response = _recommend(client, _profile_payload(category=None))
    assert response.status_code == 200
    body = response.json()
    assert body["total_found"] == 1
    item = body["recommendations"][0]
    assert item["eligibility_status"] == POTENTIALLY_ELIGIBLE
    assert "Category" in item["missing_information"]
    assert item["match_score"] < 100


def test_not_eligible_opportunity_excluded(client):
    _seed(client, [_opportunity_payload(name="Low Income Only", income_limit=200000)])
    response = _recommend(client, _profile_payload(annual_income=350000))
    assert response.status_code == 200
    body = response.json()
    assert body["total_found"] == 0
    assert body["recommendations"] == []


def test_eligible_ranks_above_potentially_eligible(client):
    _seed(
        client,
        [
            _opportunity_payload(
                name="Needs Category", state="Tamil Nadu", education_level="Postgraduate", income_limit=300000, category="SC"
            ),
            _opportunity_payload(
                name="No Category Needed", state="Tamil Nadu", education_level="Postgraduate", income_limit=300000
            ),
        ],
    )
    body = _recommend(client, _profile_payload(category=None)).json()
    names = [item["name"] for item in body["recommendations"]]
    assert names == ["No Category Needed", "Needs Category"]
    assert body["recommendations"][0]["eligibility_status"] == ELIGIBLE
    assert body["recommendations"][1]["eligibility_status"] == POTENTIALLY_ELIGIBLE


def test_higher_score_ranks_higher_within_group(client):
    _seed(
        client,
        [
            _opportunity_payload(
                name="High Match", state="Tamil Nadu", education_level="Postgraduate", income_limit=300000, category="SC"
            ),
            _opportunity_payload(
                name="Lower Match",
                state="Tamil Nadu",
                education_level="Postgraduate",
                income_limit=300000,
                category="SC",
                minimum_percentage=75,
            ),
        ],
    )
    body = _recommend(client, _profile_payload(category=None, percentage=None)).json()
    names = [item["name"] for item in body["recommendations"]]
    assert names == ["High Match", "Lower Match"]
    assert body["recommendations"][0]["match_score"] > body["recommendations"][1]["match_score"]


def test_expired_opportunity_not_recommended(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    _seed(
        client,
        [
            _opportunity_payload(name="Expired", deadline=yesterday),
            _opportunity_payload(name="Active"),
        ],
    )
    body = _recommend(client).json()
    names = [item["name"] for item in body["recommendations"]]
    assert "Active" in names
    assert "Expired" not in names


def test_inactive_opportunity_not_recommended(client):
    _seed(
        client,
        [
            _opportunity_payload(name="Inactive", status=False),
            _opportunity_payload(name="Active"),
        ],
    )
    body = _recommend(client).json()
    names = [item["name"] for item in body["recommendations"]]
    assert names == ["Active"]


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_no_opportunities_returns_empty(client):
    body = _recommend(client).json()
    assert body["total_found"] == 0
    assert body["recommendations"] == []


def test_all_not_eligible_returns_empty(client):
    _seed(client, [_opportunity_payload(name="Too Strict", income_limit=100000)])
    body = _recommend(client, _profile_payload(annual_income=900000)).json()
    assert body["total_found"] == 0
    assert body["recommendations"] == []


def test_missing_profile_fields_do_not_crash(client):
    _seed(client, [_opportunity_payload(name="Anything", income_limit=300000)])
    response = _recommend(client, {})
    assert response.status_code == 200
    item = response.json()["recommendations"][0]
    assert item["eligibility_status"] == POTENTIALLY_ELIGIBLE


def test_default_limit_top_10(client):
    payloads = [_opportunity_payload(name=f"Opp {index}") for index in range(15)]
    _seed(client, payloads)
    body = _recommend(client).json()
    assert len(body["recommendations"]) == 10
    assert body["total_found"] == 15


def test_no_income_restriction_does_not_penalize(client):
    _seed(client, [_opportunity_payload(name="Open", income_limit=None)])
    item = _recommend(client, _profile_payload(annual_income=5000000)).json()["recommendations"][0]
    assert item["eligibility_status"] == ELIGIBLE
    assert item["match_score"] == 100


def test_no_state_restriction_does_not_penalize(client):
    _seed(client, [_opportunity_payload(name="National", state=None)])
    item = _recommend(client, _profile_payload(state="Jammu and Kashmir")).json()["recommendations"][0]
    assert item["eligibility_status"] == ELIGIBLE


def test_no_academic_requirement_does_not_penalize(client):
    _seed(client, [_opportunity_payload(name="No Marks", minimum_percentage=None)])
    item = _recommend(client, _profile_payload(percentage=40)).json()["recommendations"][0]
    assert item["eligibility_status"] == ELIGIBLE


def test_empty_course_requirement_treated_as_any(client):
    _seed(client, [_opportunity_payload(name="No Course", course="")])
    item = _recommend(client).json()["recommendations"][0]
    assert item["eligibility_status"] == ELIGIBLE


# ---------------------------------------------------------------------------
# Filters (used by Phase 4)
# ---------------------------------------------------------------------------


def test_opportunity_type_filter(client):
    _seed(
        client,
        [
            _opportunity_payload(name="A Scholarship", type="scholarship"),
            _opportunity_payload(name="A Loan", type="education_loan"),
        ],
    )
    body = _recommend(client, opportunity_types=["education_loan"]).json()
    names = [item["name"] for item in body["recommendations"]]
    assert names == ["A Loan"]


def test_purpose_filter_research_maps_to_fellowship_grant(client):
    _seed(
        client,
        [
            _opportunity_payload(name="Research Fellowship", type="fellowship"),
            _opportunity_payload(name="Plain Scholarship", type="scholarship"),
        ],
    )
    body = _recommend(client, purpose="research").json()
    names = [item["name"] for item in body["recommendations"]]
    assert names == ["Research Fellowship"]


def test_study_destination_filter_abroad(client):
    _seed(
        client,
        [
            _opportunity_payload(name="Study Abroad Scheme", course="Approved courses of study abroad"),
            _opportunity_payload(name="Domestic Scheme", course="All streams"),
        ],
    )
    body = _recommend(client, study_destination="abroad").json()
    names = [item["name"] for item in body["recommendations"]]
    assert names == ["Study Abroad Scheme"]


def test_combined_type_and_destination_filters(client):
    _seed(
        client,
        [
            _opportunity_payload(
                name="Abroad Loan", type="education_loan", course="Approved courses of study abroad"
            ),
            _opportunity_payload(name="Abroad Scholarship", type="scholarship", course="Approved courses of study abroad"),
            _opportunity_payload(name="Domestic Loan", type="education_loan", course="All streams"),
        ],
    )
    body = _recommend(
        client,
        opportunity_types=["education_loan"],
        study_destination="abroad",
    ).json()
    names = [item["name"] for item in body["recommendations"]]
    assert names == ["Abroad Loan"]


# ---------------------------------------------------------------------------
# Realistic profile
# ---------------------------------------------------------------------------


def test_realistic_profile_multiple_results(client):
    _seed(
        client,
        [
            _opportunity_payload(
                name="CSSS",
                state="Tamil Nadu",
                education_level="Undergraduate, Postgraduate",
                income_limit=450000,
                course="All streams",
            ),
            _opportunity_payload(
                name="Pudhumai Penn", state="Tamil Nadu", education_level="Undergraduate, Diploma, ITI", gender="Female"
            ),
            _opportunity_payload(
                name="Income Cap 200k", education_level="Postgraduate", income_limit=200000
            ),
            _opportunity_payload(name="Any UG", education_level="Undergraduate"),
        ],
    )
    body = _recommend(
        client,
        _profile_payload(
            age=21, state="Tamil Nadu", education_level="Postgraduate", course="MSc Data Analytics", percentage=82, annual_income=250000
        ),
    ).json()
    names = [item["name"] for item in body["recommendations"]]
    assert "CSSS" in names
    assert "Income Cap 200k" not in names  # income over the cap -> excluded
    assert "Any UG" not in names  # wrong education level
    assert body["recommendations"][0]["name"] == "CSSS"
