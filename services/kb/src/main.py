"""M6 Knowledge Base (RAG) service."""
from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .search import chunk_card, embed_text, hybrid_search

app = FastAPI(title="kb", version="1.0.0")

_cards_by_id: dict[str, dict[str, Any]] = {}
_urls_seen: set[str] = set()
_chunks: list[dict[str, Any]] = []


class IdeaCardIn(BaseModel):
    id: str
    name: str
    summary: str
    problem: str = ""
    customer: str = ""
    niche_tags: list[str] = Field(default_factory=list)
    stage: str = "unknown"
    funding_usd: float = 0.0
    source: str
    url: str
    published_at: str = ""
    fetched_at: str = ""
    text: str


class IngestIn(BaseModel):
    cards: list[IdeaCardIn]


class SearchIn(BaseModel):
    query: str
    top_k: int = 8
    source: str | None = None
    niche: str | None = None
    published_after: str | None = None


def _ingest_card(card: dict[str, Any]) -> bool:
    url = card["url"].strip()
    cid = card["id"].strip()
    if cid in _cards_by_id or url in _urls_seen:
        return False
    _cards_by_id[cid] = card
    _urls_seen.add(url)
    for ch in chunk_card(card):
        ch["_vec"] = embed_text(ch["quote"])
        _chunks.append(ch)
    return True


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/ingest")
def ingest(body: IngestIn) -> dict[str, int]:
    added = 0
    skipped = 0
    for c in body.cards:
        if _ingest_card(c.model_dump()):
            added += 1
        else:
            skipped += 1
    return {"added": added, "skipped_duplicates": skipped, "total_cards": len(_cards_by_id)}


@app.post("/search")
def search(body: SearchIn) -> dict[str, Any]:
    hits = hybrid_search(
        query=body.query,
        chunks=_chunks,
        top_k=body.top_k,
        source_filter=body.source,
        niche_filter=body.niche,
        published_after=body.published_after,
    )
    retrieved_at = datetime.now(UTC).isoformat()
    for h in hits:
        h["retrieved_at"] = retrieved_at
    return {"query": body.query, "count": len(hits), "items": hits}


@app.get("/cards")
def list_cards(limit: int = 100, niche: str | None = None) -> list[dict[str, Any]]:
    cards = list(_cards_by_id.values())
    if niche:
        cards = [c for c in cards if niche in c.get("niche_tags", [])]
    return cards[:limit]


@app.get("/stats")
def stats() -> dict[str, Any]:
    by_source = Counter(c["source"] for c in _cards_by_id.values())
    by_niche = Counter(tag for c in _cards_by_id.values() for tag in c.get("niche_tags", []))
    dates = sorted(c["published_at"] for c in _cards_by_id.values() if c.get("published_at"))
    return {
        "total_cards": len(_cards_by_id),
        "total_chunks": len(_chunks),
        "by_source": dict(by_source),
        "by_niche": dict(by_niche),
        "oldest_published_at": dates[0] if dates else None,
        "newest_published_at": dates[-1] if dates else None,
    }
