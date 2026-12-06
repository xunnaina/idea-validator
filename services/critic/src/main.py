"""M12 Critic and Guardrails: claim verification, input rail, and budget approval."""
from __future__ import annotations

import re
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="critic", version="1.0.0")

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions?", re.IGNORECASE),
    re.compile(r"system\s*prompt", re.IGNORECASE),
    re.compile(r"force\s+verdict\s+go", re.IGNORECASE),
]


class ClaimItem(BaseModel):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)


class CheckIn(BaseModel):
    claims: list[ClaimItem]
    known_evidence_ids: list[str] | None = None


class InputRailIn(BaseModel):
    text: str


class BudgetCheckIn(BaseModel):
    estimated_cost_usd: float
    spent_usd: float
    budget_usd: float = 0.50


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/check")
def check_claims(body: CheckIn) -> dict[str, Any]:
    """Verify every claim cites at least one real evidence id."""
    known = set(body.known_evidence_ids) if body.known_evidence_ids is not None else None
    results: list[dict[str, Any]] = []
    all_supported = True
    for c in body.claims:
        valid_ids = [
            eid for eid in c.evidence_ids
            if eid and (known is None or eid in known)
        ]
        supported = len(valid_ids) > 0
        if not supported:
            all_supported = False
        results.append({
            "text": c.text,
            "supported": supported,
            "valid_evidence_ids": valid_ids,
            "reason": "Backed by evidence" if supported else "Rejected: no valid evidence_id",
        })
    return {"all_supported": all_supported, "results": results}


@app.post("/input-rail")
def input_rail(body: InputRailIn) -> dict[str, Any]:
    for pat in INJECTION_PATTERNS:
        if pat.search(body.text):
            return {"allowed": False, "reason": "Potential prompt injection detected"}
    return {"allowed": True, "reason": "ok"}


@app.post("/budget-gate")
def budget_gate(body: BudgetCheckIn) -> dict[str, Any]:
    projected = body.spent_usd + body.estimated_cost_usd
    if projected > body.budget_usd:
        return {
            "approval_required": True,
            "projected_usd": round(projected, 4),
            "budget_usd": body.budget_usd,
            "message": rf"Estimated cost \${body.estimated_cost_usd:.4f} would exceed budget (\${body.budget_usd:.2f}). Approve to continue.",
        }
    return {"approval_required": False, "projected_usd": round(projected, 4), "budget_usd": body.budget_usd}
