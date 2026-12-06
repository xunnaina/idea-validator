"""Retrieval quality gate: fails CI if Recall@5 drops below 0.75 on 20 queries."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "kb"))
sys.path.insert(0, str(ROOT / "jobs" / "ingestion"))

from ingest import build_snapshot_cards
from src.search import chunk_card, embed_text, hybrid_search

BASELINE_RECALL_AT_5 = 0.75


def test_retrieval_recall_at_5_above_baseline():
    cards = build_snapshot_cards(40)
    chunks = []
    for c in cards:
        for ch in chunk_card(c):
            ch["_vec"] = embed_text(ch["quote"])
            chunks.append(ch)

    queries = json.loads((Path(__file__).parent / "queries.json").read_text(encoding="utf-8"))
    assert len(queries) >= 20

    hits = 0
    for q in queries:
        res = hybrid_search(q["query"], chunks, top_k=5)
        if any(q["expected_name"] in r["quote"] for r in res):
            hits += 1

    recall_at_5 = hits / len(queries)
    assert recall_at_5 >= BASELINE_RECALL_AT_5, f"Recall@5={recall_at_5:.2f} < {BASELINE_RECALL_AT_5}"
