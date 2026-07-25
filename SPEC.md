# Aletheia — Project Specification

> *"Company knowledge, unconcealed."*

**Version:** 1.2
**Status:** Pre-build — planning complete
**Author:** [Your name]
**Date:** June 2026

### Changelog

- **v1.2** — RBAC architecture corrected: removed `permitted_scopes` from Qdrant payload entirely. RBAC now Postgres-driven at query time — fetch user's permitted source_scopes from Postgres, pass as `source_scope IN [list]` filter to Qdrant. Eliminates bulk payload update storms on permission changes and auth drift during re-indexing windows. NormalizedChunk reduced from 20 to 19 fields. Engineering stop-word list added to entity extractor to prevent Jaccard starvation on generic terms. Semantic split detection added to Slack session chunker. Graph expansion capped at 1 hop for non-event queries. Known Risks and Mitigations section added covering five production failure modes and their fixes.
- **v1.1** — Full architecture revision. IDF-weighted Jaccard confidence scoring. Slack ingestion via scheduled 30-min MCP batch. Two Redis streams. Session-based Slack chunking. NormalizedChunk at 20 fields. LangGraph 6-phase setup. Admin entity YAML with LLM alias generation. Official regex patterns. 16 MD files defined.
- **v1.0** — Initial specification.

---

## 1. What Is Aletheia

Aletheia is a self-hosted company knowledge assistant that connects to Slack, Jira, and GitHub, automatically links information across them, and answers questions as a personal assistant with full cited context.

Named after the Greek concept of truth as *unconcealment* — bringing hidden knowledge into the open.

She is not a search engine. She is not another RAG wrapper. She reconstructs what actually happened in your company, across every system that touched it, and tells you the story.

---

## 2. The Problem

Company knowledge is scattered. A production incident leaves traces in a Slack thread, a Jira ticket, and a GitHub commit — but no tool connects them. Engineers manually reconstruct timelines from memory and scroll-back. Context is lost. Decisions are forgotten.

Existing tools fail in specific ways:

- **Onyx** — retrieves documents well but has no concept of relationships between them. Returns isolated results, not connected narratives. RBAC is configured manually and applied at query time, not at the architecture level.
- **Glean** — fast and well-connected, but cloud-only, expensive, and fundamentally a search engine. Answers "where is this mentioned," not "what actually happened."
- **Supermemory** — builds relationships but uses LLM inference to decide what is connected. The graph is opaque, unauditable, and wrong in ways you cannot explain. Cloud-only, no enterprise access control.
- **Atlassian Rovo / ChatGPT Atlas** — cross-source linking exists but requires the vendor's cloud ecosystem. Not self-hosted, not deterministic, not auditable.
- **incident.io / FireHydrant** — build incident timelines, but only for incidents you explicitly declare at the time. Cannot reconstruct past events retroactively from existing data.

**The gap nobody has filled:** automatic retrospective event reconstruction across heterogeneous enterprise tools, using deterministic linking, working on historical data, fully self-hosted.

---

## 3. The X Factor

*"Aletheia automatically reconstructs your company's history — every incident, decision, and project thread — from your existing Slack, Jira, and GitHub data, retroactively, without any manual setup, running entirely on your own servers."*

Three things make this genuinely different:

**1. Retrospective event reconstruction from explicit cross-references**
A Slack session, a Jira ticket, and a GitHub commit about the same incident are not three documents — they are one event. Aletheia detects this from explicit cross-references (ticket IDs mentioned in Slack, commits linked to issues) and reconstructs the full event timeline automatically. No incident declaration required. Works on historical data from day one.

Every link has a confidence score and a stated reason stored on the graph edge. Every connection is auditable. "Why are these linked?" always has a structural answer, never "the LLM thought so."

**2. Live permission mirroring from source systems**
Access in Aletheia automatically mirrors access in Slack and Jira. When someone is removed from a Slack channel, they immediately lose access to that knowledge in Aletheia. Zero manual configuration. The source systems already decided who sees what — Aletheia inherits it.

**3. Fully self-hosted — data never touches Aletheia's servers**
The entire retrieval infrastructure runs inside the company's own Docker environment — embeddings, graph linking, vector search, RBAC, event reconstruction. The company brings their own LLM API key. Query content goes directly from their infrastructure to their chosen LLM provider (OpenAI, Anthropic, Google). It never passes through Aletheia's servers. Aletheia never sees, stores, or transmits company data.

---

## 4. What Aletheia Does (User-Facing)

Aletheia is a chat interface — a personal assistant you talk to naturally.

**Factual queries:** "What is our incident response policy?" → retrieves the relevant document, cites the exact section.

**Event queries:** "What happened with the payment service last week?" → reconstructs the full event timeline from Slack, Jira, and GitHub in chronological order, with everyone involved, every decision made, and every source cited.

**Cross-source queries:** "What did the team decide about the auth refactor?" → pulls the Slack discussion, the Jira epic, and the related commits into a single coherent answer.

**Permission-aware:** Every answer is scoped to what the asking user is actually permitted to see. An engineer in the payments team does not see HR channels. An HR person does not see engineering Jira projects. No configuration required — Aletheia knows because Slack and Jira already know.

Every response cites its sources as inline clickable references. Every claim maps back to a specific chunk of a specific document in a specific system.

---

## 5. Architecture Overview

```
Sources
  Slack ──── scheduled 30-min MCP batch (content) ─────────┐
  Slack ──── webhooks (permission changes only) ────────────┤
  Jira ───── webhooks → aletheia:webhooks Redis stream ──────┤
  GitHub ─── webhooks → aletheia:webhooks Redis stream ──────┤
                                                             ▼
Ingestion Layer
  ingestion_worker ── consumes aletheia:webhooks (5-sec batch)
  slack_scheduler  ── runs every 30 min, fetches via korotovsky MCP
  Normalizer       ── source → NormalizedChunk (19 fields)
  Entity extractor ── admin YAML exact match first, then spaCy
                       engineering stop-word list filters spaCy output
  Chunker          ── source-aware + semantic split detection for Slack
  Linker Pass 1    ── Tier A hard links (1.0) + Tier B IDF-weighted Jaccard

                                                             ▼
Storage Layer
  Qdrant    ── embeddings + source_scope payload (no per-user permission data)
  Neo4j     ── document nodes, event nodes, relationship edges
  Postgres  ── users, permissions, conversations, IDF tracking, ingestion state

                                                             ▼
Redis Streams
  aletheia:webhooks ── Jira + GitHub events (5-sec batch window)
  aletheia:linking  ── chunk IDs for Pass 2 (50 items or 30 min)

linking_worker ── consumes aletheia:linking
  Option D structured representations (~100 tokens/chunk)
  One Gemini Flash call per 50-chunk batch
  RELATED_TO edges in Neo4j (threshold 0.75)

                                                             ▼
Retrieval Layer
  Query classifier  ── rule-based first, Gemini Flash second
  RBAC gate         ── fetch user's permitted_source_scopes from Postgres
                        → source_scope IN [list] Qdrant filter (RUNS FIRST, ALWAYS)
  Hybrid search     ── BM25 + dense vector, parallel, merged via RRF
  Graph expansion   ── Neo4j, 1 hop (non-event) or 1-2 hops (event), permission-filtered
                        degree capped at 50 edges per hop to prevent supernode OOM
  Reranker          ── local cross-encoder, top-k capped at 10
  Context assembler ── grouped by source_doc_id, ordered by chunk_index

                                                             ▼
Generation Layer
  Event mode    ── pre-built timeline narrated chronologically
  Factual mode  ── cited answer, every claim linked to source chunk
  FastAPI       ── /ask  /ingest  /admin  /health

                                                             ▼
Interface
  Web chat UI (React)
  Right sidebar: connector logos with connected/syncing/disconnected state
  Inline citations: clickable references with source and timestamp
  Conversation history: sliding window 8 turns + threshold summarisation
```

---

## 6. The Event Graph (Version C)

Events are pre-built at ingest time, not inferred at query time.

**Official regex patterns for explicit cross-references:**

Jira ticket ID (official Atlassian format):
`\b([A-Z][A-Z0-9]+-[1-9][0-9]*)\b`

GitHub closing keywords (official GitHub docs — nine variants):
`(?i)(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)`

GitHub general PR/issue reference in text:
`(?:PR|pull request|issue)\s+#(\d+)`

All three fire Tier A hard links at confidence 1.0 when the referenced document exists in the graph.

**Event node properties:**
- `id` — uuid
- `title` — generated via one async Gemini Flash call (placeholder "Untitled Event" until generated, does not block ingestion)
- `started_at` — earliest PART_OF document timestamp
- `resolved_at` — latest PART_OF document timestamp (null if ongoing)
- `status` — resolved / ongoing / unknown (derived from PART_OF documents metadata)
- `primary_entities` — entity normalized_names extracted from PART_OF documents
- `sources` — which sources contributed: slack / jira / github

**Event creation logic:**
When a document is ingested and explicit cross-references are found, check whether referenced documents already belong to an Event node. If yes, new document joins via PART_OF edge. If no, new Event node created. Title generated async — Gemini Flash call queued after node creation, does not block ingestion pipeline.

**What Version C does not attempt:**
Fuzzy temporal + entity clustering for documents with no explicit cross-references. Future work. Version C covers incidents and structured engineering work — highest-value case, fully deterministic.

---

## 7. Permission Model

Source systems are the source of truth for access. Aletheia inherits, never decides.

**At setup:** Bulk sync of Slack channel memberships and Jira project memberships into Postgres `permitted_scopes` table. Each record: `(user_id, scope_id)` where scope_id is a Slack channel_id, Jira project_key, or GitHub repo_name.

**At ingest:** Every chunk tagged with `source_scope` (the single permission boundary it belongs to — channel_id, project_key, or repo_name). Stored as a Qdrant payload field. This is the only permission-related field on the chunk. No per-user permission lists stored in Qdrant.

**At query time:** User's permitted source_scopes fetched from Postgres at the start of every query. Qdrant filter applied: `source_scope IN [user_permitted_scopes]`. The LLM never receives a chunk the user cannot access. Not filtered after retrieval — never reached at all.

**Why this architecture:** Storing permitted_scopes as a list on every Qdrant chunk would require bulk payload updates across thousands of vectors whenever a channel's permissions change, causing re-indexing overhead and auth drift during the update window. Storing only source_scope on the chunk and fetching the user's access list from Postgres at query time means permission changes require only a single Postgres row update — Qdrant is never touched. Same filter performance, zero update storms.

**On permission change:** Slack fires `member_joined_channel` and `member_left_channel` webhooks. Jira fires project membership webhooks. These go to `aletheia:webhooks`, routed as permission events inside ingestion_worker — updates Postgres permitted_scopes immediately, no chunk reprocessing. Effective on next query.

**Webhook reliability:** At-least-once delivery accepted. Redis deduplication via event_id (48-hour TTL). Exponential backoff retry. Dead letter queue after 3 failures — admin alerted via dashboard.

---

## 8. Confidence Scoring System

### Tier A — Hard Links (confidence always 1.0)

Created synchronously at ingest time. No scoring formula, no threshold check. Edge always created when an explicit cross-reference is found AND the referenced document exists in Neo4j.

Edge stored: `confidence: 1.0, signals: ["explicit_reference"], pass: 1, reason: "Document explicitly references [ID]"`

### Tier B — Soft Links (IDF-weighted Jaccard)

**Entity IDF with add-one smoothing:**
```
IDF(entity) = log((N + 1) / (df(entity) + 1))
```
N = total documents in corpus. df = documents mentioning this entity. Tracked in Postgres `entity_document_frequency` table. Updated at every ingest. Works from document one — no cold start special case needed.

Admin-seeded internal services and projects: IDF floor 3.0 regardless of corpus frequency.
General tool names (kafka, jira, slack, github): computed IDF, no floor.
This distinction is enforced by the two-category admin entity YAML.

**Engineering stop-word list (never treated as entities regardless of spaCy output):**
deploy, fix, bug, error, prod, production, staging, main, master, update, release, version, patch, merge, branch, commit, push, pull, build, test, run, fail, pass, issue, ticket, task, done, open, closed, urgent, critical, hotfix, revert, rollback, feature, refactor, review, approve, block, resolve, dependency, config, env, log, debug, trace

This list is applied as a post-processing filter on spaCy NER output before any entity enters the IDF tracking or Jaccard scoring system. Prevents high-frequency engineering vocabulary from bloating the entity pool and causing false-positive linking or Jaccard starvation.

**Entity set cap:** Top 10 entities per document by IDF score before comparison. Prevents large documents from dominating the Jaccard denominator.

**IDF-weighted Jaccard:**
```
entity_score = Σ IDF(e) for e in (A∩B)
               ─────────────────────────────────────────────
               Σ IDF(e) for e in A  +  Σ IDF(e) for e in B
               − Σ IDF(e) for e in (A∩B)
```
Score between 0.0 and 1.0.

**Minimum gate:** entity_score < 0.15 → stop, no Tier B edge, regardless of other signals.

**Temporal bonus:**

| Time delta | Bonus |
|---|---|
| < 4 hours | +0.20 |
| 4–24 hours | +0.12 |
| 24–72 hours | +0.06 |
| > 72 hours | +0.00 |

**Temporal candidate window:** Tier B comparisons are limited to documents ingested within 72 hours of each other. Documents outside this temporal window are not compared for soft linking. This prevents O(n²) comparisons across the full corpus as data grows. The window is defined as `created_at` difference ≤ 72 hours between the pair. The 72-hour window is configurable via Postgres settings table (`tier_b_window_hours`, default 72).

**Author co-occurrence bonus:**
Same author_email in both documents: +0.08
Author of A mentioned/tagged in B: +0.05

**Project key alignment bonus:**
Same project_key from admin scope_mappings: +0.05

**Combined formula:**
```
combined = min(entity_score + temporal + author + project, 0.95)
```
Capped at 0.95. 1.0 reserved exclusively for Tier A.

**Creation threshold:** combined >= 0.50 → create RELATED_TO edge.

**Edge stored:** `confidence, signals: list[str], pass: 1, reason: str, entity_score: float, time_delta_hours: float, entity_overlap_count: int`

**Pass 2:** Threshold 0.75. Never overwrites Pass 1 edges. If same pair found by both, update to `max(pass1, pass2)`. No duplicate edges between the same pair.

**Option D structured representation for Pass 2:**
Per chunk: `{chunk_id, source, source_scope_name, author_email, created_at, entities (normalised names), mentioned_ticket_ids, mentioned_issue_refs, first_150_chars}`. ~100 tokens/chunk, ~5000 tokens/50-chunk batch.

**Corpus size warning:** corpus_size < 20 → admin dashboard warning. No behaviour change.

---

## 9. Chunking Strategy

**Slack — three modes based on message type:**

*Session chunks* (`thread_ts` absent, not bot):
Consecutive independent messages in same channel, gap between messages < `SLACK_SESSION_WINDOW_MINUTES` (default 30, configurable). Text = all messages concatenated with `[HH:MM author]` prefixes.

**Semantic split detection within sessions:** After time-based grouping, compute embedding cosine similarity between consecutive message pairs within the session. If similarity drops below `SLACK_SEMANTIC_SPLIT_THRESHOLD` (default 0.4, configurable), split the session at that point. This prevents interleaved conversations about different topics from polluting a single chunk embedding. Configurable threshold stored in Postgres settings table.

source_doc_id = `{channel_id}_{session_start_ts}`. When session contains a message with reply_count > 0, a `SESSION_HAS_THREAD` Neo4j edge created to the corresponding thread chunk.

*Thread chunks* (`thread_ts` present):
Entire thread (parent + all replies) as one chunk. Text concatenated with timestamps and senders. source_doc_id = thread_ts.

*Bot message chunks* (`subtype: bot_message`):
Single message chunk regardless of session window. source_doc_id = `{channel_id}_{message_ts}`.

Adjacent session chunks in same channel: `NEXT_SESSION` Neo4j edges created. **High-volume channels** (message_count per day > 200, configurable threshold) are excluded from NEXT_SESSION edge creation to prevent supernode formation. Configurable via scope_registry `skip_session_linking: bool` field.

Slack content ingested via scheduled 30-minute MCP batch. Sessions are complete by definition when the batch fires.

**Jira:** Full ticket (title + description + comments in chronological order) as one chunk. source_doc_id = ticket_key.

**GitHub PR:** Title + body as one chunk. source_doc_id = `{repo}_{pr_number}`.

**GitHub Commit:** Commit message as one chunk. source_doc_id = commit_sha.

**GitHub Issue:** Title + body as one chunk. source_doc_id = `{repo}_issue_{issue_number}`.

**Size rule (all sources):** Under 512 tokens — keep as single chunk. Over 512 tokens — split with 15% overlap, chunk_index incremented per split.

---

## 10. RAG Pipeline

**Query classifier:**
Pass 1 (rule-based): Jira ticket ID regex OR GitHub PR/issue reference found in query → factual, targeted retrieval. Instant, no LLM.
Pass 2 (Gemini Flash): classify as event query / factual lookup / general knowledge.

**For event queries:**
Query rewriter extracts entity (normalised using same function as ingest) and optional time range → Neo4j lookup for Event nodes where primary_entities contains the entity AND started_at within time range AND at least one PART_OF document's source_scope is in user's permitted_source_scopes → fetch all PART_OF documents ordered by created_at → filter by permitted_source_scopes → Aletheia narrates pre-built timeline.

Graph expansion for event queries: 1-2 hops, degree capped at 50 edges per hop.

**For factual queries:**
Hybrid search (BM25 + dense vector, parallel) with Qdrant source_scope filter → RRF merge → Neo4j graph expansion **1 hop only** (not 2), degree capped at 50 edges per hop → cross-encoder reranker → context assembly (grouped by source_doc_id, ordered by chunk_index) → cited generation.

The 1-hop cap for non-event queries prevents graph traversal from pulling unrelated documents through indirect connections. Event reconstruction is the only use case that justifies deeper traversal.

**If graph expansion returns zero neighbors:** do not treat as an error. Fall through to reranker with only hybrid search results. Answer is less rich but not broken. This handles the eventually-consistent window between chunk embedding (immediate) and Pass 2 edge creation (up to 30 min).

**CRITICAL INVARIANT — entity normalisation:**
The normalisation function (lowercase + strip hyphens/underscores/spaces) must be identical at query time and ingest time. One shared utility function used in both places. Mismatch causes silent Event node lookup failure with no error.

**CRITICAL INVARIANT — pipeline order:**
classifier → RBAC gate → hybrid search → graph expansion → reranker → context assembly → generation.
RBAC gate fetches permitted_source_scopes from Postgres and applies Qdrant filter before ANY retrieval. This order must never change. It is a security requirement.

**Conversation history:** Last 8 turns passed verbatim. Summarisation call on token threshold — not per turn.

---

## 11. Data Model

### NormalizedChunk — 19 fields

**Identity (5):**
- `chunk_id: str` — uuid4, primary key everywhere
- `source: Literal["slack", "jira", "github"]`
- `source_doc_id: str` — groups chunks from same parent document
- `source_native_id: str` — original ID in source system
- `chunk_index: int` — position within source_doc_id group, starts at 0

**Update tracking (2):**
- `version: int` — starts at 1, increments on Type 1 content update. When a document's title or body changes, the entire source_doc_id group's chunks get a new version. Type 3 additive changes (new comments) do not increment version — they create a new chunk with incremented chunk_index at the current version.
- `superseded: bool` — True when replaced by content update; stays in Qdrant/Neo4j, filtered from retrieval

**Content (2):**
- `text: str` — cleaned normalised text, what gets embedded
- `text_hash: str` — SHA256 of text, deduplication key

**Graph linking (5):**
- `author_email: str` — normalised to lowercase
- `project_key: str` — from admin scope_mappings config
- `created_at: datetime` — UTC, from source system
- `mentioned_ticket_ids: list[str]` — Jira IDs extracted by official regex
- `mentioned_issue_refs: list[str]` — GitHub refs extracted by official regexes

**Entities (1, populated second pass before storage):**
- `entities: list[EntityMention]`

**Permissions (2):**
- `source_scope: str` — raw scope ID (channel_id / project_key / repo_name). Only permission field stored in Qdrant.
- `source_scope_name: str` — human-readable (#engineering / PAY / payments-service). Display only.

**Source-specific (1):**
- `metadata: dict` — status, reply_count, commit_sha, session_window_minutes, etc. Not indexed. Used for display and citations.

**Back-pointer (1):**
- `qdrant_id: str` — populated after Qdrant upsert, empty string until then

### NormalizedChunk Field Residency Table

Each field of NormalizedChunk maps to one or more storage systems. This table defines where each field lives post-ingest.

| Field | Qdrant payload | Neo4j property | Postgres column | Nowhere post-ingest |
|-------|---------------|----------------|-----------------|---------------------|
| chunk_id | ✅ | ✅ (Document.chunk_id) | ingestion_state.chunk_id | — |
| source | ✅ | ✅ (Document.source) | ingestion_state.source | — |
| source_doc_id | ✅ | — | — | — |
| source_native_id | ✅ | ✅ (Document.source_native_id) | — | — |
| chunk_index | — | — | — | Implied by source_doc_id grouping |
| version | ✅ | — | — | — |
| superseded | ✅ | ✅ (Document.superseded) | ingestion_state.status | — |
| text | — | — | — | Embedded, not stored |
| text_hash | — | — | ingestion_state.content_hash | Deduplication key |
| author_email | ✅ | — | — | — |
| project_key | — | — | — | Resolved from scope_mappings at query time |
| created_at | ✅ | ✅ (Document.created_at) | ingestion_state.created_at | — |
| mentioned_ticket_ids | ✅ (array) | — | — | — |
| mentioned_issue_refs | ✅ (array) | — | — | — |
| entities | ✅ (list[str] normalized) | MENTIONS edges | entity_document_frequency | — |
| source_scope | ✅ | ✅ (Document.source_scope) | scope_registry.scope_id | — |
| source_scope_name | ✅ | — | — | Display-only |
| metadata | — | — | — | Display-only, not searchable |
| qdrant_id | — | ✅ (Document.qdrant_id) | — | Back-pointer |
| first_150_chars | ✅ | — | — | Derived at Qdrant write time from text |

Rules:
- `text` is embedded for vector search, not stored verbatim in any storage system.
- `chunk_index` is implied by grouping chunks under the same source_doc_id; not stored explicitly.
- `project_key` is resolved dynamically from scope_mappings at query time; not stored.
- `metadata` is display-only, passed through to the frontend for citations; not indexed.

### EntityMention — 3 fields
- `name: str` — original form, used in display
- `normalized_name: str` — lowercase, stripped, used in IDF lookup and matching
- `entity_source: Literal["admin_service", "admin_project", "spacy"]`

### Neo4j Node Types

Base `Document` node (all subtypes inherit): chunk_id, source, source_native_id, source_scope, qdrant_id, created_at, superseded

Subtypes:
- `SlackSession` — channel_id, session_start_ts, message_count, session_window_minutes
- `SlackThread` — channel_id, thread_ts, reply_count
- `SlackBotMessage` — channel_id, bot_name
- `JiraTicket` — ticket_key, project_key, status, priority
- `GitHubPR` — pr_number, repo, state, merged_at
- `GitHubCommit` — commit_sha, repo, branch, message_preview
- `GitHubIssue` — issue_number, repo, state

Other nodes:
- `Event` — id, title, started_at, resolved_at, status, primary_entities, sources
- `Entity` — id, name, normalized_name, type (SERVICE/PROJECT/PERSON/TERM)
- `Person` — id, email, name
- `Project` — id, key, name, team_label

### Neo4j Relationship Types

- `PART_OF` — Document → Event
- `RELATED_TO` — Document ↔ Document (confidence, signals, reason, pass, time_delta_hours)
- `MENTIONS` — Document → Entity
- `AUTHORED_BY` — Document → Person
- `ASSIGNED_TO` — JiraTicket → Person
- `PART_OF_PROJECT` — Document → Project
- `NEXT_SESSION` — SlackSession → SlackSession (same channel, chronological, skipped for high-volume channels)
- `SESSION_HAS_THREAD` — SlackSession → SlackThread (session contains thread parent)

**Required Neo4j index:** chunk_id property on Document nodes. Created during setup Phase 4 before first ingest. Mandatory — without this, every retrieval causes a full graph scan.

### Postgres Tables

- `users` — id, email, role, created_at
- `conversations` — id, user_id, created_at
- `messages` — id, conversation_id, role, content, created_at
- `permitted_scopes` — user_id, scope_id, synced_at
- `scope_registry` — scope_id, scope_name, scope_type, team_label, connector, skip_session_linking (bool), created_at, last_synced
- `ingestion_state` — chunk_id, source, status (pending/embedded/graphed), content_hash, created_at, updated_at
- `entity_document_frequency` — entity_normalized_name, document_count, idf_score, updated_at
- `settings` — key, value (corpus_size, last_slack_fetch per channel_id, semantic split threshold, session window minutes, etc.)
- `processed_webhooks` — event_id, processed_at (48-hour TTL deduplication)

### Qdrant Payload Per Chunk

chunk_id, source, source_doc_id, source_native_id, source_scope, source_scope_name, created_at, mentioned_ticket_ids (array), mentioned_issue_refs (array), superseded (bool), version (int), author_email, entities (list[str] of normalized_name only), first_150_chars

Note: No per-user permission data stored in Qdrant. RBAC is enforced by fetching user permissions from Postgres and using source_scope as the filter key.

---

## 12. Admin Entity Configuration

**Format:** `aletheia-entities.yaml` at project root. Version controlled, human-editable after setup.

**Two categories — critical distinction:**

```yaml
services:                      # internal service names, IDF floor 3.0
  - name: payment-service
    aliases: [pay-svc, payments, payment_service]

projects:                      # internal project/team names, IDF floor 3.0
  - name: Project Phoenix
    aliases: [phoenix, phx]

scope_mappings:
  engineering:
    slack_channels: ["#engineering", "#backend", "#deployments"]
    jira_projects: ["ENG", "INFRA"]
    github_repos: ["payments-service", "auth-service"]
  hr:
    slack_channels: ["#hr-private", "#people-ops"]
    jira_projects: ["HR"]
    github_repos: []
```

General tool names (kafka, jira, slack, github) are NOT seeded in the YAML. They receive computed IDF with no floor. Generic engineering terms in the stop-word list are never entities regardless of how spaCy tags them.

**LLM assistance during setup (setup only, not runtime):**
Alias suggestion: one Gemini Flash call per service, admin confirms via checkboxes.
Scope clustering: one Gemini Flash call with all channel/project/repo names, admin reviews suggested team groupings.

**Loading:** entity_extractor.py loads YAML once at startup into in-memory lookup. Config change requires service restart.

**Normalisation:** lowercase + strip hyphens, underscores, spaces → comparison key. Applied to both YAML entries and extracted text before any matching.

---

## 13. Connector Strategy

**BaseConnector interface:**
- `bulk_pull(since: datetime)` → `AsyncIterator[RawDocument]`
- `normalize(raw: RawDocument)` → `NormalizedChunk`
- `extract_cross_references(text: str)` → `list[CrossRef]`

**MCP servers:**
- Jira + Confluence: `mcp-atlassian` — handles OAuth, pagination, rate limiting
- GitHub: Official GitHub MCP server — PRs, commits, issues all supported
- Slack bulk history: `korotovsky/slack-mcp-server` — cursor-based pagination, built for bulk history fetch. Read korotovsky tool output schema before writing normalizer or generating mock data.

**Rate limiting:** All MCP client calls during bulk ingestion (Phase 4) wrapped in a token-bucket rate limiter matching the host platform's API tier. Dropped tasks fail gracefully into Redis retry loop rather than crashing the worker. Prevents HTTP 429 suffocation during large historical ingestions.

**Slack ingestion strategy:**
Content (messages) → scheduled 30-minute MCP batch. Session assembly here. last_fetched_ts per channel in Postgres settings.
Permission changes → immediate via Slack webhooks. Routed as permission events in ingestion_worker. Never create chunks.

**DEMO_MODE:**
`DEMO_MODE=true` switches SlackConnector.bulk_pull() to read from `data/mock/slack/` JSON files. JSON must match korotovsky MCP output format — not raw Slack API format.
Jira and GitHub MCP servers work against public data — no DEMO_MODE needed.

**Document update handling:**
- Type 1 (content changed): new chunk_id, same source_native_id, old chunk superseded, edges inherited
- Type 2 (metadata changed — e.g. Jira status): targeted update to metadata field in Qdrant payload and Neo4j node
- Type 3 (additive — new comment/reply): pure append, new chunk_id, same source_doc_id, chunk_index incremented

**Demo connectors (live data):**
- GitHub — student's own repo (real PRs, commits, issues with closing keyword references)
- Jira — Apache public Jira Kafka/Spark projects (no auth)
- Slack — DEMO_MODE local JSON sessions referencing real Kafka ticket IDs and GitHub issue numbers

**Implemented, not demo'd:** Confluence, Linear, Notion

---

## 14. Tech Stack

| Component | Choice | Reason |
|---|---|---|
| Backend API | FastAPI (Python) | Async, streaming, familiar |
| Vector DB | Qdrant (self-hosted) | Self-hostable, hybrid search, payload filtering |
| Graph DB | Neo4j Community | Self-hostable, Cypher, traversal |
| Embeddings | sentence-transformers (BAAI/bge-small-en-v1.5) | CPU-only, no API dependency. Output dimension: 384. Qdrant collection vector size: 384. Distance: Cosine. |
| Reranker | cross-encoder/ms-marco-MiniLM-L-6-v2 local | CPU-only, no API dependency |
| NER | spaCy en_core_web_sm + admin entity YAML | Local, fast |
| Query classifier | Gemini Flash API | Low cost, fast |
| Pass 2 batch linking | Gemini Flash API | Batch structured input, low cost |
| Event title generation | Gemini Flash API async | One call per new event, non-blocking |
| Generation LLM | Company-provided API key | Never touches Aletheia servers |
| Setup LLM assistance | Gemini Flash API | Alias suggestion and scope clustering at setup only |
| Setup orchestration | LangGraph + langgraph-checkpoint-postgres | Stateful 6-phase, interruption recovery |
| Webhook ingestion queue | Redis Streams — aletheia:webhooks | 5-second batch, Jira + GitHub |
| Linking queue | Redis Streams — aletheia:linking | 50-item or 30-min batch |
| Database | Postgres 15 | Users, permissions, IDF, state, conversations |
| Containerisation | Docker + Docker Compose | One-command self-hosted deployment |
| Frontend | React | Thin chat interface |
| Evaluation | RAGAS | Reference-free, adaptive test generation |

---

## 15. Installation Flow (LangGraph — 6 Phases)

All phase state persisted by langgraph-checkpoint-postgres. Setup resumable from any interruption point.

**Phase 1 — OAuth and connector authentication**
Admin authenticates Slack, Jira, GitHub via OAuth. Tokens stored in Postgres. One test MCP call per connector verifies connection. Green/red status per connector.

**Phase 2 — Entity configuration**
Admin enters canonical service and project names. Gemini Flash suggests aliases — admin confirms via checkboxes. System fetches all channels, projects, repos via MCP. Gemini Flash clusters into teams — admin reviews and corrects. YAML written, entity_extractor loaded.

**Phase 3 — User and permission sync**
Fetch Slack channel memberships and Jira project memberships. Create Aletheia user accounts, auto-match by email, populate permitted_scopes table. Unmatched users flagged.

**Phase 4 — Bulk ingestion**
Run bulk_pull() per connector in parallel. Token-bucket rate limiter on all API calls. Progress per service. State saved per service — failures resume without re-ingesting completed sources. chunk_id index created on Neo4j Document nodes before first write. High-volume channels (>200 messages/day) automatically flagged skip_session_linking in scope_registry.

**Phase 5 — Health check and adaptive verification**
/health checks: Qdrant connection, Neo4j connection and chunk_id index, Redis streams, Postgres tables, at least one document ingested. Adaptive verification: if corpus_size >= 10, generate test queries from real ingested content, run retrieval, assert source chunks appear in results, assert RBAC gate scopes correctly. If corpus_size < 10, fall back to static synthetic verification — 5 hardcoded test chunks inserted temporarily, RBAC tested, chunks deleted after verification. SKIP_VERIFICATION=true bypasses this phase.

**Phase 6 — Webhook activation**
Register Slack permission webhooks, Jira webhooks, GitHub webhooks per repo. Start ingestion_worker and linking_worker Redis consumers. Register Slack 30-minute scheduled batch job. System is live.

---

## 16. Evaluation

**Framework:** RAGAS (open source, reference-free)

**Metrics:**
- Context Relevance — retrieved context addresses the query
- Faithfulness — answer grounded in retrieved context
- Answer Relevance — answer addresses what was asked

**Adaptive test generation:** 25-30 test questions from actual ingested content. Random chunks sampled from Qdrant, questions generated about their content, retrieval run, source chunk verified in results. Covers event queries, factual lookups, cross-source questions.

RAGAS scores published in README. Tracked across versions. Pipeline changes tied to metric changes.

---

## 17. Known Risks and Mitigations

These are documented production failure modes with explicit mitigations. Each is referenced in the relevant CONTEXT.md as a mandatory implementation requirement.

**Risk 1 — Supernode traversal OOM (Neo4j)**
High-volume Slack channels (#general, CI/CD bots) accumulate thousands of NEXT_SESSION edges, causing graph traversal to attempt loading thousands of unrelated relationships simultaneously. Neo4j OOMs.
Mitigation: degree cap of 50 edges per hop enforced in all Cypher traversal queries. High-volume channels (>200 messages/day) flagged `skip_session_linking: true` in scope_registry, excluded from NEXT_SESSION edge creation. Configurable threshold.

**Risk 2 — Jaccard starvation from generic engineering vocabulary**
Generic terms (deploy, fix, bug, error, prod) appear in almost every document and pollute the entity pool, causing false-positive linking or suppression of valid connections.
Mitigation: engineering stop-word list applied to spaCy output before any entity enters IDF tracking or scoring. Admin YAML seeds only internal service and project names — not generic tool names. See full stop-word list in Section 8.

**Risk 3 — Eventually-consistent retrieval gap**
Chunks embedded in Qdrant immediately but Pass 2 Neo4j edges not yet created (up to 30-min delay). Graph expansion on a brand-new chunk finds no edges.
Mitigation: graph expansion returning zero neighbors is not an error — pipeline falls through to reranker with hybrid search results only. Tier A links (explicit cross-references) are always synchronous so the most important edges are always present. Documented explicitly in retrieval/CONTEXT.md.

**Risk 4 — Slack session context pollution from interleaved conversations**
Multiple engineers discussing different topics simultaneously in the same channel get grouped into one session chunk, producing muddy embeddings that represent neither topic.
Mitigation: semantic split detection within sessions — embedding cosine similarity computed between consecutive message pairs, session split on sharp semantic drops below SLACK_SEMANTIC_SPLIT_THRESHOLD (default 0.4). Configurable threshold.

**Risk 5 — Phase 5 LangGraph deadlock on empty workspace**
Adaptive verification has no data to generate test queries from if the connected workspace has no history. LLM-generated bad queries that fail strict assertions could hang the LangGraph state machine.
Mitigation: if corpus_size < 10, Phase 5 automatically falls back to static synthetic verification (5 hardcoded test chunks, temporary, deleted after). Explicit minimum corpus check before adaptive verification attempt.

**Known limitations (v2 work, not v1):**
- Distributed deletion sync: if a Slack message or Jira ticket is deleted at source, Neo4j and Qdrant will retain ghost nodes until a reconciliation job runs. V2 mitigation: nightly reconciliation cron sweeping Qdrant chunk IDs against Postgres ingestion_state.
- Squash-merge link drift: commit SHAs referenced in Slack sessions before a PR is squash-merged become invalid after the merge. Avoided in demo by referencing GitHub issue numbers (permanent) not commit SHAs in synthetic Slack data. V2 mitigation: intercept PR closure events and remap old commit SHAs to new merge commit in Neo4j.

---

## 18. Explicit Scope Boundaries

**In scope for v1:**
- Three connectors: Slack (sessions, threads, bot messages), Jira, GitHub (PRs, commits, issues)
- Hybrid GraphRAG retrieval pipeline
- Event reconstruction from explicit cross-references only (Version C)
- Live permission mirroring from Slack and Jira
- Postgres-driven RBAC — source_scope filter, no per-user data in Qdrant
- IDF-weighted Jaccard confidence scoring (Tier A + Tier B)
- Engineering stop-word list for entity extraction
- Semantic split detection for Slack sessions
- Supernode protection via degree cap and high-volume channel exclusion
- Pass 1 synchronous linking + Pass 2 async LLM batch linking
- NEXT_SESSION and SESSION_HAS_THREAD Neo4j edges
- LangGraph 6-phase setup wizard with Postgres checkpointer
- Static synthetic fallback for Phase 5 verification
- DEMO_MODE for Slack
- Chat interface with cited answers and connector status sidebar
- Self-hosted Docker Compose deployment
- RAGAS adaptive evaluation
- BaseConnector abstraction
- Token-bucket rate limiting on bulk ingestion API calls

**Out of scope for v1:**
- Microsoft Teams, Google Drive, Gmail, Notion connectors
- Fuzzy temporal event clustering (Version B/A)
- Fine-tuning or training any model
- SSO or enterprise auth (JWT sufficient)
- Horizontal scaling (designed for it, not built)
- Mobile or Slack bot interface
- Self-learning feedback-driven retrieval
- Deletion reconciliation cron job (v2)
- Squash-merge SHA remapping (v2)

**Notes (v1.1 roadmap boundaries):**
- Per-connector status detail (connected/syncing/disconnected per connector) is v1.1. v1 ships a single aggregate health block from `GET /health`.

---

## 19. Demo Script

*Three minutes. Three users. One question.*

**Data sources:** Apache Kafka public Jira tickets (real), synthetic Slack sessions referencing real Kafka ticket IDs and student's GitHub issue numbers (not commit SHAs), real PRs/commits/issues from student's GitHub repo.

**Demo query:** "What happened with [real entity from ingested data — fill after data generation]?"

**As team engineer (permitted: relevant channels and projects):**
Full event — Slack session showing initial discussion [real channel, real timestamp], Jira ticket [real Apache Kafka ticket ID], GitHub commit [real commit SHA] — chronological, every participant cited, every source linked.

**As HR person (permitted: HR only):**
Same query. Returns nothing about the engineering event — architecturally unreachable. Not filtered after retrieval, never retrieved at all.

**As admin (permitted: everything):**
Full event reconstruction plus cross-links to related events.

*"Same question. Three different answers. Zero manual configuration. Permissions inherited directly from Slack."*

Note: exact ticket IDs, commit SHAs, channel names, and entity names filled in after demo data is generated.

---

## 20. Development Phases

**Phase 1 — Vertical spine**
One Jira ticket flowing end-to-end: mcp-atlassian bulk pull → NormalizedChunk → embed → Qdrant upsert → FastAPI /ask → basic vector search (no RBAC, no graph) → cited answer. First working demo moment.

**Phase 2 — All three sources + chunking**
Add SlackConnector (DEMO_MODE), GitHubConnector (PRs + commits + issues). Session-based Slack chunking with semantic split detection. Webhook handlers for Jira and GitHub. Slack 30-minute scheduler. Mock data flowing end-to-end.

**Phase 3 — Neo4j and linking**
Stand up Neo4j. Create chunk_id index. Wire entity_extractor (admin YAML + spaCy + stop-word list). IDF tracking in Postgres. Pass 1 Tier A and Tier B linking with engineering stop-word filter. Event node creation from Tier A clusters. NEXT_SESSION and SESSION_HAS_THREAD edge creation. High-volume channel detection and supernode protection.

**Phase 4 — Permissions and RBAC**
Postgres permission tables and scope_registry. Permission sync via MCP. RBAC gate — Postgres-driven source_scope filter. Permission change webhook routing. Test suite asserting users cannot retrieve chunks outside permitted source_scopes.

**Phase 5 — Full retrieval pipeline**
BM25 + semantic hybrid with RRF merge. Neo4j graph expansion with degree cap and 1-hop limit for non-event queries. Query classifier (rule-based + Gemini Flash). Cross-encoder reranker. Event query path through Event node reconstruction. Context assembler. Graceful degradation when graph returns zero neighbors.

**Phase 6 — Pass 2, Redis workers, LangGraph setup**
linking_worker consuming aletheia:linking. Option D structured representations. Gemini Flash batch linking. LangGraph 6-phase setup graph. Postgres checkpointer. Phase 5 static synthetic fallback. Full setup flow test.

**Phase 7 — Evaluation, polish, demo prep**
RAGAS adaptive evaluation. Iterate on retrieval. Clean README, one-command Docker setup, architecture diagram, RAGAS scores in repo, demo video.

---

## 21. Mock Data Strategy

**GitHub:** Student's own repository. Create 5-6 issues with descriptive titles and bodies. Create PRs referencing issues via closing keywords (`closes #N`, `fixes #N`). Commit messages referencing issue numbers where natural. Reference issue numbers (not commit SHAs) in Slack sessions — issue numbers are permanent, commit SHAs disappear on squash-merge.

**Jira:** Apache public Jira REST API (no auth). Pull from Kafka or Spark projects. 500-1000 tickets.

**Slack:** Gemini Flash generating synthetic sessions matching korotovsky MCP tool output format — not raw Slack API format. Each session references real Apache Kafka ticket IDs and real GitHub issue numbers. Include bot messages (deployment notifications) as separate entries. 80-100 sessions across 5-6 channels: #incidents, #engineering, #payments, #general, #deployments. Generate daily in 15-20 minute sessions.

**Seeded entity list:** Populate admin YAML from Apache Kafka vocabulary and student's GitHub repo names before first ingestion.

---

## 22. Repository Structure

```
aletheia/
├── SPEC.md                          ← source of truth (this document)
├── AGENTS.md                        ← universal agent instructions
├── .cursorrules                     ← Cursor-specific hooks and approval gates
├── CLAUDE.md                        ← Claude Code-specific agent config
├── .gitignore
├── docker-compose.yml
├── .env.example
├── README.md
├── aletheia-entities.yaml           ← admin entity config, version controlled
├── .githooks/
│   └── pre-commit                   ← pre-commit hook with doc and invariant checks
├── scripts/
│   └── complete-task.ps1            ← task completion automation for agents
│
├── shared/
│   ├── __init__.py
│   ├── normalize.py                 ← entity normalisation (imported by ingestion + retrieval, single source of truth)
│   ├── stop_words.py                ← engineering stop-word list (single source of truth)
│   └── patterns.py                  ← official Jira/GitHub regex patterns
│
├── ingestion/
│   ├── CONTEXT.md
│   ├── connectors/
│   │   ├── CONTEXT.md
│   │   ├── base.py                  ← BaseConnector abstract class
│   │   ├── slack.py                 ← korotovsky MCP + DEMO_MODE switch
│   │   ├── jira.py                  ← mcp-atlassian + token-bucket rate limiter
│   │   └── github.py                ← official GitHub MCP + rate limiter
│   ├── normalizer.py                ← source → NormalizedChunk (19 fields)
│   ├── chunker.py                   ← session/thread/bot + semantic split detection
│   ├── entity_extractor.py          ← admin YAML first, spaCy second, stop-word filter, imports shared/normalize.py + shared/stop_words.py
│   └── linker.py                    ← Pass 1 Tier A + Tier B IDF-weighted Jaccard
│
├── storage/
│   ├── CONTEXT.md
│   ├── qdrant_client.py             ← embeddings + source_scope payload
│   ├── neo4j_client.py              ← nodes, edges, degree-capped Cypher queries
│   └── postgres_client.py
│
├── retrieval/
│   ├── CONTEXT.md
│   ├── classifier.py                ← rule-based → Gemini Flash
│   ├── rbac.py                      ← Postgres-driven, source_scope IN filter, RUNS FIRST
│   ├── hybrid_search.py             ← BM25 + dense vector, RRF merge
│   ├── graph_expander.py          ← 1 hop non-event / 1-2 hops event, degree cap 50
│   ├── reranker.py                  ← local cross-encoder
│   └── context_assembler.py         ← group by source_doc_id, order by chunk_index
│
├── events/
│   ├── CONTEXT.md
│   ├── detector.py                  ← Event node creation from Tier A links
│   └── reconstructor.py             ← event query path, timeline assembly
│
├── api/
│   ├── CONTEXT.md
│   ├── main.py
│   ├── routes/
│   │   ├── ask.py
│   │   ├── ingest.py                ← webhook handlers + permission event routing
│   │   └── admin.py
│   ├── health.py                    ← /health endpoint
│   └── auth.py                      ← JWT middleware
│
├── worker/
│   ├── CONTEXT.md
│   ├── ingestion_worker.py          ← aletheia:webhooks, 5-sec batch
│   └── linking_worker.py            ← aletheia:linking, 50-item/30-min batch
│
├── setup/
│   ├── CONTEXT.md
│   ├── graph.py                     ← LangGraph graph, 6 phases
│   ├── state.py                     ← SetupState TypedDict
│   ├── checkpointer.py              ← langgraph-checkpoint-postgres
│   └── nodes/
│       ├── oauth.py                 ← Phase 1
│       ├── entity_config.py         ← Phase 2
│       ├── user_permission.py       ← Phase 3
│       ├── bulk_ingestion.py        ← Phase 4, rate limiter, supernode detection
│       ├── verification.py          ← Phase 5, adaptive + static synthetic fallback
│       └── webhook_activation.py    ← Phase 6
│
├── frontend/
│   ├── PRD.md                       ← UI/UX design document (to be written)
│   └── src/
│       └── (React components)
│
├── tests/
│   ├── CONTEXT.md
│   ├── test_normalizer.py
│   ├── test_rbac.py                 ← source_scope filter, Postgres-driven permissions
│   ├── test_linking.py              ← Tier A and Tier B edge creation, stop-word filter
│   └── test_retrieval.py
│
├── evaluation/
│   ├── CONTEXT.md
│   ├── test_questions.json          ← adaptive RAGAS test cases
│   └── run_ragas.py
│
└── data/
    ├── CONTEXT.md
    ├── mock/
    │   ├── slack/                   ← Gemini-generated JSON in korotovsky format
    │   └── jira/                    ← Apache Kafka Jira scraped tickets
    └── scripts/
        ├── scrape_apache_jira.py
        └── generate_slack_sessions.py
```

---

## 23. Interview Positioning

**One-sentence pitch:**
"Aletheia reconstructs your company's history — every incident, decision, and project thread — from Slack, Jira, and GitHub retroactively, with permissions inherited automatically from your source systems, running entirely on your own servers."

**Technical depth answer:**
"The retrieval pipeline is Hybrid GraphRAG — BM25 plus semantic search merged with Reciprocal Rank Fusion, Neo4j graph traversal with degree caps to prevent supernode OOM, reranked with a local cross-encoder. Confidence scoring uses IDF-weighted Jaccard with add-one smoothing and an engineering stop-word list to prevent generic vocabulary from polluting the entity pool. RBAC is Postgres-driven — we store only source_scope on Qdrant chunks and fetch user permissions from Postgres at query time, which means permission changes require a single Postgres row update rather than bulk vector re-indexing. Every link has a confidence score and a stated reason stored on the Neo4j edge."

**Differentiation answer:**
"Onyx stores permissions in vector payloads and applies query-time filtering — any permission change triggers bulk Qdrant updates and causes auth drift during re-indexing. We fetch permissions from Postgres and filter on source_scope, so permission changes are instant with no vector re-indexing. Supermemory infers relationships via LLM. We link deterministically with IDF-weighted Jaccard and store full audit trails. Nobody else does retrospective event reconstruction from historical data across Slack, Jira, and GitHub simultaneously, self-hosted, with deterministic auditable linking."

**X factor in one sentence:**
"Ask what happened with any service, person, or project — Aletheia reconstructs the full story across every system that touched it, and every connection she makes can be explained in plain English."

---

*This spec is the north star. Every implementation decision should map back to it. If a feature is not in this document, it is not in v1.*



## 24. Model Routing

The following modules contain invariants, security requirements, or scoring logic
where a silent wrong implementation causes hard-to-debug failures. Use Sonnet or
above for these files. GLM-5 handles everything else.

### Sonnet-required files

**ingestion/**
- `linker.py` — IDF-weighted Jaccard formula, add-one smoothing, bonus caps,
  Tier A/B threshold logic. A plausible-looking but wrong formula produces no
  errors, just bad linking.
- `entity_extractor.py` — normalisation function (lowercase + strip hyphens/
  underscores/spaces) must be byte-for-byte identical to query-time normalisation.
  Silent mismatch causes Event node lookup failure with no error message.

**retrieval/**
- `rbac.py` — RBAC gate must run before ANY retrieval. Wrong order is a security
  failure not a crash. GLM will get the logic right but may reorder for
  "cleanliness."
- `graph_expander.py` — degree cap of 50 edges per hop must be enforced in every
  Cypher query. Missing it causes Neo4j OOM under load with no warning at dev scale.

**storage/**
- `neo4j_client.py` — all Cypher traversal queries. Degree cap enforcement lives
  here. Also chunk_id index creation — missing it causes silent full graph scans.

### GLM-5 handles everything else
All connectors, normalizer, chunker, API routes, workers, frontend, setup phases
1/2/3/6, tests, seed data, Docker config.
