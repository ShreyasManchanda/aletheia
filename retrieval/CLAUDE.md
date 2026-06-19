# retrieval/

Owns the entire query path from a classified query to a ranked, assembled list of context chunks ready for generation. This is the most security-critical module in the system.

## Responsibility

Run the retrieval pipeline in strict order. Return RankedChunk list with source citations to api/routes/ask.py. Never write to any database. Never call the generation LLM.

## Dependencies

```
Receives from:   api/routes/ask.py → query string + user_id + conversation history
                 Postgres (via storage/) → user's permitted_source_scopes (RBAC gate)
                 Qdrant (via storage/) → vector search results
                 Neo4j (via storage/) → graph expansion neighbors
Produces for:    api/routes/ask.py → list of RankedChunk with citations
Shared contract: entity normalisation function from shared/normalize.py —
                 import it, never reimplement it. Divergence silently breaks event queries.
Must not import: ingestion/, worker/, setup/
```

## Files

```
classifier.py       ← rule-based first pass, Gemini Flash second pass
rbac.py             ← fetches permitted_source_scopes from Postgres, builds Qdrant filter
hybrid_search.py    ← BM25 + dense vector parallel search, RRF merge
graph_traversal.py  ← Neo4j expansion, degree-capped, permission-filtered
reranker.py         ← local cross-encoder, top-k capped at 10
context_assembler.py ← groups by source_doc_id, orders by chunk_index
```

## Pipeline Order — Security-Critical, Never Change

```
1. classifier.py       — determine query type (event / factual / general)
2. rbac.py             — fetch permitted_source_scopes from Postgres → Qdrant filter
3. hybrid_search.py    — BM25 + semantic with permission filter applied
4. graph_traversal.py  — expand via Neo4j, filter by permitted_source_scopes
5. reranker.py         — cross-encoder scoring, top-k selection
6. context_assembler.py — group and order for LLM consumption
```

RBAC gate (step 2) runs before any Qdrant query. This is a security requirement, not a preference. If RBAC runs after search, the LLM receives data the user isn't permitted to see.

## Graph Traversal Hop Limits

Non-event queries: 1 hop maximum. Prevents graph from pulling unrelated documents through indirect connections on broad conceptual queries.

Event queries: 1-2 hops. Event reconstruction is the only case that justifies deeper traversal.

Degree cap: 50 edges per hop in every Cypher query. Prevents supernode OOM on high-volume channels. See storage/neo4j_client.py for the pattern.

## Graceful Degradation

If graph_traversal.py returns zero neighbors, continue — do not treat as an error. Fall through to reranker with hybrid search results only. This happens legitimately during the eventually-consistent window between chunk embedding (immediate) and Pass 2 edge creation (up to 30 min).

## Approved External API Call

Gemini Flash in classifier.py for the second-pass query classification. This is the only approved external API call in this module. It is documented in SPEC.md. Do not add others.

## Entity Normalisation Invariant

classifier.py extracts entities from the query for event reconstruction. It must use the identical normalisation function from shared/normalize.py — the same function used by ingestion/entity_extractor.py. Import from shared/ — do not reimplement. Any divergence causes silent Event node lookup failure.

## What This Module Does NOT Do

Does not write to any database — read only.
Does not call the generation LLM — that is api/routes/ask.py.
Does not ingest data — that is ingestion/.
Does not create Event nodes — that is events/detector.py.
