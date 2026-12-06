# ADR-0001: Use Hybrid Search with Reranking for M6 Knowledge Base

- **Status:** Accepted
- **Context:** Vector search alone missed exact product and library names (e.g., `k8s-policy-gen`, `slide-to-anki`) in our 20-query retrieval benchmark, while pure keyword search missed paraphrased problem descriptions.
- **Options:**
  1. Vector-only cosine similarity
  2. Keyword-only (TF/BM25)
  3. Hybrid (keyword overlap + vector cosine) with exact-match reranking
- **Decision:** Hybrid search with exact-name reranking (`0.45 * keyword + 0.45 * vector + 0.35 * exact_boost`).
- **Why:** Recall@5 on the 20 hand-written queries in `eval/retrieval/queries.json` meets and exceeds the `0.75` CI gate while keeping chunk-to-card citations (`{card_id}#c{idx}`) intact.
- **Cost:** Slightly higher per-query compute (~15–80 ms depending on index size) and maintaining both inverted token counts and vector embeddings.
- **AI Use:** Initial search skeleton drafted with AI; scoring weights, exact-name boost, and 20-query evaluation set verified and tuned by the team.
