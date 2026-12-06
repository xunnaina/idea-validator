"""Tests for M9 Validators."""
from fastapi.testclient import TestClient
from src.main import app


def test_validators_compute_features_and_scores():
    client = TestClient(app)
    res = client.post(
        "/validate",
        json={
            "idea_title": "Automated Lab Grader",
            "idea_summary": "Grade Python assignments automatically",
            "profile": {"hours_per_week": 15, "weeks_available": 10, "team_size": 2},
            "evidence": [
                {"evidence_id": "c1#c0", "card_id": "c1", "source": "hackernews", "quote": "Grading takes too long"},
                {"evidence_id": "c2#c0", "card_id": "c2", "source": "github", "quote": "Autograder scripts"},
                {"evidence_id": "c3#c0", "card_id": "c3", "source": "reddit", "quote": "Need better lab feedback"},
            ],
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["n_sources"] == 3
    assert data["n_platforms"] == 3
    assert data["hours_gap"] == 0.0
    assert len(data["dimension_scores"]) == 6
