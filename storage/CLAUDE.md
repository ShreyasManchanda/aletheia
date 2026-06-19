# storage/

Owns all read and write operations across the three storage systems. This is the persistence layer — it knows how to store things, not what to store or why.

## Responsibility

Provide clean client wrappers for Qdrant, Neo4j, and Postgres. Execute storage operations as instructed by ingestion and retrieval layers. Make no business logic decisions.

## Dependencies

```
Receives from:   ingestion/ → NormalizedChunk for writes
                 retrieval/ → filters and chunk_ids for reads
Produces for:    retrieval/ → raw query results (chunks, graph neighbors)
                 events/ → Neo4j node/edge creation confirmations
Shared contract: NormalizedChunk schema from ingestion/normalizer.py — Qdrant payload
                 fields and Neo4j node properties are derived directly from this schema
Must not import: retrieval/, events/, worker/, api/, setup/
```

## Files

```
qdrant_client.py    ← embeddings + payload upsert, permission-filtered queries
neo4j_client.py     ← node/edge creation, degree-capped Cypher traversal queries
postgres_client.py  ← all Postgres operations: users, permissions, IDF, state
```

## Critical: Qdrant Permission Architecture

Only `source_scope` is stored in Qdrant payload for permissions — not `permitted_scopes` lists. This was an explicit architectural decision in v1.2 to prevent bulk update storms when permissions change.

The Qdrant filter at query time is: `source_scope IN [user_permitted_scopes]` where the list comes from Postgres, fetched by retrieval/rbac.py before calling this module.

Never add per-user permission data to Qdrant payloads. A permission change should require only a Postgres row update, never a Qdrant re-index.

## Critical: Neo4j Degree Cap

Every Cypher query that traverses relationships must include a degree cap of 50 edges per hop. No exceptions. Without this, traversal into high-volume channels (#general, CI/CD bots) causes OOM.

Pattern to follow in every traversal query (multi-root safe: caps per node, not globally):
```cypher
MATCH (d:Document)-[r:RELATED_TO*1..2]-(neighbor:Document)
WHERE id(d) = $chunk_id
WITH neighbor, r LIMIT 50 PER NODE OF d
```

## Critical: chunk_id Index

The chunk_id index on Document nodes must exist before any ingestion write. Created during Installation Phase 4 (bulk ingestion). If it's missing, every retrieval causes a full graph scan. Check for index existence before writing in bulk_ingestion.py.

## Three Storage Systems — Separated Responsibilities

Qdrant: embeddings + payload (chunk_id, source, source_scope, timestamps, refs, superseded flag). Fast vector similarity search with payload filtering.

Neo4j: relationships only (Document nodes, Event nodes, Entity nodes, Person nodes, Project nodes, edges). Never stores full text. qdrant_id on Document node is the pointer back to Qdrant.

Postgres: users, permissions, conversations, IDF tracking, ingestion state, settings. Source of truth for permission resolution and corpus metadata.

## What This Module Does NOT Do

Does not decide what to query — that is retrieval/'s job.
Does not make linking decisions — that is ingestion/linker.py.
Does not contain business logic — if you find an if/else here that isn't about storage mechanics, it belongs elsewhere.
