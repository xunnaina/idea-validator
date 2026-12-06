"""M11 Verdict Engine HTTP API."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .engine import DIMS, decide

app = FastAPI(title="verdict", version="1.0.0")


class VerdictIn(BaseModel):
    idea_id: str = "idea_unknown"
    version: int = 1
    run_id: str = "run_unknown"
    scores: dict[str, float]
    weights: dict[str, float]
    dim_confidences: list[float] = Field(min_length=6, max_length=6)
    n_sources: int
    n_platforms: int
    hours_gap: float = 0.0
    risk_blocker: str | None = None
    duplicate_of: str | None = None
    config: dict[str, float] | None = None
    rubric_version: str = "r1"
    weights_version: str = "w1"


class WhatIfIn(VerdictIn):
    overrides: dict[str, float] = Field(default_factory=dict)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


def _run_decide(body: VerdictIn, score_overrides: dict[str, float] | None = None) -> dict[str, Any]:
    missing = [dimension for dimension in DIMS if dimension not in body.scores]
    if missing:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=f"Missing dimension scores: {', '.join(missing)}")
    scores = {d: float(body.scores[d]) for d in DIMS}
    if score_overrides:
        for k, v in score_overrides.items():
            if k in scores:
                scores[k] = max(0.0, min(5.0, float(v)))

    r = decide(
        scores=scores,
        weights=body.weights,
        dim_confidences=body.dim_confidences,
        n_sources=body.n_sources,
        n_platforms=body.n_platforms,
        hours_gap=body.hours_gap,
        risk_blocker=body.risk_blocker,
        duplicate_of=body.duplicate_of,
        cfg=body.config,
        rubric_version=body.rubric_version,
        weights_version=body.weights_version,
    )
    return {
        "idea_id": body.idea_id,
        "version": body.version,
        "run_id": body.run_id,
        **r.__dict__,
    }


@app.post("/verdict")
def verdict(body: VerdictIn) -> dict[str, Any]:
    return _run_decide(body)


@app.post("/whatif")
def whatif(body: WhatIfIn) -> dict[str, Any]:
    res = _run_decide(body, score_overrides=body.overrides)
    res["version"] = body.version + 1
    return res
