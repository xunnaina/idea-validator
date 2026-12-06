"""M3 Orchestrator: supervisor state machine for Discover and Validate workflows."""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

app = FastAPI(title="orchestrator", version="1.0.0")

PROFILE_URL = os.getenv("PROFILE_URL", "http://profile:8000")
KB_URL = os.getenv("KB_URL", "http://kb:8000")
SCOUTS_URL = os.getenv("SCOUTS_URL", "http://scouts:8000")
ANALYST_URL = os.getenv("ANALYST_URL", "http://analyst:8000")
IDEATION_URL = os.getenv("IDEATION_URL", "http://ideation:8000")
VALIDATORS_URL = os.getenv("VALIDATORS_URL", "http://validators:8000")
VERDICT_URL = os.getenv("VERDICT_URL", "http://verdict:8000")
CRITIC_URL = os.getenv("CRITIC_URL", "http://critic:8000")
AGENTOPS_URL = os.getenv("AGENTOPS_URL", "http://agentops:8000")

GOAL_WEIGHTS: dict[str, dict[str, float]] = {
    "startup": {"demand_pain": 25, "competition": 20, "differentiation": 20, "feasibility": 15, "risk": 15, "learning": 5},
    "portfolio": {"demand_pain": 15, "competition": 15, "differentiation": 15, "feasibility": 25, "risk": 10, "learning": 20},
    "course_project": {"demand_pain": 10, "competition": 10, "differentiation": 15, "feasibility": 35, "risk": 10, "learning": 20},
}

MAX_COST_USD = float(os.getenv("MAX_COST_USD_PER_RUN", "0.50"))
RUBRIC_VERSION = os.getenv("RUBRIC_VERSION", "v2")

_runs: dict[str, dict[str, Any]] = {}


class DiscoverIn(BaseModel):
    user_id: str = "u_demo"
    niche: str = "devtools"
    profile: dict[str, Any] | None = None
    deep_search: bool = False


class ValidateRunIn(BaseModel):
    user_id: str = "u_demo"
    idea_id: str | None = None
    idea_title: str
    idea_summary: str = ""
    profile: dict[str, Any] | None = None
    evidence: list[dict[str, Any]] | None = None
    deep_search: bool = False


class AnswerIn(BaseModel):
    answer: str


class ApproveIn(BaseModel):
    approved: bool


class ChallengeRunIn(BaseModel):
    claim: str


class WhatIfRunIn(BaseModel):
    overrides: dict[str, float] = Field(default_factory=dict)


def _emit(run_id: str, agent: str, kind: str, tool: str, output: Any, cost_usd: float = 0.0002, latency_ms: int = 40) -> None:
    run = _runs[run_id]
    step_id = len(run["events"]) + 1
    ev = {
        "run_id": run_id,
        "step_id": step_id,
        "agent": agent,
        "kind": kind,
        "tool": tool,
        "output": output,
        "cost_usd": cost_usd,
        "latency_ms": latency_ms,
        "ts": datetime.now(UTC).isoformat(),
    }
    run["events"].append(ev)
    run["spent_usd"] = round(run["spent_usd"] + cost_usd, 6)
    try:
        with httpx.Client(timeout=2.0) as client:
            client.post(f"{AGENTOPS_URL}/trace", json=ev)
    except httpx.HTTPError:
        pass


def _post_json(url: str, payload: dict[str, Any], timeout: float = 8.0) -> dict[str, Any] | None:
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.post(url, json=payload)
            if r.status_code == 200:
                return r.json()
    except httpx.HTTPError:
        pass
    return None


def _get_json(url: str, timeout: float = 5.0) -> dict[str, Any] | None:
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.get(url)
            if r.status_code == 200:
                return r.json()
    except httpx.HTTPError:
        pass
    return None


def _resolve_profile(user_id: str, provided: dict[str, Any] | None) -> dict[str, Any]:
    if provided:
        return provided
    fetched = _get_json(f"{PROFILE_URL}/profile/{user_id}")
    if fetched:
        return fetched
    return {
        "user_id": user_id,
        "profile_version": 1,
        "skills": ["python", "react"],
        "hours_per_week": 15,
        "weeks_available": 12,
        "team_size": 2,
        "compute": "laptop",
        "goal": "portfolio",
    }


def _save_idea_version(run_id: str, verdict: dict[str, Any]) -> None:
    run = _runs[run_id]
    req = run["request"]
    payload = {
        "user_id": req.get("user_id", "u_demo"),
        "idea_id": run["idea_id"],
        "title": req.get("idea_title", "Untitled idea"),
        "description": req.get("idea_summary", ""),
        "verdict": verdict,
    }
    _post_json(f"{PROFILE_URL}/ideas/versions", payload)


def _challenge_dimension(claim: str) -> str:
    text = claim.lower()
    if "compet" in text or "crowd" in text:
        return "competition"
    if "differ" in text or "unique" in text or "gap" in text:
        return "differentiation"
    if "feasib" in text or "hour" in text or "build" in text:
        return "feasibility"
    if "risk" in text or "legal" in text or "privacy" in text:
        return "risk"
    if "learn" in text or "portfolio" in text:
        return "learning"
    return "demand_pain"


def _execute_validate(run_id: str) -> dict[str, Any]:
    run = _runs[run_id]
    req = run["request"]
    profile = run["profile"]
    title = req["idea_title"]
    summary = req.get("idea_summary", "")

    # Step 1: Input rail (M12)
    rail = _post_json(f"{CRITIC_URL}/input-rail", {"text": f"{title} {summary}"})
    if rail and not rail.get("allowed", True):
        run["status"] = "BLOCKED"
        _emit(run_id, "critic", "decision", "input_rail", rail)
        return {"error": rail.get("reason", "Blocked by input rail")}

    # Step 2: Evidence retrieval (M6)
    evidence = req.get("evidence")
    if evidence is None:
        kb_res = _post_json(f"{KB_URL}/search", {"query": f"{title} {summary}", "top_k": 6})
        evidence = kb_res.get("items", []) if kb_res else []
    _emit(run_id, "kb_retriever", "tool_call", "search_kb", {"hits": len(evidence)}, cost_usd=0.0003)

    # Step 3: Parallel 4-scorer validation (M9 + M10)
    t0 = time.time()
    val_res = _post_json(
        f"{VALIDATORS_URL}/validate",
        {
            "idea_title": title,
            "idea_summary": summary,
            "profile": profile,
            "evidence": evidence,
            "rubric_version": RUBRIC_VERSION,
        },
    )
    if not val_res:
        # Local deterministic fallback if validators service is offline
        ev_ids = [e.get("evidence_id", "") for e in evidence if e.get("evidence_id")]
        n_sources = len({e.get("card_id", idx) for idx, e in enumerate(evidence)})
        n_platforms = len({e.get("source", "hn") for e in evidence})
        dims = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
        val_res = {
            "scores": {d: (3.5 if ev_ids else 0.0) for d in dims},
            "dim_confidences": [0.8 if ev_ids else 0.0] * 6,
            "dimension_scores": [
                {"dimension": d, "score": (3.5 if ev_ids else 0.0), "confidence": (0.8 if ev_ids else 0.0), "evidence_ids": ev_ids[:3]}
                for d in dims
            ],
            "n_sources": n_sources,
            "n_platforms": n_platforms,
            "hours_gap": 0.0,
            "risk_blocker": None,
            "duplicate_of": None,
        }
    _emit(run_id, "validators", "llm_call", "score_4_parallel", {"n_sources": val_res["n_sources"]}, cost_usd=0.0012, latency_ms=int((time.time() - t0) * 1000))

    # Step 4: Deterministic Verdict Engine (M11)
    goal = profile.get("goal", "portfolio")
    weights = GOAL_WEIGHTS.get(goal, GOAL_WEIGHTS["portfolio"])
    verdict_payload = {
        "idea_id": run["idea_id"],
        "version": run.get("version", 1),
        "run_id": run_id,
        "scores": val_res["scores"],
        "weights": weights,
        "dim_confidences": val_res["dim_confidences"],
        "n_sources": val_res["n_sources"],
        "n_platforms": val_res["n_platforms"],
        "hours_gap": val_res.get("hours_gap", 0.0),
        "risk_blocker": val_res.get("risk_blocker"),
        "duplicate_of": val_res.get("duplicate_of"),
        "rubric_version": RUBRIC_VERSION,
        "weights_version": f"{goal}@v1",
    }
    profile_version = int(profile.get("profile_version", 1))
    cache_res = _get_json(
        f"{PROFILE_URL}/cache/verdict"
        f"?idea_id={run['idea_id']}&profile_version={profile_version}&rubric_version={RUBRIC_VERSION}"
    )
    if cache_res and cache_res.get("cache_hit"):
        verdict_res = cache_res.get("data")
        verdict_res["cache_hit"] = True
        _emit(run_id, "profile_cache", "decision", "cache_lookup", {"cache_hit": True})
    else:
        verdict_res = _post_json(f"{VERDICT_URL}/verdict", verdict_payload)
        if verdict_res:
            _post_json(
                f"{PROFILE_URL}/cache/verdict",
                {
                    "idea_id": run["idea_id"],
                    "profile_version": profile_version,
                    "rubric_version": RUBRIC_VERSION,
                    "data": verdict_res,
                },
            )
        _emit(run_id, "profile_cache", "decision", "cache_lookup", {"cache_hit": False})
    if not verdict_res:
        verdict_res = {"idea_id": run["idea_id"], "verdict": "INSUFFICIENT_EVIDENCE", "reason": "Verdict service unavailable"}
    verdict_res["scores"] = val_res.get("dimension_scores", [])
    _emit(run_id, "verdict_engine", "decision", "m11_decide", {"verdict": verdict_res.get("verdict"), "score": verdict_res.get("score")})

    run["status"] = "COMPLETED"
    run["evidence"] = evidence
    run["verdict_payload"] = verdict_payload
    run["result"] = verdict_res
    _save_idea_version(run_id, verdict_res)
    return verdict_res


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/validate")
def start_validate(body: ValidateRunIn) -> dict[str, Any]:
    run_id = f"run_{uuid.uuid4().hex[:8]}"
    idea_id = body.idea_id or f"idea_{uuid.uuid4().hex[:6]}"
    profile = _resolve_profile(body.user_id, body.profile)
    _runs[run_id] = {
        "run_id": run_id,
        "idea_id": idea_id,
        "workflow": "validate",
        "status": "RUNNING",
        "version": 1,
        "profile": profile,
        "request": body.model_dump(),
        "events": [],
        "spent_usd": 0.0,
        "result": None,
    }

    if body.deep_search:
        _post_json(
            f"{CRITIC_URL}/budget-gate",
            {
                "estimated_cost_usd": 0.60,
                "spent_usd": 0.0,
                "budget_usd": MAX_COST_USD,
            },
        )
        _runs[run_id]["status"] = "WAITING_APPROVAL"
        _runs[run_id]["pending_prompt"] = r"Deep search across external sources costs ~\$0.60 and exceeds the \$0.50 run budget. Approve?"
        _emit(run_id, "critic", "decision", "budget_gate", {"approval_required": True})
        return {"run_id": run_id, "status": "WAITING_APPROVAL", "prompt": _runs[run_id]["pending_prompt"]}

    if len(body.idea_summary.strip()) < 10 and not body.evidence:
        _runs[run_id]["status"] = "WAITING_ANSWER"
        _runs[run_id]["pending_prompt"] = "Who is the target user and what core problem does this idea solve?"
        _emit(run_id, "orchestrator", "decision", "clarify", {"question": _runs[run_id]["pending_prompt"]})
        return {"run_id": run_id, "status": "WAITING_ANSWER", "prompt": _runs[run_id]["pending_prompt"]}

    result = _execute_validate(run_id)
    return {"run_id": run_id, "status": _runs[run_id]["status"], "result": result}


@app.post("/discover")
def start_discover(body: DiscoverIn) -> dict[str, Any]:
    run_id = f"run_{uuid.uuid4().hex[:8]}"
    profile = _resolve_profile(body.user_id, body.profile)
    _runs[run_id] = {
        "run_id": run_id,
        "workflow": "discover",
        "status": "RUNNING",
        "profile": profile,
        "request": body.model_dump(),
        "events": [],
        "spent_usd": 0.0,
        "result": None,
    }

    analyst_res = _post_json(f"{ANALYST_URL}/analyze", {"niche": body.niche}) or {"niches": [], "gaps": []}
    _emit(run_id, "analyst", "tool_call", "analyze_niches", {"niches": len(analyst_res.get("niches", []))})

    kb_res = _post_json(f"{KB_URL}/search", {"query": body.niche, "top_k": 6}) or {"items": []}
    _emit(run_id, "kb_retriever", "tool_call", "search_kb", {"hits": len(kb_res.get("items", []))})

    gen_res = _post_json(
        f"{IDEATION_URL}/generate",
        {
            "profile": profile,
            "niches": analyst_res.get("niches", []),
            "gaps": analyst_res.get("gaps", []),
            "evidence_items": kb_res.get("items", []),
            "debate_rounds": 3,
        },
    ) or {"ideas": []}
    _emit(run_id, "ideation", "llm_call", "debate_loop", {"survivors": len(gen_res.get("ideas", []))}, cost_usd=0.0015)

    ranked: list[dict[str, Any]] = []
    for idea in gen_res.get("ideas", []):
        sub_run = start_validate(
            ValidateRunIn(
                user_id=body.user_id,
                idea_id=idea.get("idea_id"),
                idea_title=idea.get("title", "Generated Idea"),
                idea_summary=idea.get("summary", "Generated from niche gaps."),
                profile=profile,
                evidence=kb_res.get("items", []),
            )
        )
        ranked.append({"idea": idea, "verdict": sub_run.get("result", {})})

    _runs[run_id]["status"] = "COMPLETED"
    _runs[run_id]["result"] = {"niche": body.niche, "ideas": ranked, "debate_log": gen_res.get("debate_log", [])}
    return {"run_id": run_id, "status": "COMPLETED", "result": _runs[run_id]["result"]}


@app.post("/runs/{run_id}/answer")
def answer_question(run_id: str, body: AnswerIn) -> dict[str, Any]:
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    run["request"]["idea_summary"] = body.answer
    _emit(run_id, "user", "decision", "answer", {"answer": body.answer})
    result = _execute_validate(run_id)
    return {"run_id": run_id, "status": run["status"], "result": result}


@app.post("/runs/{run_id}/approve")
def approve_step(run_id: str, body: ApproveIn) -> dict[str, Any]:
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    _emit(run_id, "user", "decision", "budget_approval", {"approved": body.approved})
    run["request"]["deep_search"] = False
    if body.approved:
        _post_json(f"{SCOUTS_URL}/scout", {"source": "hackernews", "query": run["request"].get("idea_title", "devtools"), "push_to_kb": True})
    result = _execute_validate(run_id)
    return {"run_id": run_id, "status": run["status"], "approved": body.approved, "result": result}


@app.post("/runs/{run_id}/challenge")
def challenge_run(run_id: str, body: ChallengeRunIn) -> dict[str, Any]:
    run = _runs.get(run_id)
    if not run or not run.get("verdict_payload"):
        raise HTTPException(status_code=404, detail="Completed run not found")
    obj = _post_json(
        f"{IDEATION_URL}/challenge",
        {"idea_title": run["request"]["idea_title"], "claim": body.claim, "evidence_items": run.get("evidence", [])},
    ) or {"supported": False, "score_penalty": 0.0, "confidence_penalty": 0.0}

    if obj.get("supported"):
        vp = dict(run["verdict_payload"])
        scores = dict(vp["scores"])
        dimension = _challenge_dimension(body.claim)
        scores[dimension] = max(0.0, scores[dimension] - float(obj.get("score_penalty", 0.5)))
        dim_order = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
        confs = list(vp["dim_confidences"])
        dim_index = dim_order.index(dimension)
        confs[dim_index] = max(0.0, confs[dim_index] - float(obj.get("confidence_penalty", 0.1)))
        vp["scores"] = scores
        vp["dim_confidences"] = confs
        vp["version"] = run["version"] + 1
        run["version"] = vp["version"]
        new_verdict = _post_json(f"{VERDICT_URL}/verdict", vp)
        if new_verdict:
            run["result"] = new_verdict
        run["verdict_payload"] = vp

    _emit(run_id, "critic", "decision", "challenge", obj)
    if run.get("result"):
        _save_idea_version(run_id, run["result"])
    return {"challenge": obj, "result": run["result"]}


@app.post("/runs/{run_id}/whatif")
def whatif_run(run_id: str, body: WhatIfRunIn) -> dict[str, Any]:
    run = _runs.get(run_id)
    if not run or not run.get("verdict_payload"):
        raise HTTPException(status_code=404, detail="Completed run not found")
    vp = dict(run["verdict_payload"])
    vp["overrides"] = body.overrides
    new_verdict = _post_json(f"{VERDICT_URL}/whatif", vp)
    if not new_verdict:
        raise HTTPException(status_code=502, detail="Verdict engine unavailable")
    applied_scores = dict(vp["scores"])
    for dimension, value in body.overrides.items():
        if dimension in applied_scores:
            applied_scores[dimension] = max(0.0, min(5.0, float(value)))
    vp["scores"] = applied_scores
    vp["version"] = new_verdict.get("version", vp.get("version", 1) + 1)
    run["verdict_payload"] = vp
    run["version"] = new_verdict.get("version", run["version"] + 1)
    run["result"] = new_verdict
    _emit(run_id, "verdict_engine", "decision", "whatif", {"overrides": body.overrides, "new_verdict": new_verdict.get("verdict")})
    _save_idea_version(run_id, new_verdict)
    return {"run_id": run_id, "version": run["version"], "result": new_verdict}


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.get("/runs/{run_id}/events")
def stream_events(run_id: str) -> StreamingResponse:
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    def _gen() -> Any:
        for ev in run["events"]:
            yield f"data: {json.dumps(ev)}\n\n"

    return StreamingResponse(_gen(), media_type="text/event-stream")
