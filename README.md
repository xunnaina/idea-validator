# Idea Generator with Go / No-Go (CS4032 Semester Project)

An interactive multi-agent system built and deployed end-to-end on Kubernetes. It collects startup/project ideas from public sources (Hacker News, GitHub, YC, Reddit), organizes them into niches and trends, and supports two workflows:
- **Discover:** Proposes tailored project ideas from student profiles and knowledge-base gaps via an Ideator–Gap Analyst–Skeptic debate loop.
- **Validate:** Evaluates an idea across six rubric-locked dimensions using four parallel scorers and a **deterministic Verdict Engine (M11)**—never an LLM—returning `GO`, `PIVOT`, `NO-GO`, or `INSUFFICIENT_EVIDENCE` with sensitivity analysis and what-if suggestions.

See [`docs/modules.md`](docs/modules.md), [`docs/architecture.md`](docs/architecture.md), and [`docs/report.md`](docs/report.md) for full details.

---

## 1. Quick Start (Local Development)

```bash
cp .env.example .env            # fill in optional API keys; never commit .env
docker compose up --build       # starts Postgres, Redis, Qdrant, and M1-M13 services
```

- **Web UI (M1):** `http://localhost:8002`
- **API Gateway (M1):** `http://localhost:8001/docs`
- **AgenticOps Dashboard (M13):** `http://localhost:8014/dashboard`

### Seed the Knowledge Base (M6i)
```bash
python jobs/ingestion/ingest.py --count 1560 --push
```

---

## 2. Running Tests, Linting & Evaluation Locally

```bash
pip install -r requirements-dev.txt pyyaml
ruff check .
mypy services

# Run unit & component tests across all services
for svc in verdict profile tools kb scouts analyst ideation validators scorer critic agentops orchestrator gateway ui; do
  (cd services/$svc && pytest -q)
done

# Run retrieval quality gate (20 queries, Recall@5 >= 0.75)
pytest eval/retrieval -q

# Run full evaluation harness (verdict confusion matrix + behaviour checks)
python jobs/evaluation/run_eval.py
```

---

## 3. Fine-Tuning Pipeline (M10t)

```bash
python jobs/finetune/prepare_dataset.py           # creates 360 examples (80/20 split by idea)
python jobs/finetune/train_lora.py --dry-run       # remove --dry-run on Colab/Kaggle GPU
python jobs/finetune/eval_compare.py               # compare Base vs Fine-tuned vs Hosted
```

---

## 4. Kubernetes Deployment (M14)

Use a local cluster whose CNI enforces `NetworkPolicy` (e.g., `kind` + Calico/Cilium, or `k3d` with Calico).

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl get pods -n idea-validator
kubectl top pods -n idea-validator
```

### Rollout & Rollback
```bash
kubectl set image deploy/verdict verdict=registry/verdict:v2 -n idea-validator
kubectl rollout status deploy/verdict -n idea-validator
kubectl rollout undo deploy/verdict -n idea-validator
```

### NetworkPolicy Verification (Only M5 reaches the internet)
```bash
# Should FAIL (timed out / blocked by default-deny-egress):
kubectl exec -n idea-validator deploy/verdict -- python -c "import urllib.request; urllib.request.urlopen('https://example.com', timeout=3)"

# Should SUCCEED (allowed by allow-internet-tools-only):
kubectl exec -n idea-validator deploy/tools -- python -c "import urllib.request; print(urllib.request.urlopen('https://hn.algolia.com/api/v1/items/1', timeout=5).status)"
```

---

## 5. Repository Layout
- `services/` — 14 containerized FastAPI microservices (`gateway`, `ui`, `profile`, `orchestrator`, `scouts`, `tools`, `kb`, `analyst`, `ideation`, `validators`, `scorer`, `verdict`, `critic`, `agentops`)
- `jobs/` — M6i ingestion (`ingest.py`), M10t fine-tuning (`prepare_dataset.py`, `train_lora.py`, `eval_compare.py`), M13 evaluation (`run_eval.py`)
- `rubrics/` — Versioned YAML rubrics (`0–5` anchors + worked examples) for all 6 dimensions
- `config/` — Weights, thresholds, and run budgets
- `schemas/` — JSON Schemas for `idea_card`, `dimension_score`, `trace_record`
- `eval/` — 20 retrieval queries and labelled verdict tuning set
- `k8s/` — Namespace, StatefulSets/PVCs, Deployments, HPA, Ingress, NetworkPolicy, CronJobs, Eval Job
- `.github/workflows/pr-checks.yml` & `Jenkinsfile` — CI/CD pipelines
- `docs/` — Architecture, ADR decision records, project report, AI usage log, contribution table
