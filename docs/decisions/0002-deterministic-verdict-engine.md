# ADR-0002: Deterministic Verdict Engine (M11) Separate from LLM Scorers

- **Status:** Accepted
- **Context:** LLM judges exhibit score drift, struggle with strict arithmetic thresholds, and cannot guarantee identical outputs across runs when asked to output final `GO` / `NO-GO` decisions directly.
- **Options:**
  1. End-to-end LLM prompt that scores and outputs the final verdict
  2. LLM produces evidence-backed dimension scores; deterministic Python engine (M11) computes gates, weighted total, sensitivity, and verdict
- **Decision:** Option 2 — M11 Verdict Engine is pure Python with zero LLM calls, configured via Kubernetes ConfigMap (`T_go`, `T_no`, `floor`, `min_confidence`).
- **Why:** Guarantees 100% repeatability (`same input -> same output`), enables exhaustive unit testing of every hard gate and threshold edge, and supports deterministic 14-run sensitivity analysis and `what_would_make_go` search.
- **Cost:** Requires maintaining explicit JSON contracts (`dimension_score.schema.json`) between M9/M10 and M11.
- **AI Use:** Boilerplate FastAPI wrapper and unit test cases drafted with AI; gate ordering, sensitivity perturbation math, and worked example verification checked by the team.
