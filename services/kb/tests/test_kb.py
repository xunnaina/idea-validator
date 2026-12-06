"""Tests for M6 Knowledge Base."""
from fastapi.testclient import TestClient
from src.main import app


def test_ingest_dedupe_and_hybrid_search():
    client = TestClient(app)
    cards = [
        {
            "id": "card_1",
            "name": "SlowExportFix",
            "summary": "Fast CSV and PDF export for Notion tables",
            "problem": "Export is slow for large databases",
            "niche_tags": ["productivity", "devtools"],
            "source": "hackernews",
            "url": "https://news.ycombinator.com/item?id=1",
            "published_at": "2026-09-01",
            "text": "Many users complain that Notion CSV export is slow and times out.",
        },
        {
            "id": "card_2",
            "name": "StudyBuddyAI",
            "summary": "Flashcard generator from lecture slides",
            "problem": "Students spend hours making Anki decks",
            "niche_tags": ["education"],
            "source": "github",
            "url": "https://github.com/example/studybuddy",
            "published_at": "2026-10-01",
            "text": "Automated flashcard generation for university CS courses.",
        },
    ]
    r1 = client.post("/ingest", json={"cards": cards}).json()
    assert r1["added"] == 2
    # Re-ingesting same URLs/IDs must dedupe
    r2 = client.post("/ingest", json={"cards": cards}).json()
    assert r2["added"] == 0
    assert r2["skipped_duplicates"] == 2

    res = client.post("/search", json={"query": "SlowExportFix export is slow", "top_k": 5}).json()
    assert res["count"] >= 1
    assert res["items"][0]["card_id"] == "card_1"
    assert res["items"][0]["evidence_id"].startswith("card_1#c")
