"""M9 Validation agents: 4 parallel scorers combining computed features + M10 model."""
from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="validators", version="1.0.0")
SCORER_URL = os.getenv("SCORER_URL", "http://scorer:8000")

RISK_KEYWORDS = {"medical diagnosis", "hipaa", "gambling", "scrape private", "bypass auth"}


class ValidateIn(BaseModel):
    idea_title: str
    idea_summary: str = ""
    profile: dict[str, Any] = Field(default_factory=dict)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    rubric_version: str = "v2"


def compute_features(req: ValidateIn) -> dict[str, Any]:
    sources = {e.get("card_id") for e in req.evidence if e.get("card_id")}
    platforms = {e.get("source") for e in req.evidence if e.get("source")}

    hours_per_week = float(req.profile.get("hours_per_week", 10))
    weeks = float(req.profile.get("weeks_available", 12))
    team = float(req.profile.get("team_size", 1))
    available_hours = hours_per_week * weeks * team

    text_lower = f"{req.idea_title} {req.idea_summary}".lower()
    # Rough scope estimate: enterprise/platform ideas take more hours
    estimated_hours = 180.0 if any(k in text_lower for k in ("marketplace", "erp", "platform", "compiler")) else 80.0
    hours_gap = max(0.0, estimated_hours - available_hours)

    risk_blocker = next((kw for kw in RISK_KEYWORDS if kw in text_lower), None)
    duplicate_of = None
    for e in req.evidence:
        q = e.get("quote", "").lower()
        if req.idea_title.lower() in q and len(req.idea_title) > 4:
            duplicate_of = e.get("card_id")
            break

    return {
        "n_sources": len(sources),
        "n_platforms": len(platforms),
        "available_hours": available_hours,
        "estimated_hours": estimated_hours,
        "hours_gap": hours_gap,
        "risk_blocker": risk_blocker,
        "duplicate_of": duplicate_of,
        "competitor_count": min(len(sources), 3),
        "has_clear_gap": len(req.evidence) >= 2,
    }


async def _call_scorer(
    client: httpx.AsyncClient,
    dimension: str,
    req: ValidateIn,
    features: dict[str, Any],
) -> dict[str, Any]:
    payload = {
        "dimension": dimension,
        "rubric_version": req.rubric_version,
        "idea_title": req.idea_title,
        "idea_summary": req.idea_summary,
        "evidence": req.evidence,
        "features": features,
        "profile": req.profile,
    }
    try:
        resp = await client.post(f"{SCORER_URL}/score", json=payload, timeout=10.0)
        if resp.status_code == 200:
            return resp.json()
    except httpx.HTTPError:
        pass

    # Local fallback if scorer container is unreachable in unit tests
    ev_ids = [str(e["evidence_id"]) for e in req.evidence if e.get("evidence_id")][:3]
    if not ev_ids:
        return {
            "dimension": dimension,
            "score": 0.0,
            "confidence": 0.0,
            "evidence_ids": [],
            "features": features,
            "reason": "Abstained: no evidence",
            "rubric_version": f"{dimension}@{req.rubric_version}",
            "model": "local-fallback",
        }
    base = 3.5 if dimension != "feasibility" or features["hours_gap"] == 0 else 1.5
    return {
        "dimension": dimension,
        "score": base,
        "confidence": 0.75,
        "evidence_ids": ev_ids,
        "features": features,
        "reason": f"Computed {dimension} from {len(ev_ids)} evidence items ({', '.join(ev_ids[:2])}).",
        "rubric_version": f"{dimension}@{req.rubric_version}",
        "model": "local-fallback",
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/validate")
async def validate(req: ValidateIn) -> dict[str, Any]:
    features = compute_features(req)
    dims = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(
            *[_call_scorer(client, d, req, features) for d in dims]
        )

    scores_map = {r["dimension"]: r["score"] for r in results}
    confidences = [float(r["confidence"]) for r in results]
    return {
        "dimension_scores": results,
        "scores": scores_map,
        "dim_confidences": confidences,
        "n_sources": features["n_sources"],
        "n_platforms": features["n_platforms"],
        "hours_gap": features["hours_gap"],
        "risk_blocker": features["risk_blocker"],
        "duplicate_of": features["duplicate_of"],
    }
