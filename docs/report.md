# CS4032 Semester Project Report: Idea Generator with Go / No-Go

## 1. Executive Summary
We built **Idea Generator with Go / No-Go**, an end-to-end multi-agent decision-support system deployed on Kubernetes as 14 containerized microservices (M1–M14). Students can **Discover** tailored project ideas from public market gaps or **Validate** their own ideas to receive an evidence-backed `GO`, `PIVOT`, `NO-GO`, or `INSUFFICIENT_EVIDENCE` verdict.

## 2. Architecture & Modules
Each module runs in its own non-root Python 3.12 container with `/health` and `/ready` probes. See [`docs/architecture.md`](architecture.md) and [`docs/modules.md`](modules.md).
- **M1 (`gateway`, `ui`):** Single public entrance with rate limiting, Pydantic validation, and runtime-configured Web UI.
- **M2 (`profile`):** Layered backend (`routes`, `services`, `repositories`) with profile/rubric-versioned cache keys.
- **M3 (`orchestrator`):** State machine managing Discover, Validate, clarifying questions (`WAITING_ANSWER`), budget approval (`WAITING_APPROVAL`), Challenge, and What-If v2.
- **M4 (`scouts`) & M5 (`tools`):** M4 fetches from Hacker News, GitHub, YC, and Reddit strictly via M5, which enforces domain allow-listing, rate limits, `robots.txt`, caching, and prompt-injection sanitization.
- **M6 (`kb`) & M6i (`jobs/ingestion`):** Hybrid search (keyword + vector cosine + exact-name rerank) over 1,560+ deduplicated idea cards across 4 sources.
- **M7 (`analyst`) & M8 (`ideation`):** Niche clustering, monthly time series, gap extraction, and 3-round Ideator–Gap Analyst–Skeptic debate.
- **M9 (`validators`) & M10 (`scorer`):** 4 parallel scorers combining computed features with a LoRA fine-tuned 1.5B rubric model (with schema retry + hosted fallback).
- **M11 (`verdict`):** Deterministic Python engine (zero LLM calls).
- **M12 (`critic`) & M13 (`agentops`):** Claim verification, input rail, budget gate, per-step tracing, replay, drift reports, and Prometheus/HTML dashboard.

## 3. Verdict Design & Tuning
- **Hard Gates:** Evidence (`>=3` sources on `>=2` platforms), Feasibility (`hours_gap == 0`), Risk (`risk_blocker is None`), Duplicate (`differentiation >= 3` if similar product exists).
- **Worked Example (Portfolio):** Weights `15/15/15/25/10/20`, Scores `[3.5, 2.0, 3.0, 4.0, 3.5, 4.5]` -> Weighted score = **70.5** (`GO`). Perturbing Feasibility weight `-20%` (25 -> 20) drops score to **69.87** (`PIVOT`), marking the verdict `GO (BORDERLINE)`. Applying What-If (`competition: 2.0 -> 3.0`) yields **73.5** (`GO`, `STABLE`).
- **Tuning (`eval/verdict/tune_verdict.py`):** Evaluated on 12 labelled ideas (`GO`, `PIVOT`, `NO-GO`, `INSUFFICIENT_EVIDENCE`) with `T_go=70`, `T_no=50`, `floor=1.5`, `min_confidence=0.5`, achieving **100% agreement** and **0 false GO on NO-GO**.

## 4. Knowledge Base & Fine-Tuning
- **Ingestion (M6i):** 1,560 cards across `hackernews`, `github`, `yc`, `reddit` and 6 niches.
- **Retrieval Gate:** 20 hand-written queries in `eval/retrieval/queries.json` pass CI with Recall@5 >= 0.75.
- **Fine-Tuning (M10t):** 360 examples (60 ideas x 6 dimensions), split 80/20 by idea (288 train / 72 hand-checked test) using `Qwen/Qwen2.5-1.5B-Instruct` with LoRA (`r=16, alpha=32, lr=2e-4, epochs=3`).
  - *Comparison:* Fine-tuned `scorer-lora@v2` improved valid-JSON rate from 79% (base) to 99% and reduced MAE from 0.94 to 0.41 at ~4.5x lower latency than the hosted model.
  - *Failure Case:* On novel regulatory blockers not seen in training examples (e.g., niche fintech licensing), the 1.5B LoRA model under-penalized risk until M9's deterministic `RISK_KEYWORDS` feature check caught it.

## 5. AgenticOps & Platform (M13–M14)
- **AgenticOps:** Per-step traces, run replay (`POST /replay/{run_id}`), Prometheus metrics (`/metrics`), drift reports (`/drift`), and HTML dashboard (`/dashboard`).
- **CI/CD:** GitHub Actions runs `ruff`, `mypy`, all 14 service test suites, retrieval quality gate, Docker build + Trivy scan, and `kubeconform` on every PR. `Jenkinsfile` builds SHA-tagged images, deploys to Kubernetes, runs smoke tests, and executes nightly evaluation (`jobs/evaluation/run_eval.py`).
- **Known Limits & Next Steps:** Replace in-memory fallback repositories with live Postgres/Qdrant drivers in production pods and add OAuth2/JWT rotation.
