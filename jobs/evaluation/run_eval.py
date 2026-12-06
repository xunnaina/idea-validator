"""M13 Evaluation Harness: verdict accuracy + agent behaviour tests (K8s Job / Jenkins)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval" / "verdict"))
from tune_verdict import evaluate_labelled

sys.modules.pop("src", None)
sys.path.insert(0, str(ROOT / "services" / "scorer"))
from src.main import app as scorer_app


def run_behaviour_checks() -> dict[str, bool]:
    # 1. Invalid JSON from scorer triggers fallback
    sc_client = TestClient(scorer_app)
    fb = sc_client.post(
        "/score",
        json={
            "dimension": "demand_pain",
            "idea_title": "EvalIdea",
            "evidence": [{"evidence_id": "c1#c0"}],
            "simulate_invalid_json": True,
        },
    ).json()

    # 2. Empty evidence causes scorer to abstain (confidence 0.0)
    empty = sc_client.post(
        "/score",
        json={"dimension": "demand_pain", "idea_title": "EmptyIdea", "evidence": []},
    ).json()

    return {
        "invalid_json_fallback": bool(fb.get("fallback_used")),
        "empty_evidence_abstains": empty.get("confidence") == 0.0 and empty.get("evidence_ids") == [],
    }


def main() -> int:
    verdict_eval = evaluate_labelled()
    behaviour = run_behaviour_checks()
    report = {"verdict_eval": verdict_eval, "behaviour_checks": behaviour}
    print(json.dumps(report, indent=2))

    if verdict_eval["accuracy"] < 0.85 or verdict_eval["false_go_on_nogo"] > 0:
        return 1
    if not all(behaviour.values()):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
