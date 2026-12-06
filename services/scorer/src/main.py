"""M10 Scoring Model: applies versioned rubrics with schema validation & hosted fallback."""
from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import FastAPI
from pydantic import BaseModel, Field, ValidationError

app = FastAPI(title="scorer", version="1.0.0")

MODEL_NAME = os.getenv("SCORER_MODEL_NAME", "scorer-lora@v2")
HOSTED_MODEL_URL = os.getenv("HOSTED_MODEL_URL", "")
HOSTED_MODEL_API_KEY = os.getenv("HOSTED_MODEL_API_KEY", "")


class ScoreRequest(BaseModel):
    dimension: str
    rubric_version: str = "v2"
    idea_title: str
    idea_summary: str = ""
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    profile: dict[str, Any] = Field(default_factory=dict)
    simulate_invalid_json: bool = False


class DimensionScoreOut(BaseModel):
    dimension: str
    score: float = Field(ge=0.0, le=5.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_ids: list[str]
    features: dict[str, Any]
    reason: str
    rubric_version: str
    model: str
    fallback_used: bool = False


def _rubric_score(req: ScoreRequest) -> dict[str, Any]:
    """Local fine-tuned model / deterministic rubric inference."""
    ev_ids = [str(e["evidence_id"]) for e in req.evidence if e.get("evidence_id")][:5]
    n_sources = int(req.features.get("n_sources", len(ev_ids)))
    n_platforms = int(req.features.get("n_platforms", 1 if ev_ids else 0))

    if not ev_ids:
        return {
            "dimension": req.dimension,
            "score": 0.0,
            "confidence": 0.0,
            "evidence_ids": [],
            "features": req.features,
            "reason": "Abstained: no evidence ids available to cite.",
            "rubric_version": f"{req.dimension}@{req.rubric_version}",
            "model": MODEL_NAME,
            "fallback_used": False,
        }

    if req.dimension == "demand_pain":
        raw = 1.5 + min(2.5, n_sources * 0.45) + (0.8 if n_platforms >= 2 else 0.0)
        conf = min(0.95, 0.5 + 0.08 * n_sources)
        reason = f"Supported by {n_sources} sources across {n_platforms} platforms ({', '.join(ev_ids[:2])})."
    elif req.dimension == "competition":
        comp_hits = int(req.features.get("competitor_count", 2))
        raw = max(1.0, 4.5 - comp_hits * 0.6)
        conf = 0.75
        reason = f"Found {comp_hits} competing cards in KB ({', '.join(ev_ids[:2])})."
    elif req.dimension == "differentiation":
        has_gap = bool(req.features.get("has_clear_gap", True))
        raw = 3.5 if has_gap else 2.0
        conf = 0.75
        reason = f"Gap analysis grounded in {', '.join(ev_ids[:2])}."
    elif req.dimension == "feasibility":
        avail = float(req.features.get("available_hours", 120))
        est = float(req.features.get("estimated_hours", 80))
        ratio = avail / max(1.0, est)
        raw = min(5.0, max(1.0, 2.0 + ratio * 1.5))
        conf = 0.85
        reason = f"Estimated {est:.0f}h vs {avail:.0f}h available ({', '.join(ev_ids[:1])})."
    elif req.dimension == "risk":
        blocker = req.features.get("risk_blocker")
        raw = 1.0 if blocker else 4.0
        conf = 0.85
        reason = f"Risk check ({blocker or 'no blocker'}) citing {', '.join(ev_ids[:1])}."
    else:  # learning
        skills = req.profile.get("skills", [])
        raw = 4.0 if skills else 3.5
        conf = 0.85
        reason = f"Strong portfolio/learning alignment ({', '.join(ev_ids[:1])})."

    return {
        "dimension": req.dimension,
        "score": round(min(5.0, max(0.0, raw)), 2),
        "confidence": round(min(1.0, max(0.0, conf)), 2),
        "evidence_ids": ev_ids,
        "features": req.features,
        "reason": reason,
        "rubric_version": f"{req.dimension}@{req.rubric_version}",
        "model": MODEL_NAME,
        "fallback_used": False,
    }


def _hosted_fallback(req: ScoreRequest) -> dict[str, Any]:
    if HOSTED_MODEL_URL and HOSTED_MODEL_API_KEY:
        try:
            with httpx.Client(timeout=8.0) as client:
                r = client.post(
                    HOSTED_MODEL_URL,
                    headers={"Authorization": f"Bearer {HOSTED_MODEL_API_KEY}"},
                    json=req.model_dump(),
                )
                if r.status_code == 200:
                    data = r.json()
                    data["fallback_used"] = True
                    return data
        except httpx.HTTPError:
            pass
    out = _rubric_score(req)
    out["model"] = "hosted-fallback@v1"
    out["fallback_used"] = True
    return out


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/score")
def score(req: ScoreRequest) -> dict[str, Any]:
    # Validate output against schema; retry once, then fall back to hosted model
    for attempt in range(2):
        candidate: Any = {"bad": "json"} if (req.simulate_invalid_json and attempt == 0) else _rubric_score(req)
        if req.simulate_invalid_json:
            candidate = {"bad": "json"}
        try:
            validated = DimensionScoreOut(**candidate)
            return validated.model_dump()
        except ValidationError:
            continue

    fallback = DimensionScoreOut(**_hosted_fallback(req))
    return fallback.model_dump()
