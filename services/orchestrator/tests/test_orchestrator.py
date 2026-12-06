"""Tests for M3 Orchestrator state machine."""
from fastapi.testclient import TestClient
from src.main import app


def test_validate_clarify_and_budget_approval_flows():
    client = TestClient(app)
    # 1. Vague summary triggers WAITING_ANSWER
    r1 = client.post("/validate", json={"idea_title": "App", "idea_summary": "short"}).json()
    assert r1["status"] == "WAITING_ANSWER"
    rid = r1["run_id"]

    # Answering resumes and completes
    r2 = client.post(f"/runs/{rid}/answer", json={"answer": "A CLI tool for students to validate capstone ideas."}).json()
    assert r2["status"] == "COMPLETED"
    assert "verdict" in r2["result"]

    # 2. Deep search triggers WAITING_APPROVAL
    r3 = client.post(
        "/validate",
        json={"idea_title": "TestIdea", "idea_summary": "Full summary here for students", "deep_search": True},
    ).json()
    assert r3["status"] == "WAITING_APPROVAL"
    r4 = client.post(f"/runs/{r3['run_id']}/approve", json={"approved": False}).json()
    assert r4["status"] == "COMPLETED"
