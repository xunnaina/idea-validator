"""Tests for M8 Ideation debate loop."""
from fastapi.testclient import TestClient
from src.main import app


def test_ideation_debate_drops_unsupported_and_keeps_evidenced():
    client = TestClient(app)
    res = client.post(
        "/generate",
        json={
            "profile": {"skills": ["python"], "goal": "portfolio"},
            "gaps": [{"niche": "devtools", "card_id": "c1", "evidence_id": "c1#c0", "gap": "Slow CI"}],
            "evidence_items": [{"evidence_id": "c2#c0"}],
            "debate_rounds": 3,
        },
    ).json()
    assert res["survivor_count"] == 1
    assert "c1#c0" in res["ideas"][0]["evidence_ids"]
