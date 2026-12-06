"""M5 Tool Layer: the single controlled exit to the internet."""
from __future__ import annotations

import os
import time
from collections import defaultdict
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .sanitizer import sanitize_text

app = FastAPI(title="tools", version="1.0.0")

ALLOWED_DOMAINS: set[str] = {
    "hacker-news.firebaseio.com",
    "hn.algolia.com",
    "api.github.com",
    "www.ycombinator.com",
    "api.ycombinator.com",
    "api.producthunt.com",
    "www.reddit.com",
    "oauth.reddit.com",
}

RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "30"))
USER_AGENT = os.getenv("USER_AGENT", "idea-validator-student-project/0.1")

_url_cache: dict[str, dict[str, Any]] = {}
_domain_hits: dict[str, list[float]] = defaultdict(list)
_robots_cache: dict[str, list[str]] = {}


class FetchIn(BaseModel):
    url: str
    use_cache: bool = True
    mock_body: str | None = None


def _check_allowlist(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=400, detail="Invalid URL")
    host = parsed.netloc.split(":")[0].lower()
    if host not in ALLOWED_DOMAINS:
        raise HTTPException(status_code=403, detail=f"Domain '{host}' not in allow-list")
    return host


def _check_rate_limit(host: str) -> None:
    now = time.time()
    window = [t for t in _domain_hits[host] if now - t < 60.0]
    if len(window) >= RATE_LIMIT_PER_MIN:
        raise HTTPException(status_code=429, detail=f"Rate limit exceeded for {host}")
    window.append(now)
    _domain_hits[host] = window


def _is_allowed_by_robots(host: str, path: str) -> bool:
    disallowed = _robots_cache.get(host, [])
    return not any(path.startswith(prefix) for prefix in disallowed if prefix)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/fetch")
def fetch(body: FetchIn) -> dict[str, Any]:
    host = _check_allowlist(body.url)
    parsed = urlparse(body.url)

    if body.use_cache and body.url in _url_cache:
        cached = _url_cache[body.url]
        return {**cached, "cache_hit": True}

    _check_rate_limit(host)
    if not _is_allowed_by_robots(host, parsed.path or "/"):
        raise HTTPException(status_code=403, detail="Blocked by robots.txt")

    if body.mock_body is not None:
        raw_text = body.mock_body
        status_code = 200
    else:
        headers = {"User-Agent": USER_AGENT}
        try:
            with httpx.Client(timeout=10.0, headers=headers, follow_redirects=True) as client:
                resp = client.get(body.url)
                status_code = resp.status_code
                raw_text = resp.text
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Upstream fetch error: {exc}") from exc

    clean_text, stripped = sanitize_text(raw_text)
    result = {
        "url": body.url,
        "host": host,
        "status_code": status_code,
        "text": clean_text,
        "injections_stripped": stripped,
        "cache_hit": False,
    }
    if body.use_cache:
        _url_cache[body.url] = result
    return result
