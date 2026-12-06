"""M13 AgenticOps: tracing, budgets, metrics, drift reports, replay, and dashboard."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

app = FastAPI(title="agentops", version="1.0.0")

_traces: dict[str, list[dict[str, Any]]] = defaultdict(list)
_verdict_history: list[dict[str, Any]] = []
_counters: dict[str, int] = defaultdict(int)
_drift_reports: list[dict[str, Any]] = []


class TraceIn(BaseModel):
    run_id: str
    step_id: int
    parent_step: int | None = None
    agent: str
    kind: str
    tool: str = ""
    input: Any = None
    output: Any = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    retries: int = 0
    model: str = ""
    cache_hit: bool = False
    error: str | None = None
    ts: str = ""


class VerdictEventIn(BaseModel):
    run_id: str
    verdict: str
    cost_usd: float = 0.0
    fallback_used: bool = False
    approvals: int = 0
    blocked_injections: int = 0


class DriftIn(BaseModel):
    total_cards: int
    sources: dict[str, int]
    niches: dict[str, int]
    stale_ratio: float = 0.0
    verdict_counts: dict[str, int] = {}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/trace")
def add_trace(body: TraceIn) -> dict[str, Any]:
    rec = body.model_dump()
    if not rec["ts"]:
        rec["ts"] = datetime.now(UTC).isoformat()
    _traces[body.run_id].append(rec)
    _counters["total_steps"] += 1
    if body.cache_hit:
        _counters["cache_hits"] += 1
    if body.error:
        _counters["errors"] += 1
    return {"stored": True, "run_id": body.run_id, "step_id": body.step_id}


@app.get("/runs/{run_id}/trace")
def get_trace(run_id: str) -> dict[str, Any]:
    steps = _traces.get(run_id, [])
    total_cost = round(sum(s.get("cost_usd", 0.0) for s in steps), 6)
    total_tokens = sum(s.get("tokens_in", 0) + s.get("tokens_out", 0) for s in steps)
    return {
        "run_id": run_id,
        "step_count": len(steps),
        "total_cost_usd": total_cost,
        "total_tokens": total_tokens,
        "steps": steps,
    }


@app.post("/replay/{run_id}")
def replay_run(run_id: str) -> dict[str, Any]:
    steps = _traces.get(run_id)
    if not steps:
        raise HTTPException(status_code=404, detail="Run trace not found")
    replayed = [
        {"step_id": s["step_id"], "agent": s["agent"], "tool": s.get("tool"), "recorded_output": s.get("output")}
        for s in steps
    ]
    return {"run_id": run_id, "replayed_steps": len(replayed), "steps": replayed}


@app.post("/events/verdict")
def record_verdict_event(body: VerdictEventIn) -> dict[str, bool]:
    _verdict_history.append(body.model_dump())
    _counters["verdicts_total"] += 1
    if body.fallback_used:
        _counters["fallbacks"] += 1
    _counters["approvals"] += body.approvals
    _counters["blocked_injections"] += body.blocked_injections
    return {"recorded": True}


@app.post("/drift")
def record_drift(body: DriftIn) -> dict[str, Any]:
    report = {
        **body.model_dump(),
        "ts": datetime.now(UTC).isoformat(),
    }
    _drift_reports.append(report)
    return report


@app.get("/drift")
def list_drift() -> list[dict[str, Any]]:
    return _drift_reports


@app.get("/metrics/json")
def metrics_json() -> dict[str, Any]:
    all_steps = [s for steps in _traces.values() for s in steps]
    total_cost = sum(s.get("cost_usd", 0.0) for s in all_steps)
    verdict_cnt = max(1, _counters["verdicts_total"])
    by_agent: dict[str, list[int]] = defaultdict(list)
    for s in all_steps:
        by_agent[s["agent"]].append(int(s.get("latency_ms", 0)))
    avg_latency = {a: round(sum(vals) / len(vals), 1) for a, vals in by_agent.items()}
    total_steps = max(1, _counters["total_steps"])
    return {
        "verdicts_total": _counters["verdicts_total"],
        "cost_per_verdict_usd": round(total_cost / verdict_cnt, 6),
        "cache_hit_rate": round(_counters["cache_hits"] / total_steps, 4),
        "fallbacks": _counters["fallbacks"],
        "approvals": _counters["approvals"],
        "blocked_injections": _counters["blocked_injections"],
        "avg_latency_ms_by_agent": avg_latency,
        "verdict_distribution": dict(Counter(v["verdict"] for v in _verdict_history)),
    }


@app.get("/metrics", response_class=PlainTextResponse)
def metrics_prometheus() -> str:
    m = metrics_json()
    lines = [
        "# HELP idea_validator_verdicts_total Total verdicts produced",
        "# TYPE idea_validator_verdicts_total counter",
        f"idea_validator_verdicts_total {m['verdicts_total']}",
        f"idea_validator_cost_per_verdict_usd {m['cost_per_verdict_usd']}",
        f"idea_validator_cache_hit_rate {m['cache_hit_rate']}",
        f"idea_validator_fallbacks_total {m['fallbacks']}",
        f"idea_validator_approvals_total {m['approvals']}",
        f"idea_validator_blocked_injections_total {m['blocked_injections']}",
    ]
    return "\n".join(lines) + "\n"


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard() -> str:
    m = metrics_json()
    return rf"""<!DOCTYPE html>
<html><head><title>M13 AgenticOps Dashboard</title>
<style>body{{font-family:system-ui;margin:2rem;background:#0f172a;color:#e2e8f0}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem}}
.card{{background:#1e293b;padding:1rem;border-radius:8px;border:1px solid #334155}}</style></head>
<body><h1>M13 AgenticOps Dashboard</h1>
<div class="grid">
<div class="card"><h3>Verdicts Total</h3><p>{m['verdicts_total']}</p></div>
<div class="card"><h3>Cost / Verdict</h3><p>\${m['cost_per_verdict_usd']}</p></div>
<div class="card"><h3>Cache Hit Rate</h3><p>{m['cache_hit_rate'] * 100:.1f}%</p></div>
<div class="card"><h3>Model Fallbacks</h3><p>{m['fallbacks']}</p></div>
<div class="card"><h3>Budget Approvals</h3><p>{m['approvals']}</p></div>
<div class="card"><h3>Blocked Injections</h3><p>{m['blocked_injections']}</p></div>
</div></body></html>"""
