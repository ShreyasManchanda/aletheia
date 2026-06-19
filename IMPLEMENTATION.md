# Aletheia — Implementation Plan

> Living document. Update this file as tasks complete, decisions change, or blockers emerge.
> Current phase and next task should always be accurate.

**Current Phase:** 1 — Vertical Spine
**Next Task:** Set up Docker Compose with all four services running

---

## Phase 1 — Vertical Spine
*Goal: One Jira ticket flowing end-to-end. First cited answer returned from /ask.*

- [ ] `.gitignore` created — __pycache__, .venv, .env, __pycache__, *.pyc excluded
- [ ] `.env.example` created — template for all required env vars (JWT secret, DB URLs, API keys)
- [ ] `__init__.py` files created in all Python subdirectories
- [ ] Docker Compose running — Qdrant, Neo4j, Redis, Postgres all start with one command
- [ ] Postgres schema created — users, conversations, messages, permitted_scopes, scope_registry, ingestion_state, entity_document_frequency, settings, processed_webhooks
- [ ] Neo4j chunk_id index created on Document nodes
- [ ] BaseConnector abstract class written — bulk_pull(), normalize(), extract_cross_references()
- [ ] JiraConnector written — mcp-atlassian, fetches from Apache public Kafka Jira
- [ ] normalizer.py written — Jira → NormalizedChunk (19 fields)
- [ ] chunker.py written — Jira ticket as one chunk, splits at 512 tokens with 15% overlap
- [ ] entity_extractor.py written — admin YAML load, spaCy, stop-word filter, IDF tracking
- [ ] Qdrant client written — upsert with source_scope payload, basic vector search
- [ ] FastAPI skeleton — /ask and /ingest routes, JWT auth stub
- [ ] Basic retrieval — vector search only, no RBAC, no graph, no reranker
- [ ] First cited answer returned from /ask with Jira data

**Phase 1 complete when:** curl /ask returns a cited answer referencing a real Apache Kafka Jira ticket.

---

## Phase 2 — All Three Sources
*Goal: Slack, Jira, GitHub all ingesting. Webhooks live for Jira and GitHub.*

- [ ] aletheia-entities.yaml populated with Kafka vocabulary and student GitHub repo names
- [ ] SlackConnector written — korotovsky MCP + DEMO_MODE=true reads local JSON
- [ ] GitHubConnector written — official GitHub MCP, PRs + commits + issues
- [ ] chunker.py extended — Slack session chunking (30-min window), thread chunks, bot message chunks
- [ ] Semantic split detection added to Slack session chunker (cosine similarity threshold 0.4)
- [ ] GitHub normalizer written — GitHubPR, GitHubCommit, GitHubIssue subtypes
- [ ] Slack normalizer written — SlackSession, SlackThread, SlackBotMessage subtypes
- [ ] Slack 30-minute scheduled batch job running
- [ ] Webhook handlers written — Jira and GitHub to aletheia:webhooks stream
- [ ] ingestion_worker.py written — consumes aletheia:webhooks, 5-sec batch window
- [ ] Mock Slack JSON generated — 80-100 sessions in korotovsky format, cross-references to Kafka tickets
- [ ] Apache Kafka Jira data scraped — 500+ tickets in mock/jira/
- [ ] All three sources producing NormalizedChunks and storing in Qdrant

**Phase 2 complete when:** All three sources have data in Qdrant and /ask returns results from any source.

---

## Phase 3 — Neo4j and Linking
*Goal: Cross-source links exist. Event nodes created. Graph traversal returning results.*

- [ ] Neo4j client written — Document node creation for all subtypes
- [ ] linker.py written — Tier A regex extraction (Jira ID, GitHub closing keywords, general refs)
- [ ] linker.py extended — Tier B IDF-weighted Jaccard scoring (entity_score, temporal, author, project)
- [ ] IDF tracking working — entity_document_frequency updated on every ingest
- [ ] RELATED_TO edges created with full properties (confidence, signals, pass, reason)
- [ ] events/detector.py written — Event node creation from Tier A cross-references
- [ ] Async event title generation via Gemini Flash
- [ ] NEXT_SESSION edges created between adjacent Slack sessions
- [ ] SESSION_HAS_THREAD edges created where session contains thread parent
- [ ] High-volume channel detection — skip_session_linking flagged in scope_registry
- [ ] Neo4j graph traversal returning cross-source linked documents
- [ ] At least one Event node exists in graph linking Slack + Jira + GitHub documents

**Phase 3 complete when:** Ask "what happened with [entity]?" and get an answer drawing from multiple sources via graph traversal.

---

## Phase 4 — Permissions and RBAC
*Goal: Permission model live. Users scoped to their sources. RBAC tests passing.*

- [ ] Permission sync written — fetch Slack channel memberships and Jira project memberships
- [ ] permitted_scopes table populated for all users
- [ ] scope_registry populated with all channels, projects, repos and team labels
- [ ] RBAC gate written — fetch permitted_source_scopes from Postgres, build Qdrant filter
- [ ] RBAC gate wired into retrieval pipeline as first step before any Qdrant query
- [ ] Permission change webhook handling — member_joined/left_channel updates Postgres
- [ ] Fixture users created for testing — engineering_user, hr_user, admin_user
- [ ] test_rbac.py written — integration tests asserting users cannot retrieve outside their scopes
- [ ] Three-user demo scenario works end-to-end — same query, three different answers

**Phase 4 complete when:** HR user and engineering user get different answers to the same question. test_rbac.py passes.

---

## Phase 5 — Full Retrieval Pipeline
*Goal: Production-quality retrieval. Event reconstruction working. Classifier routing correctly.*

- [ ] Query classifier written — rule-based Jira/GitHub pattern detection first pass
- [ ] Query classifier extended — Gemini Flash second pass for event vs factual vs general
- [ ] Hybrid search written — BM25 + dense vector parallel, RRF merge
- [ ] Graph expansion written — 1 hop non-event, 1-2 hops event, degree cap 50
- [ ] Graceful degradation confirmed — zero neighbors falls through to hybrid results without error
- [ ] Cross-encoder reranker wired — local model, top-k capped at 10
- [ ] Context assembler written — grouped by source_doc_id, ordered by chunk_index
- [ ] events/reconstructor.py written — event query path, Neo4j lookup, timeline assembly
- [ ] Entity normalisation shared function confirmed identical in ingestion and retrieval
- [ ] Full pipeline returns cited answers with inline source references

**Phase 5 complete when:** Event query returns a chronological timeline. Factual query returns a direct cited answer. Both use the correct retrieval path.

---

## Phase 6 — Pass 2, Workers, LangGraph Setup
*Goal: Async linking live. Setup wizard works end-to-end. System fully installable.*

- [ ] linking_worker.py written — consumes aletheia:linking, 50-item/30-min batch
- [ ] Option D structured representations built correctly — 100 tokens/chunk
- [ ] Gemini Flash batch call for Pass 2 semantic linking
- [ ] Pass 2 RELATED_TO edges created at 0.75 threshold with pass: 2 property
- [ ] Pass 2 never overwrites Pass 1 edges — uses max() on conflict
- [ ] LangGraph setup graph written — graph.py, state.py, checkpointer.py
- [ ] All 6 phase nodes implemented — oauth, entity_config, user_permission, bulk_ingestion, verification, webhook_activation
- [ ] Phase 5 static synthetic fallback working for empty corpus
- [ ] /health endpoint accurate and called at each phase transition
- [ ] LangGraph checkpointer persisting state — setup resumable after interruption
- [ ] Full setup flow tested end-to-end from clean state

**Phase 6 complete when:** Fresh Docker environment runs setup wizard to completion. System is live and ingesting.

---

## Phase 7 — Evaluation, Polish, Demo Prep
*Goal: Measured retrieval quality. Clean repo. Recordable demo.*

- [ ] RAGAS evaluation runner written — adaptive test question generation from ingested content
- [ ] 25-30 test questions generated covering event, factual, and cross-source query types
- [ ] RAGAS baseline scores recorded
- [ ] Retrieval iterated based on scores — at least one measurable improvement documented
- [ ] Final RAGAS scores published in README
- [ ] README written — one-command Docker setup, architecture diagram, score table
- [ ] Demo data finalised — all cross-references verified, Event nodes confirmed in graph
- [ ] Demo script confirmed — three-user scenario works end-to-end with real data
- [ ] Demo video recorded
- [ ] Repo clean — no debug code, no TODO comments left unaddressed

**Phase 7 complete when:** Someone can clone the repo, run docker compose up, and reproduce the three-user demo.

---

## Decisions Log
*Record any decisions made during build that deviate from or extend the spec.*

| Date | Decision | Reason |
|------|----------|--------|
| — | — | — |

---

## Blockers
*Active blockers that need resolution before proceeding.*

None currently.

---

## Notes
*Anything worth remembering that doesn't fit elsewhere.*

- Pre-commit hook installed at `.githooks/pre-commit` — runs on every commit. Enforces IMPLEMENTATION.md updates, AGENTS.md <200 lines, ALETHEIA_SPEC.md approval gate, and RBAC invariant in retrieval/ files. Helper script at `scripts/complete-task.ps1` for automated task completion.
- Hook config: `git config core.hooksPath .githooks` (already set in this repo)
- korotovsky Slack MCP output format must be read before writing Slack normalizer
- Mock Slack JSON must reference GitHub issue numbers not commit SHAs
- Entity normalisation function lives in ingestion/normalizer.py — import it everywhere, never reimplement
- aletheia-entities.yaml must be populated before first ingestion run
- chunk_id index on Neo4j Document nodes must exist before Phase 3 writes
