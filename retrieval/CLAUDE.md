# retrieval/

Owns the entire query path from a classified query to a ranked, assembled list of context chunks ready for generation. This is the most security-critical module in the system.

## Responsibility

Run the retrieval pipeline in strict order. Return RankedChunk list with source citations to api/routes/ask.py. Never write to any database. Never call the generation LLM.

## Dependencies

```
Receives from:   api/routes/ask.py → query string + permitted_source_scopes (resolved by caller) + conversation history
                 Postgres (via storage/) → user's permitted_source_scopes (RBAC gate, resolved by ask.py via rbac.py)
                 Qdrant (via storage/) → vector search results
                 Neo4j (via storage/) → graph expansion neighbors
Produces for:    api/routes/ask.py → list of RankedChunk with citations
Shared contract: entity normalisation function from shared/normalize.py —
                 import it, never reimplement it. Divergence silently breaks event queries.
                 DEGREE_CAP from shared/constants.py — single source of truth.
Must not import: ingestion/, worker/, setup/
```

## Files

```
classifier.py       ← rule-based first pass, Gemini Flash second pass
rbac.py             ← Postgres-driven, source_scope IN filter. RUNS FIRST before any Qdrant query.
                       Provides get_permitted_scopes(user_id) and make_scope_filter(scopes).
hybrid_search.py    ← BM25 + dense vector parallel search, RRF merge (k=10)
graph_expander.py   ← Neo4j expansion, degree-capped, permission-filtered
reranker.py         ← local cross-encoder, top-k capped at 10. Cross-encoder score only (no RRF weight).
context_assembler.py ← groups by source_doc_id, orders by chunk_index. Uses get_chunk_score() with None-safe fallback.
pipeline.py         ← orchestrator: classifier → rbac.make_scope_filter → hybrid → graph → rerank → assemble
```

## Pipeline Order — Security-Critical, Never Change

```
1. classifier.py       — determine query type (event / factual / general)
2. rbac.py             — make_scope_filter(permitted_scopes) → Qdrant Filter (scopes resolved by ask.py)
3. hybrid_search.py    — BM25 + semantic with permission filter applied
4. graph_expander.py   — expand via Neo4j, filter by permitted_source_scopes
5. reranker.py         — cross-encoder scoring, top-k selection
6. context_assembler.py — group and order for LLM consumption
```

RBAC gate (step 2) runs before any Qdrant query. This is a security requirement, not a preference. If RBAC runs after search, the LLM receives data the user isn't permitted to see. The rbac.py module provides `get_permitted_scopes(user_id)` (called by ask.py) and `make_scope_filter(permitted_scopes)` (called by pipeline.py). Empty scopes → impossible match returning zero results.

**Note:** pipeline.py orchestrates these steps but does not change their order. It receives `permitted_scopes` (resolved scopes) from the caller (`api/routes/ask.py`), which calls `rbac.get_permitted_scopes()` before invoking the pipeline. This keeps RBAC testable in isolation.

## Graph Traversal Hop Limits

Non-event queries: 1 hop maximum. Prevents graph from pulling unrelated documents through indirect connections on broad conceptual queries.

Event queries: 1-2 hops. Event reconstruction is the only case that justifies deeper traversal.

Degree cap: 50 edges per hop in every Cypher query. Prevents supernode OOM on high-volume channels. Uses `LIMIT {DEGREE_CAP}` (plain global limit, equivalent to per-node for single-root queries). See storage/neo4j_client.py for the pattern.

## Graceful Degradation

If graph_expander.py returns zero neighbors, continue — do not treat as an error. Fall through to reranker with hybrid search results only. This happens legitimately during the eventually-consistent window between chunk embedding (immediate) and Pass 2 edge creation (up to 30 min).

## Reranker Scoring

Final score = cross-encoder min-max normalized score only. RRF hybrid_score is not mixed in (it was ~0.03 magnitude, contributing dead weight). When all candidates have identical cross-encoder logits (score_range=0), falls back to vec_score for all chunks. Model load failure does not set `_loaded=True`, allowing retry on next call.

## Approved External API Call

Gemini Flash in classifier.py for the second-pass query classification. This is the only approved external API call in this module. It is documented in SPEC.md. Do not add others.

## Entity Normalisation Invariant

classifier.py extracts entities from the query for event reconstruction. It must use the identical normalisation function from shared/normalize.py — the same function used by ingestion/entity_extractor.py. Import from shared/ — do not reimplement. Any divergence causes silent Event node lookup failure.

## What This Module Does NOT Do

Does not write to any database — read only.
Does not call the generation LLM — that is api/routes/ask.py.
Does not ingest data — that is ingestion/.
Does not create Event nodes — that is events/detector.py.
