"""M11 Verdict Engine: deterministic, no LLM. Same input -> same output."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

DIMS = [
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
]

DEFAULT_CFG: dict[str, float] = {
    "T_go": float(os.getenv("T_GO", "70.0")),
    "T_no": float(os.getenv("T_NO", "50.0")),
    "floor": float(os.getenv("FLOOR", "1.5")),
    "min_confidence": float(os.getenv("MIN_CONFIDENCE", "0.5")),
}

ENGINE_VERSION = "m11@v1"


def weighted_score(scores: dict[str, float], weights: dict[str, float]) -> float:
    """Sum of weight x score (weights add to 100, scores 0-5), scaled to 0-100."""
    return round(sum(weights[d] * scores[d] for d in DIMS) / 5.0, 2)


def confidence(dim_confidences: list[float], n_sources: int) -> float:
    """Compute overall confidence from mean dimension confidence and source count."""
    mean = sum(dim_confidences) / len(dim_confidences)
    return round(0.7 * mean + 0.3 * min(1.0, n_sources / 5.0), 4)


@dataclass
class GateStatus:
    evidence: str = "pass"
    feasibility: str = "pass"
    risk: str = "pass"
    duplicate: str = "pass"

    def to_dict(self) -> dict[str, str]:
        return {
            "evidence": self.evidence,
            "feasibility": self.feasibility,
            "risk": self.risk,
            "duplicate": self.duplicate,
        }


@dataclass
class SensitivityReport:
    runs: int
    flipped: int
    stability: str
    flips: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "runs": self.runs,
            "flipped": self.flipped,
            "flips": self.flips,
        }


@dataclass
class Result:
    verdict: str
    score: float | None
    confidence: float
    reason: str
    weakest_dimension: str | None = None
    stability: str = "STABLE"
    gates: dict[str, str] = field(default_factory=dict)
    sensitivity: dict[str, Any] = field(default_factory=dict)
    what_would_make_go: list[dict[str, Any]] = field(default_factory=list)
    thresholds: dict[str, float] = field(default_factory=dict)
    weights: dict[str, float] = field(default_factory=dict)
    versions: dict[str, str] = field(default_factory=dict)


def _core_verdict(
    scores: dict[str, float],
    weights: dict[str, float],
    conf: float,
    n_sources: int,
    n_platforms: int,
    hours_gap: float,
    risk_blocker: str | None,
    duplicate_of: str | None,
    cfg: dict[str, float],
) -> tuple[str, float | None, str, str | None, GateStatus]:
    gates = GateStatus()
    if n_sources < 3 or n_platforms < 2:
        gates.evidence = "fail"
        return (
            "INSUFFICIENT_EVIDENCE",
            None,
            conf_msg("Evidence gate: need 3+ sources on 2+ platforms"),
            None,
            gates,
        )
    if hours_gap > 0:
        gates.feasibility = "fail"
        return (
            "NO-GO",
            None,
            f"Feasibility gate: short by {hours_gap} hours",
            "feasibility",
            gates,
        )
    if risk_blocker:
        gates.risk = "fail"
        return ("NO-GO", None, f"Risk gate: {risk_blocker}", "risk", gates)
    if duplicate_of and scores["differentiation"] < 3:
        gates.duplicate = "fail"
        return (
            "NO-GO",
            None,
            f"Duplicate gate: {duplicate_of}",
            "differentiation",
            gates,
        )

    score = weighted_score(scores, weights)
    if conf < cfg["min_confidence"]:
        return ("INSUFFICIENT_EVIDENCE", score, "Confidence too low", None, gates)

    first_five = DIMS[:5]
    weakest = min(first_five, key=lambda d: scores[d])
    if score >= cfg["T_go"] and all(scores[d] >= cfg["floor"] for d in first_five):
        return ("GO", score, "Score above T_go, no floor breached", weakest, gates)
    if score >= cfg["T_no"] or score >= cfg["T_go"]:
        reason = (
            f"Floor breached on {weakest}"
            if score >= cfg["T_go"]
            else "Score between T_no and T_go"
        )
        return ("PIVOT", score, reason, weakest, gates)
    return ("NO-GO", score, "Score below T_no", weakest, gates)


def conf_msg(msg: str) -> str:
    return msg


def _perturb_weights(
    weights: dict[str, float], target_dim: str, factor: float
) -> dict[str, float]:
    """Move target_dim weight by factor (+0.2 or -0.2), sharing delta proportionally."""
    orig_w = weights[target_dim]
    new_w = orig_w * (1.0 + factor)
    delta = orig_w - new_w
    other_sum = sum(weights[d] for d in DIMS if d != target_dim)
    if other_sum <= 0:
        return dict(weights)
    perturbed: dict[str, float] = {}
    for d in DIMS:
        if d == target_dim:
            perturbed[d] = new_w
        else:
            perturbed[d] = weights[d] + delta * (weights[d] / other_sum)
    return perturbed


def run_sensitivity(
    scores: dict[str, float],
    weights: dict[str, float],
    dim_confidences: list[float],
    base_verdict: str,
    n_sources: int,
    n_platforms: int,
    hours_gap: float,
    risk_blocker: str | None,
    duplicate_of: str | None,
    cfg: dict[str, float],
) -> SensitivityReport:
    """Recompute verdict under +/-20% weight shifts and +/-1 on least confident score."""
    if base_verdict == "INSUFFICIENT_EVIDENCE" or hours_gap > 0 or risk_blocker:
        return SensitivityReport(runs=0, flipped=0, stability="STABLE", flips=[])

    conf = confidence(dim_confidences, n_sources)
    flips: list[dict[str, Any]] = []
    runs = 0

    for dim in DIMS:
        for factor in (-0.2, 0.2):
            runs += 1
            pw = _perturb_weights(weights, dim, factor)
            v, sc, _, _, _ = _core_verdict(
                scores, pw, conf, n_sources, n_platforms,
                hours_gap, risk_blocker, duplicate_of, cfg,
            )
            if v != base_verdict:
                flips.append({
                    "change": f"{dim} weight {int(factor * 100):+d}%",
                    "new_score": sc,
                    "new_verdict": v,
                })

    least_conf_idx = min(range(len(DIMS)), key=lambda i: dim_confidences[i])
    least_conf_dim = DIMS[least_conf_idx]
    for delta in (-1.0, 1.0):
        runs += 1
        ps = dict(scores)
        ps[least_conf_dim] = max(0.0, min(5.0, ps[least_conf_dim] + delta))
        v, sc, _, _, _ = _core_verdict(
            ps, weights, conf, n_sources, n_platforms,
            hours_gap, risk_blocker, duplicate_of, cfg,
        )
        if v != base_verdict:
            flips.append({
                "change": f"{least_conf_dim} score {delta:+.1f}",
                "new_score": sc,
                "new_verdict": v,
            })

    stability = "BORDERLINE" if flips else "STABLE"
    return SensitivityReport(runs=runs, flipped=len(flips), stability=stability, flips=flips)


def find_what_would_make_go(
    scores: dict[str, float],
    weights: dict[str, float],
    dim_confidences: list[float],
    n_sources: int,
    n_platforms: int,
    hours_gap: float,
    risk_blocker: str | None,
    duplicate_of: str | None,
    cfg: dict[str, float],
) -> list[dict[str, Any]]:
    """Find smallest concrete changes that yield a GO (preferring stable GO)."""
    suggestions: list[dict[str, Any]] = []
    conf = confidence(dim_confidences, n_sources)

    if n_sources < 3 or n_platforms < 2:
        suggestions.append({
            "change": "Gather at least 3 independent sources across 2+ platforms",
            "dimension": "evidence",
            "new_score": None,
            "new_verdict": "RE-EVALUATE",
        })
        return suggestions

    if hours_gap > 0:
        suggestions.append({
            "change": f"Reduce scope or add {hours_gap:.0f} hours to close feasibility gap",
            "dimension": "feasibility",
            "delta_hours": -hours_gap,
            "new_score": None,
            "new_verdict": "RE-EVALUATE",
        })
        return suggestions

    if risk_blocker:
        suggestions.append({
            "change": f"Mitigate risk blocker: {risk_blocker}",
            "dimension": "risk",
            "new_score": None,
            "new_verdict": "RE-EVALUATE",
        })
        return suggestions

    # Try raising individual dimensions by 0.5, 1.0, 1.5, 2.0
    candidates: list[tuple[float, str, float, float, str]] = []
    for dim in DIMS:
        for step in (0.5, 1.0, 1.5, 2.0):
            new_val = min(5.0, scores[dim] + step)
            if new_val <= scores[dim]:
                continue
            trial = {**scores, dim: new_val}
            v, sc, _, _, _ = _core_verdict(
                trial, weights, conf, n_sources, n_platforms,
                0.0, None, duplicate_of, cfg,
            )
            if v == "GO" and sc is not None:
                sens = run_sensitivity(
                    trial, weights, dim_confidences, v, n_sources, n_platforms,
                    0.0, None, duplicate_of, cfg,
                )
                stability_rank = 0 if sens.stability == "STABLE" else 1
                candidates.append((step + stability_rank * 0.25, dim, new_val, sc, sens.stability))
                break

    candidates.sort(key=lambda item: item[0])
    for _, dim, new_val, sc, stab in candidates[:3]:
        suggestions.append({
            "change": f"Raise {dim} from {scores[dim]:.1f} to {new_val:.1f}",
            "dimension": dim,
            "new_dim_score": new_val,
            "new_score": sc,
            "new_verdict": "GO",
            "stability": stab,
        })
    return suggestions


def decide(
    scores: dict[str, float],
    weights: dict[str, float],
    dim_confidences: list[float],
    n_sources: int,
    n_platforms: int,
    hours_gap: float = 0.0,
    risk_blocker: str | None = None,
    duplicate_of: str | None = None,
    cfg: dict[str, float] | None = None,
    rubric_version: str = "r1",
    weights_version: str = "w1",
) -> Result:
    """Compute deterministic verdict, sensitivity, and what-would-make-GO."""
    c = {**DEFAULT_CFG, **(cfg or {})}
    conf = confidence(dim_confidences, n_sources)
    verdict, score, reason, weakest, gates = _core_verdict(
        scores, weights, conf, n_sources, n_platforms,
        hours_gap, risk_blocker, duplicate_of, c,
    )
    sens = run_sensitivity(
        scores, weights, dim_confidences, verdict, n_sources, n_platforms,
        hours_gap, risk_blocker, duplicate_of, c,
    )
    whatif: list[dict[str, Any]] = []
    if verdict != "GO" or sens.stability == "BORDERLINE":
        whatif = find_what_would_make_go(
            scores, weights, dim_confidences, n_sources, n_platforms,
            hours_gap, risk_blocker, duplicate_of, c,
        )

    return Result(
        verdict=verdict,
        score=score,
        confidence=conf,
        reason=reason,
        weakest_dimension=weakest,
        stability=sens.stability,
        gates=gates.to_dict(),
        sensitivity=sens.to_dict(),
        what_would_make_go=whatif,
        thresholds={
            "T_go": c["T_go"],
            "T_no": c["T_no"],
            "floor": c["floor"],
            "min_confidence": c["min_confidence"],
        },
        weights=dict(weights),
        versions={
            "engine": ENGINE_VERSION,
            "rubrics": rubric_version,
            "profile_weights": weights_version,
        },
    )
