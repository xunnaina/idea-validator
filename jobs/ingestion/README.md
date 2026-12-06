# M6i Ingestion Job

Generates or fetches >= 1,500 deduplicated idea cards across 4 sources (`hackernews`, `github`, `yc`, `reddit`) and ingests them into M6 Knowledge Base.

## Usage
```bash
# Generate local snapshot (1,560 cards)
python jobs/ingestion/ingest.py --count 1560

# Generate and push to running M6 KB + M13 AgenticOps drift report
KB_URL=http://localhost:8007 AGENTOPS_URL=http://localhost:8014 python jobs/ingestion/ingest.py --push
```
