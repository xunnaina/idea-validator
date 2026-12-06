"""Tests for M13 AgenticOps."""
from fastapi.testclient import TestClient
from src.main import app


def test_trace_replay_and_metrics():
    client = TestClient(app)
    r = client.post(
        "/trace",
        json={
            "run_id": "run_test_1",
            "step_id": 1,
            "agent": "kb_search",
            "kind": "tool_call",
            "tool": "search_kb",
            "cost_usd": 0.001,
            "latency_ms": 120,
            "cache_hit": True,
        },
    )
    assert r.status_code == 200
    tr = client.get("/runs/run_test_1/trace").json()
    assert tr["step_count"] == 1
    assert tr["total_cost_usd"] == 0.001

    rep = client.post("/replay/run_test_1").json()
    assert rep["replayed_steps"] == 1
    assert "idea_validator_verdicts_total" in client.get("/metrics").text
