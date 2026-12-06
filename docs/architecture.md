# System Architecture

## 1. High-Level Design
Every module (M1–M14) runs in its own container with `/health` and `/ready` probes and communicates over JSON/HTTP inside the `idea-validator` Kubernetes namespace.

```
User (Browser)
   │
   ▼
[M1 Web UI] ──► [M1 API Gateway] ──► [M2 Profile, Session & Cache (Postgres + Redis)]
                       │
                       ▼
                [M3 Orchestrator] ──► [M13 AgenticOps (Traces, Metrics, Drift)]
                  ├──► [M12 Critic & Guardrails] (input rail, claim check, budget gate)
                  ├──► [M6 Knowledge Base (RAG)] ◄── [M6i Ingestion] ◄── [M4 Scouts] ◄── [M5 Tool Layer] ──► Internet
                  ├──► [M7 Niche & Trend Analyst]
                  ├──► [M8 Idea Generator (Ideator, Gap Analyst, Skeptic)]
                  ├──► [M9 Validation Agents (4 parallel)] ──► [M10 Scoring Model (LoRA + fallback)]
                  └──► [M11 Verdict Engine (Deterministic, No LLM)]
```

## 2. Workflows

### Discover Workflow
1. Student submits profile and desired niche (`POST /discover`).
2. **M7 Analyst** clusters KB cards into niches, computes monthly time series, and extracts gap complaints.
3. **M8 Ideation** runs up to 3 debate rounds:
   - *Ideator* proposes ideas tailored to student skills and goal.
   - *Gap Analyst* attaches gap `evidence_id`s from M6.
   - *Skeptic* challenges weak ideas; **M12 Critic** drops ideas defeated by evidence or lacking citations.
4. Surviving ideas pass through the **Validate** pipeline and return ranked verdict cards.

### Validate Workflow
1. Student submits an idea (`POST /validate`). If the summary is too vague, M3 pauses (`WAITING_ANSWER`) and asks a clarifying question. If deep search exceeds the `$0.50` run budget, M3 pauses (`WAITING_APPROVAL`).
2. **M12 Input Rail** checks for prompt injection.
3. **M6 KB** retrieves top evidence chunks (`{card_id}#c{idx}`) via hybrid search (keyword + vector cosine + exact-name reranking).
4. **M9 Validators** run 4 parallel scoring paths (calling **M10 Scorer**), combining computed features (`n_sources`, `n_platforms`, `hours_gap`, `risk_blocker`, `duplicate_of`) with rubric-guided scores.
5. **M11 Verdict Engine** evaluates hard gates first, computes weighted score and confidence, runs 14-run sensitivity analysis (`+/-20%` weight perturbations + `+/-1` on least confident score), and generates `what_would_make_go` suggestions.
6. Users can **Challenge** a claim (M8 Skeptic + M12 Critic) or apply a **What-If** change to produce `version 2`.
