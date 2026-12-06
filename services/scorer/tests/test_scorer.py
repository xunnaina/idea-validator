"""Tests for M10 Scorer."""
from fastapi.testclient import TestClient
from src.main import app


def test_scorer_returns_valid_schema_and_fallback_on_invalid():
    client = TestClient(app)
    res = client.post(
        "/score",
        json={
            "dimension": "demand_pain",
            "idea_title": "FastExport",
            "evidence": [{"evidence_id": "c1#c0"}, {"evidence_id": "c2#c0"}],
            "features": {"n_sources": 4, "n_platforms": 2},
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert 0.0 <= data["score"] <= 5.0
    assert data["evidence_ids"] == ["c1#c0", "c2#c0"]

    fb = client.post(
        "/score",
        json={
            "dimension": "demand_pain",
            "idea_title": "FastExport",
            "evidence": [{"evidence_id": "c1#c0"}],
            "simulate_invalid_json": True,
        },
    ).json()
    assert fb["fallback_used"] is True
