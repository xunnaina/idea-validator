"""Tests for M4 Scout agents."""
import json

from fastapi.testclient import TestClient
from src.main import app


def test_scout_parses_hackernews_payload():
    client = TestClient(app)
    payload = json.dumps({
        "hits": [
            {
                "objectID": "12345",
                "title": "Ask HN: Why is CI/CD so slow for monorepos?",
                "url": "https://news.ycombinator.com/item?id=12345",
                "created_at": "2026-10-01T12:00:00Z",
            }
        ]
    })
    resp = client.post(
        "/scout",
        json={"source": "hackernews", "query": "devtools", "mock_payload": payload},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["count"] == 1
    assert data["cards"][0]["source"] == "hackernews"
    assert data["cards"][0]["id"].startswith("card_")
