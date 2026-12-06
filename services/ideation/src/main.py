"""M8 Idea Generator: Ideator, Gap Analyst, and Skeptic debate loop."""
from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="ideation", version="1.0.0")
CRITIC_URL = os.getenv("CRITIC_URL", "http://critic:8000")


class GenerateIn(BaseModel):
    profile: dict[str, Any]
    niches: list[dict[str, Any]] = Field(default_factory=list)
    gaps: list[dict[str, Any]] = Field(default_factory=list)
    evidence_items: list[dict[str, Any]] = Field(default_factory=list)
    debate_rounds: int = 3
    max_ideas: int = 4


class ChallengeIn(BaseModel):
    idea_title: str
    claim: str
    evidence_items: list[dict[str, Any]] = Field(default_factory=list)


def _ideator_propose(profile: dict[str, Any], gaps: list[dict[str, Any]], max_ideas: int) -> list[dict[str, Any]]:
    skills = ", ".join(profile.get("skills", ["python"]))
    goal = profile.get("goal", "portfolio")
    ideas: list[dict[str, Any]] = []
    for idx, g in enumerate(gaps[:max_ideas]):
        ev_id = g.get("evidence_id") or f"{g.get('card_id', 'card_0')}#c0"
        ideas.append({
            "idea_id": f"gen_{idx + 1}",
            "title": f"{g.get('niche', 'devtools').title()} Helper for {goal.title()}",
            "summary": f"Addresses: {g.get('gap', 'workflow bottleneck')} using {skills}.",
            "niche": g.get("niche", "devtools"),
            "evidence_ids": [ev_id],
            "complaints": [g.get("gap", "")],
            "survives": True,
        })
    if not ideas:
        ideas.append({
            "idea_id": "gen_1",
            "title": "Automated Repo Onboarding & Rubric Checker",
            "summary": f"Built with {skills} for {goal} teams.",
            "niche": "devtools",
            "evidence_ids": [],
            "complaints": [],
            "survives": True,
        })
    return ideas


def _skeptic_debate(
    ideas: list[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
    rounds: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run up to `rounds` debate steps; drop ideas defeated by strong evidence."""
    debate_log: list[dict[str, Any]] = []
    ev_ids = [e.get("evidence_id") for e in evidence_items if e.get("evidence_id")]
    for r in range(1, min(rounds, 3) + 1):
        for idea in ideas:
            if not idea["survives"]:
                continue
            # Gap Analyst attaches extra supporting evidence if available
            if ev_ids and len(idea["evidence_ids"]) < 3:
                for eid in ev_ids:
                    if eid not in idea["evidence_ids"]:
                        idea["evidence_ids"].append(eid)
                        break
            # Skeptic challenges ideas that have zero evidence after round 2
            if r >= 2 and len(idea["evidence_ids"]) == 0:
                idea["survives"] = False
                debate_log.append({
                    "round": r,
                    "idea_id": idea["idea_id"],
                    "skeptic_objection": "No supporting gap evidence in knowledge base.",
                    "critic_accepted": True,
                    "outcome": "dropped",
                })
            else:
                debate_log.append({
                    "round": r,
                    "idea_id": idea["idea_id"],
                    "skeptic_objection": "Market may have incumbents; requires narrow niche.",
                    "critic_accepted": False,
                    "outcome": "survived",
                })
    survivors = [i for i in ideas if i["survives"]]
    return survivors, debate_log


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/generate")
def generate(body: GenerateIn) -> dict[str, Any]:
    proposals = _ideator_propose(body.profile, body.gaps, body.max_ideas)
    survivors, debate_log = _skeptic_debate(proposals, body.evidence_items, body.debate_rounds)
    return {
        "proposed_count": len(proposals),
        "survivor_count": len(survivors),
        "ideas": survivors,
        "debate_log": debate_log,
    }


@app.post("/challenge")
def challenge(body: ChallengeIn) -> dict[str, Any]:
    """Skeptic produces an evidence-backed counter-claim; Critic verifies if it holds."""
    matching_ids = [
        e["evidence_id"]
        for e in body.evidence_items
        if e.get("evidence_id")
    ][:2]
    objection = {
        "claim": f"Counter-argument to '{body.claim}' for {body.idea_title}",
        "evidence_ids": matching_ids,
        "score_penalty": 0.5 if matching_ids else 0.0,
        "confidence_penalty": 0.1 if matching_ids else 0.0,
    }
    supported = bool(matching_ids)
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(
                f"{CRITIC_URL}/check",
                json={"claims": [{"text": objection["claim"], "evidence_ids": matching_ids}]},
            )
            if resp.status_code == 200:
                supported = resp.json().get("all_supported", supported)
    except httpx.HTTPError:
        pass

    objection["supported"] = supported
    if not supported:
        objection["score_penalty"] = 0.0
        objection["confidence_penalty"] = 0.0
    return objection
