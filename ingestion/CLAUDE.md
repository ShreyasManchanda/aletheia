# ingestion/

Owns the full pipeline from raw MCP/webhook output to a stored, linked NormalizedChunk. This is the system's data production layer.

## Responsibility

Takes RawDocument objects from connectors and produces NormalizedChunk (19 fields, defined in normalizer.py). Runs entity extraction, chunking, Pass 1 linking, Neo4j node creation, Event detection, Qdrant upsert, and Redis stream push. Orchestrates the full ingest pipeline via run_pipeline() and backfill_tier_b().

## Dependencies

```
Receives from:   ingestion/connectors/ → RawDocument objects
Produces for:    storage/ → NormalizedChunk (embed + store), Neo4j Document/Event nodes
                 Redis aletheia:linking → chunk_id pushed after successful Qdrant upsert
Shared contract: normalizer.py defines NormalizedChunk — storage/ and retrieval/ both depend on this schema. Any field change cascades to both.
Must not import: retrieval/, api/, worker/
```

## Files

```
normalizer.py       ← source → NormalizedChunk. The canonical schema lives here.
chunker.py          ← source-aware splitting + Slack session assembly
entity_extractor.py ← admin YAML exact match first, spaCy second, stop-word filter, IDF tracking
linker.py           ← Pass 1 Tier A (explicit refs) + Tier B (IDF-weighted Jaccard), backfill_tier_b()
pipeline.py         ← run_pipeline() orchestration: extract → Neo4j nodes → linking → events → Qdrant → stream
constants.py        ← Phase 3 tunable constants (IDF floor, tier thresholds, bonuses, caps)
```

## Contracts

NormalizedChunk is the only object that crosses the boundary between ingestion and storage. Nothing else. If you find yourself passing a raw dict or source-specific object to storage/, stop — normalise it first.

entity_extractor.py imports the shared normalisation function from shared/normalize.py (lowercase + strip hyphens/underscores/spaces). This exact function must also be used in retrieval/classifier.py for entity extraction from queries. Never reimplement it — import from shared/.

## Critical Rules

Pass 1 linking runs synchronously before the chunk is pushed to Redis. Tier A links (explicit cross-references) must exist before the chunk leaves ingestion. Tier B links run as part of Pass 1 against the 72-hour candidate window — not deferred.

Engineering stop-word list (deploy, fix, bug, error, prod, main, etc.) is applied in entity_extractor.py before any entity enters IDF scoring. Never skip this filter.

IDF formula: `log((N+1) / (df(entity)+1))` — add-one smoothing, works from document one.

## What This Module Does NOT Do

Does not write to Qdrant or Neo4j directly — that is storage/'s job.
Does not call any LLM — event title generation is async in events/, Pass 2 LLM calls are in worker/.
Does not make retrieval decisions.
Does not contain connector logic — that is ingestion/connectors/.
