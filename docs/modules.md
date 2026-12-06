# Module map
| Module | Folder | Notes |
| --- | --- | --- |
| M1 Web UI + API Gateway | services/gateway, services/ui | only entrance |
| M2 Profile, Session, Cache | services/profile | Postgres + Redis |
| M3 Orchestrator | services/orchestrator | Discover/Validate state machines |
| M4 Scouts | services/scouts | via M5 only |
| M5 Tool Layer | services/tools | only internet exit |
| M6 Knowledge Base | services/kb | hybrid search + rerank |
| M6i Ingestion | jobs/ingestion | >= 1,500 cards, 3 sources |
| M7 Niche/Trend Analyst | services/analyst | |
| M8 Idea Generator | services/ideation | Ideator, Gap Analyst, Skeptic |
| M9 Validation agents | services/validators | 4 parallel scorers |
| M10 Scoring Model | services/scorer | + jobs/finetune (M10t) |
| M11 Verdict Engine | services/verdict | no LLM |
| M12 Critic and Guardrails | services/critic | |
| M13 AgenticOps | services/agentops | + jobs/evaluation |
| M14 Platform | .github, Jenkinsfile, k8s | |
