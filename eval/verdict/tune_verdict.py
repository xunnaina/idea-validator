"""Run M11 Verdict Engine on labelled_ideas.json and produce a confusion matrix."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "verdict"))

from src.engine import decide

WEIGHTS = {
    "startup": {"demand_pain": 25, "competition": 20, "differentiation": 20, "feasibility": 15, "risk": 15, "learning": 5},
    "portfolio": {"demand_pain": 15, "competition": 15, "differentiation": 15, "feasibility": 25, "risk": 10, "learning": 20},
    "course_project": {"demand_pain": 10, "competition": 10, "differentiation": 15, "feasibility": 35, "risk": 10, "learning": 20},
}


def evaluate_labelled(cfg: dict[str, float] | None = None) -> dict[str, object]:
    items = json.loads((Path(__file__).parent / "labelled_ideas.json").read_text(encoding="utf-8"))
    matrix: Counter[tuple[str, str]] = Counter()
    matches = 0
    false_go_on_nogo = 0

    for item in items:
        r = decide(
            scores=item["scores"],
            weights=WEIGHTS[item["goal"]],
            dim_confidences=item["dim_confidences"],
            n_sources=item["n_sources"],
            n_platforms=item["n_platforms"],
            hours_gap=item["hours_gap"],
            risk_blocker=item["risk_blocker"],
            duplicate_of=item["duplicate_of"],
            cfg=cfg,
        )
        human = item["human_verdict"]
        matrix[(human, r.verdict)] += 1
        if r.verdict == human:
            matches += 1
        if human == "NO-GO" and r.verdict == "GO":
            false_go_on_nogo += 1

    return {
        "total": len(items),
        "accuracy": round(matches / len(items), 4),
        "false_go_on_nogo": false_go_on_nogo,
        "confusion_matrix": {f"{k[0]}->{k[1]}": v for k, v in matrix.items()},
    }


if __name__ == "__main__":
    print(json.dumps(evaluate_labelled(), indent=2))
