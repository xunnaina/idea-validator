"""Tests for M7 Analyst and M8 Ideation."""
from fastapi.testclient import TestClient
from src.main import app


def test_analyst_niche_clustering():
    client = TestClient(app)
    cards = [
        {"id": "c1", "niche_tags": ["devtools"], "published_at": "2026-08-01", "source": "hn", "problem": "Slow CI"},
        {"id": "c2", "niche_tags": ["devtools"], "published_at": "2026-09-01", "source": "github", "problem": "Flaky tests"},
        {"id": "c3", "niche_tags": ["devtools"], "published_at": "2026-09-10", "source": "yc", "problem": "Hard debugging"},
    ]
    res = client.post("/analyze", json={"cards": cards}).json()
    assert res["total_cards_analyzed"] == 3
    assert res["niches"][0]["niche"] == "devtools"
    assert res["niches"][0]["trend"] == "rising"
    assert len(res["gaps"]) == 3
