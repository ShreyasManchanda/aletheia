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
qdrant_client.py    ← embeddings + payload upsert, permission-filtered queries (scope_filter param), retrieve_chunk()
neo4j_client.py     ← node/edge creation, degree-capped Cypher traversal queries, create_pass2_relationship()
postgres_client.py  ← all Postgres operations: users, permissions, IDF, state, credentials. Text PKs per SPEC §11.
```

## Critical: Qdrant Permission Architecture

Only `source_scope` is stored in Qdrant payload for permissions — not `permitted_scopes` lists. This was an explicit architectural decision in v1.2 to prevent bulk update storms when permissions change.

The Qdrant filter at query time is: `source_scope IN [user_permitted_scopes]` where the list comes from Postgres, fetched by retrieval/rbac.py before calling this module.

Never add per-user permission data to Qdrant payloads. A permission change should require only a Postgres row update, never a Qdrant re-index.

## Critical: Neo4j Degree Cap

Every Cypher query that traverses relationships must include a degree cap of 50 edges per hop. No exceptions. Without this, traversal into high-volume channels (#general, CI/CD bots) causes OOM.

Pattern to follow in every traversal query (single-root, global LIMIT is equivalent to per-node):
```cypher
MATCH (d:Document)-[r:RELATED_TO*1..2]-(neighbor:Document)
WHERE d.chunk_id = $chunk_id
WITH neighbor, r LIMIT 50
```

## Critical: chunk_id Index

The chunk_id index on Document nodes must exist before any ingestion write. Created during Installation Phase 4 (bulk ingestion). If it's missing, every retrieval causes a full graph scan. Check for index existence before writing in bulk_ingestion.py.

## Three Storage Systems — Separated Responsibilities

Qdrant: embeddings + payload (chunk_id, source, source_doc_id, source_native_id, source_scope, source_scope_name, created_at, mentioned_ticket_ids, mentioned_issue_refs, superseded, version, author_email, entities, text, first_150_chars). Fast vector similarity search with payload filtering.

**Note on `text` field:** Phase 5 added full chunk text to the Qdrant payload for BM25 scoring and reranking without external lookups. This doubles text storage since text exists both in the embedding source and payload, but enables in-process hybrid search without additional database round trips.

Neo4j: relationships only (Document nodes, Event nodes, Entity nodes, edges). Never stores full text. qdrant_id on Document node is the pointer back to Qdrant. Document nodes also store `author_email` for Tier B author bonus computation. Supports 6 relationship types: RELATED_TO, PART_OF, NEXT_SESSION, SESSION_HAS_THREAD, MENTIONS. Entity nodes indexed on `normalized_name`. Degree cap of 50 applied in every traversal query via plain `LIMIT 50` (single-root queries).

Postgres: users, permissions, conversations, IDF tracking, ingestion state, settings, credentials. Source of truth for permission resolution and corpus metadata. Tables use TEXT PKs (not SERIAL) per SPEC §11 (conversations/messages use SERIAL as exception). `postgres_client.py` provides `get_postgres()` singleton with `init_tables()`, `get_user_scopes()`, `add_user_scope()`, `remove_user_scope()`, `seed_scope_registry()`, `seed_demo_users()` (dynamic team labels from YAML), `get_credential()`, `set_credential()`. Reads `DATABASE_URL` env var (not `POSTGRES_URL`).

## New Tables (Phase 6)

`connector_credentials`: stores OAuth tokens for Slack, Jira, GitHub. Schema: (connector, credential_key, credential_value, created_at, updated_at) with composite PK (connector, credential_key). Used by setup/nodes/oauth.py and setup nodes to retrieve tokens for API calls.

## New Methods (Phase 6)

`neo4j_client.create_entity_mentions(chunk_id, entities)`: MERGE Entity nodes and MENTIONS edges from `NormalizedChunk.entities`. Called from `ingestion/pipeline.py` after `create_document_node()`. Entity index on `normalized_name` created in `ensure_index()`.

`neo4j_client.create_pass2_relationship()`: MERGE with max confidence logic. Creates RELATED_TO edges from Pass 2 LLM linking with pass=2 property. If edge exists from Pass 1, uses max(pass1_confidence, pass2_confidence), preserves pass=1 label.

`neo4j_client.get_documents_in_window(hours, reference_time)`: Returns documents within ±hours of a reference timestamp. Used by Tier B linking with chunk-relative time windows (not now-relative).

`qdrant_client.retrieve_chunk(chunk_id)`: Fetches a single chunk's payload by chunk_id using `client.retrieve()`. Used by linking_worker to get Option D data for Pass 2 batch comparison.

## What This Module Does NOT Do

Does not decide what to query — that is retrieval/'s job.
Does not make linking decisions — that is ingestion/linker.py.
Does not contain business logic — if you find an if/else here that isn't about storage mechanics, it belongs elsewhere.
