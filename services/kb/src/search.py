"""Hybrid search (keyword BM25-like + vector cosine) and reranking for M6 Knowledge Base."""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from typing import Any

TOKEN_RE = re.compile(r"[a-z0-9]+")
VECTOR_DIM = 128


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def embed_text(text: str) -> list[float]:
    """Deterministic lightweight hashed-BoW embedding (no external model required)."""
    vec = [0.0] * VECTOR_DIM
    tokens = tokenize(text)
    if not tokens:
        return vec
    for tok in tokens:
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        idx = h % VECTOR_DIM
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine_sim(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def chunk_card(card: dict[str, Any], max_words: int = 45) -> list[dict[str, Any]]:
    """Split card text into citable chunks while preserving card_id."""
    raw_text = f"{card.get('name', '')}. {card.get('summary', '')} {card.get('problem', '')} {card.get('text', '')}".strip()
    words = raw_text.split()
    if not words:
        return [{"evidence_id": f"{card['id']}#c0", "card_id": card["id"], "quote": card.get("summary", "")}]
    chunks: list[dict[str, Any]] = []
    for idx, start in enumerate(range(0, len(words), max_words)):
        quote = " ".join(words[start : start + max_words])
        chunks.append({
            "evidence_id": f"{card['id']}#c{idx}",
            "card_id": card["id"],
            "quote": quote,
            "source": card.get("source", "unknown"),
            "url": card.get("url", ""),
            "published_at": card.get("published_at", ""),
            "niche_tags": card.get("niche_tags", []),
            "name": card.get("name", ""),
        })
    return chunks


def hybrid_search(
    query: str,
    chunks: list[dict[str, Any]],
    top_k: int = 10,
    source_filter: str | None = None,
    niche_filter: str | None = None,
    published_after: str | None = None,
) -> list[dict[str, Any]]:
    """Combine keyword overlap, vector cosine similarity, and exact-name boost reranking."""
    q_tokens = tokenize(query)
    q_counts = Counter(q_tokens)
    q_vec = embed_text(query)
    q_lower = query.lower()

    scored: list[tuple[float, dict[str, Any]]] = []
    for ch in chunks:
        if source_filter and ch.get("source") != source_filter:
            continue
        if niche_filter and niche_filter not in ch.get("niche_tags", []):
            continue
        if published_after and ch.get("published_at", "") < published_after:
            continue

        c_tokens = tokenize(ch["quote"] + " " + ch.get("name", ""))
        c_counts = Counter(c_tokens)
        # Keyword score (TF overlap normalized)
        overlap = sum(min(q_counts[t], c_counts[t]) for t in q_counts)
        kw_score = overlap / max(1, len(q_tokens))

        # Vector score
        c_vec = ch.get("_vec") or embed_text(ch["quote"])
        vec_score = max(0.0, cosine_sim(q_vec, c_vec))

        # Rerank boost for exact product/phrase match
        name_lower = ch.get("name", "").lower()
        exact_boost = 0.35 if (name_lower and name_lower in q_lower) or (q_lower in ch["quote"].lower()) else 0.0

        combined = 0.45 * kw_score + 0.45 * vec_score + exact_boost
        if combined > 0.05:
            scored.append((combined, ch))

    scored.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, Any]] = []
    for score, ch in scored[:top_k]:
        results.append({
            "evidence_id": ch["evidence_id"],
            "card_id": ch["card_id"],
            "quote": ch["quote"],
            "source": ch["source"],
            "url": ch["url"],
            "published_at": ch.get("published_at", ""),
            "niche_tags": ch.get("niche_tags", []),
            "score": round(score, 4),
        })
    return results
