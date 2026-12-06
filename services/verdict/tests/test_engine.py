"""Unit tests for M11 Verdict Engine."""
from fastapi.testclient import TestClient
from src.engine import decide, weighted_score
from src.main import app

W = {"demand_pain": 15, "competition": 15, "differentiation": 15, "feasibility": 25, "risk": 10, "learning": 20}
S = {"demand_pain": 3.5, "competition": 2.0, "differentiation": 3.0, "feasibility": 4.0, "risk": 3.5, "learning": 4.5}


def test_worked_example_score():
    assert weighted_score(S, W) == 70.5


def test_worked_example_borderline_go_and_whatif():
    r = decide(S, W, [0.8] * 6, n_sources=5, n_platforms=2)
    assert r.verdict == "GO"
    assert r.stability == "BORDERLINE"
    assert r.sensitivity["runs"] == 14
    assert r.sensitivity["flipped"] >= 1
    assert any("competition" in item["change"] for item in r.what_would_make_go)


def test_stable_go():
    s = {**S, "competition": 3.0}
    r = decide(s, W, [0.9] * 6, n_sources=5, n_platforms=2)
    assert r.verdict == "GO"
    assert r.score == 73.5
    assert r.stability == "STABLE"


def test_evidence_gate():
    r = decide(S, W, [0.8] * 6, 2, 2)
    assert r.verdict == "INSUFFICIENT_EVIDENCE"
    assert r.gates["evidence"] == "fail"


def test_evidence_gate_single_platform():
    r = decide(S, W, [0.8] * 6, 5, 1)
    assert r.verdict == "INSUFFICIENT_EVIDENCE"
    assert r.gates["evidence"] == "fail"


def test_feasibility_gate():
    r = decide(S, W, [0.8] * 6, 5, 2, hours_gap=30)
    assert r.verdict == "NO-GO"
    assert r.gates["feasibility"] == "fail"
    assert "30" in r.reason


def test_risk_gate():
    r = decide(S, W, [0.8] * 6, 5, 2, risk_blocker="HIPAA compliance required")
    assert r.verdict == "NO-GO"
    assert r.gates["risk"] == "fail"
    assert "HIPAA" in r.reason


def test_duplicate_gate_blocked_when_low_diff():
    s = {**S, "differentiation": 2.5}
    r = decide(s, W, [0.8] * 6, 5, 2, duplicate_of="ExistingApp")
    assert r.verdict == "NO-GO"
    assert r.gates["duplicate"] == "fail"


def test_duplicate_gate_passes_when_high_diff():
    s = {**S, "differentiation": 3.5}
    r = decide(s, W, [0.8] * 6, 5, 2, duplicate_of="ExistingApp")
    assert r.gates["duplicate"] == "pass"


def test_floor_breach_is_pivot():
    s = {**S, "competition": 1.0}
    r = decide(s, W, [0.8] * 6, 5, 2)
    assert r.verdict == "PIVOT"
    assert r.weakest_dimension == "competition"


def test_learning_floor_does_not_breach():
    # Floor applies only to the first five dimensions; score >= 70 with learning=1.0 is GO
    s = {"demand_pain": 5.0, "competition": 4.0, "differentiation": 4.0, "feasibility": 5.0, "risk": 4.0, "learning": 1.0}
    r = decide(s, W, [0.9] * 6, 5, 2)
    assert r.verdict == "GO"


def test_low_confidence():
    r = decide(S, W, [0.1] * 6, 3, 2)
    assert r.verdict == "INSUFFICIENT_EVIDENCE"


def test_nogo_below_t_no():
    low = {"demand_pain": 1.5, "competition": 1.5, "differentiation": 2.0, "feasibility": 2.0, "risk": 2.0, "learning": 2.0}
    r = decide(low, W, [0.8] * 6, 5, 2)
    assert r.verdict == "NO-GO"
    assert r.score is not None and r.score < 50.0


def test_api_endpoints():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
    payload = {
        "idea_id": "idea_5",
        "version": 1,
        "run_id": "run_90",
        "scores": S,
        "weights": W,
        "dim_confidences": [0.8] * 6,
        "n_sources": 5,
        "n_platforms": 2,
    }
    resp = client.post("/verdict", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["verdict"] == "GO"
    assert data["stability"] == "BORDERLINE"

    whatif_resp = client.post("/whatif", json={**payload, "overrides": {"competition": 3.0}})
    assert whatif_resp.status_code == 200
    wdata = whatif_resp.json()
    assert wdata["version"] == 2
    assert wdata["stability"] == "STABLE"
