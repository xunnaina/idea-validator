"""M7 Niche and Trend Analyst: clusters cards, builds monthly time series, finds gaps."""
from __future__ import annotations

import os
from collections import defaultdict
from typing import Any

import httpx
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="analyst", version="1.0.0")
KB_URL = os.getenv("KB_URL", "http://kb:8000")


class AnalyzeIn(BaseModel):
    cards: list[dict[str, Any]] = Field(default_factory=list)
    niche: str | None = None


def analyze_cards(cards: list[dict[str, Any]], niche_filter: str | None = None) -> dict[str, Any]:
    by_niche: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in cards:
        tags = c.get("niche_tags") or ["general"]
        for t in tags:
            if niche_filter and t != niche_filter:
                continue
            by_niche[t].append(c)

    niches: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []

    for niche_name, group in by_niche.items():
        monthly: dict[str, int] = defaultdict(int)
        for c in group:
            month = (c.get("published_at") or "2026-01")[:7]
            monthly[month] += 1
        sorted_months = sorted(monthly.items())
        counts = [cnt for _, cnt in sorted_months]

        if len(counts) >= 2 and counts[-1] > counts[0]:
            trend = "rising"
            growth = round((counts[-1] - counts[0]) / max(1, counts[0]), 2)
        elif len(group) >= 12:
            trend = "saturated"
            growth = 0.0
        else:
            trend = "flat"
            growth = 0.0

        sources = sorted({c.get("source", "unknown") for c in group})
        niches.append({
            "niche": niche_name,
            "card_count": len(group),
            "sources": sources,
            "trend": trend,
            "trend_growth": growth,
            "monthly_series": [{"month": m, "count": cnt} for m, cnt in sorted_months],
        })

        # Extract gap signals from problem statements
        for c in group[:5]:
            prob = c.get("problem") or c.get("summary") or ""
            if prob:
                gaps.append({
                    "niche": niche_name,
                    "card_id": c.get("id"),
                    "evidence_id": f"{c.get('id')}#c0",
                    "gap": prob[:180],
                    "source": c.get("source", "unknown"),
                })

    niches.sort(key=lambda n: (n["trend"] == "rising", n["card_count"]), reverse=True)
    return {"niches": niches, "gaps": gaps, "total_cards_analyzed": len(cards)}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/analyze")
def analyze(body: AnalyzeIn) -> dict[str, Any]:
    cards = body.cards
    if not cards:
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(f"{KB_URL}/cards", params={"limit": 500})
                if resp.status_code == 200:
                    cards = resp.json()
        except httpx.HTTPError:
            cards = []
    return analyze_cards(cards, body.niche)
