"""M4 Scout agents: fetch public startup/project data strictly through M5 Tool Layer."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="scouts", version="1.0.0")

TOOLS_URL = os.getenv("TOOLS_URL", "http://tools:8000")
KB_URL = os.getenv("KB_URL", "http://kb:8000")

SOURCE_URLS = {
    "hackernews": "https://hn.algolia.com/api/v1/search?query={query}&tags=story&hitsPerPage={limit}",
    "github": "https://api.github.com/search/repositories?q={query}&sort=stars&per_page={limit}",
    "yc": "https://www.ycombinator.com/companies?q={query}",
    "reddit": "https://www.reddit.com/r/SideProject/search.json?q={query}&limit={limit}",
}


class ScoutIn(BaseModel):
    source: str = "hackernews"
    query: str = "devtools"
    limit: int = 5
    push_to_kb: bool = False
    mock_payload: str | None = None


def _card_id(source: str, url: str) -> str:
    digest = hashlib.sha1(f"{source}:{url}".encode()).hexdigest()[:10]
    return f"card_{digest}"


def _parse_cards(source: str, query: str, raw_text: str, limit: int) -> list[dict[str, Any]]:
    now = datetime.now(UTC).strftime("%Y-%m-%d")
    cards: list[dict[str, Any]] = []
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        data = None

    if source == "hackernews" and isinstance(data, dict):
        for hit in data.get("hits", [])[:limit]:
            url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"
            title = hit.get("title") or query
            cards.append({
                "id": _card_id(source, url),
                "name": title[:80],
                "summary": title,
                "problem": hit.get("story_text") or title,
                "niche_tags": [query.lower()],
                "source": "hackernews",
                "url": url,
                "published_at": (hit.get("created_at") or now)[:10],
                "fetched_at": now,
                "text": f"{title}. {hit.get('story_text') or ''}".strip(),
            })
    elif source == "github" and isinstance(data, dict):
        for repo in data.get("items", [])[:limit]:
            url = repo.get("html_url", "https://github.com")
            name = repo.get("name", query)
            desc = repo.get("description") or name
            cards.append({
                "id": _card_id(source, url),
                "name": name,
                "summary": desc[:140],
                "problem": desc,
                "niche_tags": [query.lower()] + list(repo.get("topics", []))[:3],
                "source": "github",
                "url": url,
                "published_at": (repo.get("created_at") or now)[:10],
                "fetched_at": now,
                "text": f"{name}: {desc}",
            })
    else:
        # Generic fallback for text/HTML or reddit/yc responses
        url = SOURCE_URLS.get(source, SOURCE_URLS["yc"]).format(query=query, limit=limit)
        cards.append({
            "id": _card_id(source, f"{url}#{now}"),
            "name": f"{source}:{query}",
            "summary": raw_text[:140] if raw_text else f"Scouted {query} on {source}",
            "problem": raw_text[:300] if raw_text else query,
            "niche_tags": [query.lower()],
            "source": source,
            "url": url,
            "published_at": now,
            "fetched_at": now,
            "text": raw_text[:1000] if raw_text else query,
        })
    return cards


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/scout")
def scout(body: ScoutIn) -> dict[str, Any]:
    if body.source not in SOURCE_URLS:
        raise HTTPException(status_code=400, detail=f"Unsupported source: {body.source}")

    target_url = SOURCE_URLS[body.source].format(query=body.query, limit=body.limit)
    if body.mock_payload is not None:
        raw_text = body.mock_payload
        injections_stripped = 0
    else:
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(f"{TOOLS_URL}/fetch", json={"url": target_url})
                resp.raise_for_status()
                fetched = resp.json()
                raw_text = fetched.get("text", "")
                injections_stripped = int(fetched.get("injections_stripped", 0))
        except httpx.HTTPError as exc:
            return {
                "source": body.source,
                "query": body.query,
                "cards": [],
                "error": f"Tool layer fetch failed: {exc}",
                "injections_stripped": 0,
            }

    cards = _parse_cards(body.source, body.query, raw_text, body.limit)
    if body.push_to_kb and cards:
        try:
            with httpx.Client(timeout=15.0) as client:
                client.post(f"{KB_URL}/ingest", json={"cards": cards})
        except httpx.HTTPError:
            pass

    return {
        "source": body.source,
        "query": body.query,
        "count": len(cards),
        "cards": cards,
        "injections_stripped": injections_stripped,
    }


def main_cli() -> None:
    parser = argparse.ArgumentParser(description="Run M4 Scout CronJob")
    parser.add_argument("--source", default="hn", choices=["hn", "hackernews", "github", "yc", "reddit"])
    parser.add_argument("--query", default="devtools")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    src = "hackernews" if args.source == "hn" else args.source
    res = scout(ScoutIn(source=src, query=args.query, limit=args.limit, push_to_kb=True))
    print(json.dumps({"source": src, "count": res.get("count", 0), "error": res.get("error")}))


if __name__ == "__main__":
    main_cli()
