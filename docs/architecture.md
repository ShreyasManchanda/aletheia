# Aletheia — Architecture

## System Overview

```mermaid
flowchart TD
    subgraph Sources["Data Sources"]
        Slack["Slack<br/>(sessions, threads, bots)"]
        Jira["Jira<br/>(tickets, comments)"]
        GitHub["GitHub<br/>(PRs, commits, issues)"]
    end

    subgraph Ingestion["Ingestion Layer"]
        IW["ingestion_worker<br/>(Redis consumer)"]
        NR["normalizer<br/>(NormalizedChunk)"]
        CH["chunker<br/>(session/thread/bot)"]
        EE["entity_extractor<br/>(YAML + spaCy)"]
        L1["linker Pass 1<br/>(regex + Jaccard)"]
    end

    subgraph Storage["Storage Layer"]
        Q["Qdrant<br/>(vectors + payload)"]
        N["Neo4j<br/>(graph + relationships)"]
        P["Postgres<br/>(permissions, state)"]
        R["Redis Streams<br/>(aletheia:webhooks,<br/>aletheia:linking)"]
    end

    subgraph Retrieval["Retrieval Pipeline"]
        CLS["classifier<br/>(rule-based + Gemini)"]
        RBAC["RBAC gate<br/>(Postgres-driven)"]
        HS["hybrid search<br/>(BM25 + dense)"]
        GE["graph expansion<br/>(1-2 hops)"]
        RR["reranker<br/>(cross-encoder)"]
        CA["context assembler<br/>(grouped + ordered)"]
    end

    subgraph Generation["Generation Layer"]
        GEN["LLM generation<br/>(company API key)"]
        API["FastAPI<br/>(/ask, /health)"]
    end

    Slack --> R
    Jira --> R
    GitHub --> R
    R --> IW
    IW --> NR --> CH --> EE --> L1
    L1 --> Q
    L1 --> N
    L1 --> P

    Q --> HS
    N --> GE
    P -.-> RBAC
    CLS --> RBAC --> HS --> GE --> RR --> CA
    CA --> GEN --> API
```

## Data Flow

### Ingestion Path

1. **Webhooks** arrive at FastAPI `/ingest` routes
2. Raw payloads pushed to `aletheia:webhooks` Redis stream
3. `ingestion_worker` consumes in 5-second batches
4. Source connector produces `RawDocument` → `normalizer` converts to `NormalizedChunk` (19 fields)
5. `chunker` splits at 512 tokens with semantic split detection for Slack
6. `entity_extractor` runs admin YAML exact match → spaCy NER → stop-word filter
7. `linker` Pass 1: Tier A hard links (regex, confidence 1.0) + Tier B soft links (IDF-weighted Jaccard)
8. Chunks upserted to Qdrant (embeddings + payload) and Neo4j (document nodes + edges)

### Retrieval Path

1. **Query arrives** at `/ask` with JWT auth
2. **RBAC gate**: fetch user's `permitted_source_scopes` from Postgres → Qdrant `source_scope IN [list]` filter
3. **Hybrid search**: BM25 + dense vector in parallel → Reciprocal Rank Fusion merge
4. **Graph expansion**: Neo4j traversal (1 hop factual, 1-2 hops event), degree capped at 50
5. **Reranker**: cross-encoder scoring, top-k capped at 10
6. **Context assembly**: grouped by source_doc_id, ordered by chunk_index, deduplicated
7. **Generation**: LLM call with system prompt + context + conversation history

### Linking Path (Pass 2)

1. After ingestion, chunk_ids pushed to `aletheia:linking` stream
2. `linking_worker` consumes in 50-item or 30-minute batches
3. Option D structured representations (~100 tokens/chunk)
4. One Gemini Flash call per batch
5. `RELATED_TO` edges created at confidence ≥ 0.75 (never overwrites Pass 1)

## Storage Architecture

### Qdrant
- **Collection**: `aletheia_chunks`
- **Vector size**: 384 (BGE-small-en-v1.5)
- **Distance**: Cosine
- **Payload fields**: chunk_id, source, source_doc_id, source_native_id, source_scope, source_scope_name, created_at, mentioned_ticket_ids, mentioned_issue_refs, superseded, version, author_email, entities, text, first_150_chars

### Neo4j
- **Node types**: Document (SlackSession, SlackThread, SlackBotMessage, JiraTicket, GitHubPR, GitHubCommit, GitHubIssue), Event, Entity, Person, Project
- **Relationship types**: RELATED_TO, PART_OF, MENTIONS, AUTHORED_BY, NEXT_SESSION, SESSION_HAS_THREAD, PART_OF_PROJECT
- **Required index**: `chunk_id` on Document nodes

### Postgres
- **Tables**: users, conversations, messages, permitted_scopes, scope_registry, ingestion_state, entity_document_frequency, settings, processed_webhooks, connector_credentials
- **TEXT PKs** per SPEC §11 (natural identifiers, not serial)

## Permission Model

Access mirrors source systems — no manual configuration.

1. **At ingest**: every chunk tagged with `source_scope` (channel_id, project_key, or repo_name)
2. **At query time**: user's permitted scopes fetched from Postgres → `source_scope IN [list]` Qdrant filter
3. **On permission change**: Slack/Jira webhooks update Postgres → effective on next query

```
User → Postgres permitted_scopes → Qdrant source_scope filter → LLM never sees unauthorized data
```

## Confidence Scoring

### Tier A — Hard Links (confidence = 1.0)
- Jira ticket ID regex match in text
- GitHub closing keyword (`closes #N`, `fixes #N`, `resolves #N`)
- Created synchronously at ingest time

### Tier B — Soft Links (IDF-weighted Jaccard)
- Entity overlap weighted by IDF
- Temporal bonus (< 4h: +0.20, 4-24h: +0.12, 24-72h: +0.06)
- Author co-occurrence bonus (+0.08)
- Creation threshold: ≥ 0.50

### Pass 2 — LLM Links (confidence threshold 0.75)
- Gemini Flash batch comparison
- Never overwrites Pass 1 edges

## Tech Stack

| Component | Choice | Output Dimension |
|-----------|--------|-----------------|
| Vector DB | Qdrant | — |
| Graph DB | Neo4j 5 Community | — |
| Embeddings | BAAI/bge-small-en-v1.5 | 384 |
| Reranker | cross-encoder/ms-marco-MiniLM-L-6-v2 | — |
| NER | spaCy en_core_web_sm | — |
| Query classifier | Gemini Flash Lite | — |
| Pass 2 | Gemini Flash | — |
| Generation | Company LLM key | — |
| Queue | Redis Streams | — |
| Database | Postgres 15 | — |
| Framework | FastAPI | — |
| Setup | LangGraph | — |
