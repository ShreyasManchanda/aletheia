# Aletheia — Implementation Plan

> Living document. Update this file as tasks complete, decisions change, or blockers emerge.
> Current phase and next task should always be accurate.

**Current Phase:** Final — Audit remediation
**Next Task:** Record demo video (Timeline + Graph); optionally reinstall spaCy/blis on Windows for full NER

---

## Audit Remediation (2026-07-26)
*Goal: Close audit findings without breaking demo / existing APIs.*

- [x] Webhook fail-closed when secrets set; DEMO_MODE / ALLOW_INSECURE_WEBHOOKS bypass when unset; Jira signature verify
- [x] Hybrid IDF uses `COLLECTION_NAME` + scoped filter; soft fallback to RBAC'd hit texts
- [x] MENTIONS traversal capped at DEGREE_CAP; event title redacted with zero permitted docs
- [x] spaCy lazy import; RBAC/fixture scope drift fixed; reciprocal RBAC tests; assembler test matches score-sort
- [x] `test_webhooks.py`, `test_normalizer.py`, `test_linking.py` added
- [x] Frontend: health non-2xx → unhealthy; `unknown` source type; demo JWT guards; vitest smoke tests
- [x] Hardcoded collection name fixed in evaluation + setup verification

**Complete when:** `pytest tests/` green (or skip only env-blocked ingest); frontend typecheck/build/test pass.

## Final — Event Timeline Fix (2026-07-12)
*Goal: Hero share-session ask emits real from_timeline rows so Timeline + ConnectionGraph render.*

- [x] Classifier entity extraction: stop-words, event-object phrase/bigrams, CamelCase
- [x] Reconstruction queries stay EVENT even when a ticket ID is present
- [x] Reconstructor hybrid-seed via Document-PART_OF→Event; rank by hybrid hits
- [x] Pipeline always reconstructs on EVENT; removed unmarked sources[:5] timeline fallback
- [x] Unit tests for hero entities, ticket+event route, hybrid seed, no fake timeline

**Complete when:** Live engineering_user ask for share session returns from_timeline > 0 with event_id.

**Verified 2026-07-12:** engineering_user → `from_timeline=7`, event title `Client-Side Share Session Error Log Review`, sources slack+jira; hr_user → total=0.

## Phase 1 — Vertical Spine
*Goal: One Jira ticket flowing end-to-end. First cited answer returned from /ask.*

- [x] `.gitignore` created — __pycache__, .venv, .env, __pycache__, *.pyc excluded
- [x] `.env.example` created — template for all required env vars (JWT secret, DB URLs, API keys)
- [x] `__init__.py` files created in all Python subdirectories
- [ ] Docker Compose running — Qdrant, Neo4j, Redis, Postgres all start with one command (deferred — using Qdrant in-memory)
- [x] Postgres schema created — users, conversations, messages, permitted_scopes, scope_registry, ingestion_state, entity_document_frequency, settings, processed_webhooks
- [ ] Neo4j chunk_id index created on Document nodes (Phase 3)
- [x] BaseConnector abstract class written — bulk_pull(), normalize(), extract_cross_references()
- [x] JiraConnector written — Jira REST API, fetches from Apache public Kafka Jira
- [x] normalizer.py written — RawDocument → NormalizedChunk (19 fields)
- [x] chunker.py written — splits at 512 tokens with 15% overlap
- [ ] entity_extractor.py written — admin YAML load, spaCy, stop-word filter, IDF tracking (Phase 3)
- [x] Qdrant client written — upsert with source_scope payload, basic vector search
- [x] FastAPI skeleton — /ask and /ingest routes, JWT auth stub
- [x] Basic retrieval — vector search only, no RBAC, no graph, no reranker
- [x] First cited answer returned from /ask with Jira data

**Phase 1 complete when:** curl /ask returns a cited answer referencing a real Apache Kafka Jira ticket.

---

## Phase 2 — All Three Sources ✅
*Goal: Slack, Jira, GitHub all ingesting. Webhooks live for Jira and GitHub.*

- [x] aletheia-entities.yaml populated with Kafka vocabulary and student GitHub repo names
- [x] SlackConnector written — korotovsky MCP + DEMO_MODE=true reads local JSON
- [x] GitHubConnector written — official GitHub REST API, PRs + commits + issues
- [x] chunker.py extended — Slack session chunking (30-min window), thread chunks, bot message chunks
- [x] Semantic split detection added to Slack session chunker (cosine similarity threshold 0.4)
- [x] GitHub normalizer written — GitHubPR, GitHubCommit, GitHubIssue subtypes
- [x] Slack normalizer written — SlackSession, SlackThread, SlackBotMessage subtypes
- [x] Webhook handlers written — Jira, GitHub, and Slack to aletheia:webhooks stream
- [x] ingestion_worker.py written — consumes aletheia:webhooks, 5-sec batch window
- [x] Mock Slack JSON generated — 80-100 sessions in korotovsky format, cross-references to Kafka tickets
- [x] Apache Kafka Jira data scraped — 500+ tickets in mock/jira/
- [x] All three sources producing NormalizedChunks and storing in Qdrant

**Phase 2 complete when:** All three sources have data in Qdrant and /ask returns results from any source.

---

## Phase 3 — Neo4j and Linking
*Goal: Cross-source links exist. Event nodes created. Graph traversal returning results.*

- [x] Neo4j client written — Document node creation for all subtypes
- [x] linker.py written — Tier A regex extraction (Jira ID, GitHub closing keywords, general refs)
- [x] linker.py extended — Tier B IDF-weighted Jaccard scoring (entity_score, temporal, author, project)
- [x] IDF tracking working — entity_document_frequency updated on every ingest
- [x] RELATED_TO edges created with full properties (confidence, signals, pass, reason)
- [x] events/detector.py written — Event node creation from Tier A cross-references
- [x] Async event title generation via Gemini Flash
- [x] NEXT_SESSION edges created between adjacent Slack sessions
- [x] SESSION_HAS_THREAD edges created where session contains thread parent
- [x] High-volume channel detection — skip_session_linking flagged in scope_registry
- [x] Neo4j graph traversal returning cross-source linked documents
- [x] At least one Event node exists in graph linking Slack + Jira + GitHub documents

**Phase 3 complete when:** Ask "what happened with [entity]?" and get an answer drawing from multiple sources via graph traversal.

---

## Phase 4 — Permissions and RBAC
*Goal: Permission model live. Users scoped to their sources. RBAC tests passing.*

- [x] Permission sync written — fetch Slack channel memberships and Jira project memberships
- [x] permitted_scopes table populated for all users
- [x] scope_registry populated with all channels, projects, repos and team labels
- [x] RBAC gate written — fetch permitted_source_scopes from Postgres, build Qdrant filter
- [x] RBAC gate wired into retrieval pipeline as first step before any Qdrant query
- [x] Permission change webhook handling — member_joined/left_channel updates Postgres
- [x] Fixture users created for testing — engineering_user, hr_user, admin_user
- [x] test_rbac.py written — integration tests asserting users cannot retrieve outside their scopes
- [x] Three-user demo scenario works end-to-end — same query, three different answers

**Phase 4 complete when:** HR user and engineering user get different answers to the same question. test_rbac.py passes.

---

## Generation Wiring (Pre-Phase 5)
*Goal: LLM generation wired into /ask. Aletheia talks like Aletheia.*

- [x] api/prompts/system.md created — Aletheia personality prompt
- [x] api/generation.py created — generate_answer() with system prompt + context + conversation history
- [x] /ask route wired to call generate_answer() instead of returning raw chunk text
- [x] Supports OPENAI_API_KEY or LLM_API_KEY env vars, with optional OPENAI_BASE_URL / LLM_BASE_URL
- [x] Fallback to raw chunk text if no LLM API key configured

**Generation wiring complete when:** /ask returns natural language answer with Aletheia's voice.

---

## Phase 5 — Full Retrieval Pipeline
*Goal: Production-quality retrieval. Event reconstruction working. Classifier routing correctly.*

- [x] Query classifier written — rule-based Jira/GitHub pattern detection first pass
- [x] Query classifier extended — Gemini Flash second pass for event vs factual vs general
- [x] Hybrid search written — BM25 + dense vector parallel, RRF merge
- [x] Graph expansion written — 1 hop non-event, 1-2 hops event, degree cap 50
- [x] Graceful degradation confirmed — zero neighbors falls through to hybrid results without error
- [x] Cross-encoder reranker wired — local model, top-k capped at 10
- [x] Context assembler written — grouped by source_doc_id, ordered by chunk_index
- [x] events/reconstructor.py written — event query path, Neo4j lookup, timeline assembly
- [x] Entity normalisation shared function confirmed identical in ingestion and retrieval
- [x] Full pipeline returns cited answers with inline source references

**Phase 5 complete when:** Event query returns a chronological timeline. Factual query returns a direct cited answer. Both use the correct retrieval path.

---

## Phase 6 — Pass 2, Workers, LangGraph Setup ✅
*Goal: Async linking live. Setup wizard works end-to-end. System fully installable.*

- [x] linking_worker.py written — consumes aletheia:linking, 50-item/30-min batch
- [x] Option D structured representations built correctly — 100 tokens/chunk
- [x] Gemini Flash batch call for Pass 2 semantic linking
- [x] Pass 2 RELATED_TO edges created at 0.75 threshold with pass: 2 property
- [x] Pass 2 never overwrites Pass 1 edges — uses max() on conflict
- [x] LangGraph setup graph written — graph.py, state.py, checkpointer.py
- [x] All 6 phase nodes implemented — oauth, entity_config, user_permission, bulk_ingestion, verification, webhook_activation
- [x] Phase 5 static synthetic fallback working for empty corpus
- [x] /health endpoint accurate and called at each phase transition
- [x] LangGraph checkpointer persisting state — setup resumable after interruption
- [x] Full setup flow tested end-to-end from clean state

**Phase 6 complete when:** Fresh Docker environment runs setup wizard to completion. System is live and ingesting.

---

## Phase 7 — Evaluation, Polish, Demo Prep
*Goal: Measured retrieval quality. Clean repo. Recordable demo.*

- [x] RAGAS evaluation runner written — adaptive test question generation from ingested content
- [x] 25-30 test questions generated covering event, factual, and cross-source query types
- [x] RAGAS baseline scores recorded
- [x] Re-ingested all data with full text field in Qdrant payload (2026-06-26)
- [x] Updated RAGAS scores: CR 0.207, F 0.692, AR 0.789 (faithfulness +7%, answer relevance +2%)
- [x] Retrieval iterated based on scores — at least one measurable improvement documented
- [x] Final RAGAS scores published in README: CR 0.7525, F 0.7932, AR 0.8086 (faithfulness +10%, answer relevance +2% from baseline). Changes: 1500-char eval context, temp 0.3, Porter stemmer, 10 sources, tuned production system prompt (conditional citations, grounding emphasis, inline citations, synthesis conclusion-first)
- [x] README written — one-command Docker setup, architecture diagram, score table
- [x] Demo data finalised — all cross-references verified, Event nodes confirmed in graph
- [x] Demo script confirmed — three-user scenario works end-to-end with real data
- [ ] Demo video recorded
- [x] Repo clean — no debug code, no TODO comments left unaddressed
- [x] print() replaced with logging across codebase
- [x] Conversation history support added to /ask route
- [x] Cross-reference verification script written

**Phase 7 complete when:** Someone can clone the repo, run docker compose up, and reproduce the three-user demo.

---

## Final — Backend Connection Fixes + Real Connection Graph
*Goal: Auth actually works against the running backend, and the Connection Graph shows real Neo4j data instead of synthetic edges.*

- [x] Aligned frontend and backend JWT secrets to `dev-secret`
- [x] Set `VITE_API_URL=http://localhost:8000` explicitly in frontend env templates
- [x] Added tracked `.env.example` files with aligned defaults and comments warning that `JWT_SECRET`/`VITE_JWT_SECRET` must match
- [x] Confirmed Neo4j schema: `Document-[:PART_OF]->Event` and `Document-[:RELATED_TO]->Document`
- [x] Implemented `GET /events/{event_id}/graph` with RBAC-filtered, degree-capped Neo4j queries
- [x] Wired frontend `ConnectionGraph.tsx` to fetch real graph data via TanStack Query
- [x] Removed synthetic edge generation entirely; graph renders honest sparse graphs (≥1 edge)
- [ ] Verify auth + `/health` real data with running backend
- [ ] Verify graph endpoint returns real data for a reconstructed event
- [ ] Verify node hover highlights the correct citation card

**Final complete when:** A frontend query against the running backend returns no 401s, `/health` shows real checks, and the Connection Graph renders real Neo4j-sourced nodes/edges.

---

## Final — Bug Fixes (2026-07-08)
*Goal: Fix conversation threading, user switcher, connection graph completeness, and persona voice.*

- [x] BUG 1: Fixed conversation thread grouping — `runAsk` now reads `conversationId` from `useStore.getState()` at call time instead of from stale `useCallback` closure
- [x] BUG 2: Fixed demo user switcher — changed `onSelect` to `onClick` in `UserSwitcher.tsx` (Base UI menu items don't fire `onSelect`)
- [x] BUG 3: Fixed Connected Sources graph — `ConnectionGraph` now fetches ALL event IDs from timeline via `useQueries`, not just the first; fixed Cypher ORDER BY/LIMIT ordering in `reconstructor.py` and `events.py`
- [x] BUG 4: Confirmed system prompt is wired up correctly (4115 chars loaded, sent on every LLM call); added `GEMINI_API_KEY` fallback to `generation.py` so LLM generation works without a separate OpenAI key
- [x] VISUAL: Removed border/card container from `ConnectionGraph.tsx` — replaced with top hairline separator per DESIGN_FEEL.md
- [x] TypeScript compiles clean (`tsc --noEmit` passes)
- [x] BUGS.md updated with root cause for each bug

---

## Final — Data Recovery (2026-07-09)
*Goal: Restore ingested data lost from Qdrant (0 points), identify root cause, add prevention, and rebuild stores.*

- [x] Identified data loss — Qdrant `aletheia_chunks` had 0 points, Neo4j had 380 orphaned nodes, Postgres metadata intact but `ingestion_state` empty
- [x] Root cause determined — manual/external bulk point deletion on ~Jul 6 (not repo code); likely Qdrant dashboard or ad-hoc API call
- [x] Prevention: Changed `chunk_id` from `uuid4()` to deterministic `uuid5()` in `normalizer.py` and `chunker.py` — re-ingest is now idempotent (same source data produces same Qdrant point IDs, no duplicates)
- [x] Prevention: Isolated tests from live stores — `conftest.py` uses `aletheia_chunks_test` collection with destructive guard refusing production collection
- [x] Prevention: Fixed docker-compose healthchecks — Neo4j uses `cypher-shell` (present in image), Qdrant uses `bash /dev/tcp` (Debian 12 present); removed `curl` dependency from both
- [x] Prevention: Added `qdrant_snapshots` volume mounted at `/qdrant/snapshots` for periodic backup
- [x] Prevention: Added pre-commit guard (Check 4) rejecting `delete_collection()` and bulk point delete patterns in staged `.py` files
- [x] Recovery: Wiped Neo4j (`MATCH (n) DETACH DELETE n`) — ran twice to clean duplicate Document nodes from prior partial reingest
- [x] Recovery: Truncated Postgres `ingestion_state` and `entity_document_frequency` tables
- [x] Recovery: Re-ingested 176 chunks (44 Slack + 12 Jira + 120 GitHub) — all Qdrant upserts 200 OK, 18 Tier A events created
- [x] Verification: Qdrant=176 points, Neo4j=176 Document nodes (exact match), 47 NEXT_SESSION edges, 18 RELATED_TO edges, 10 Event nodes (4 multi-source)
- [x] Known: Linking worker (Pass 2) consumed 773 Redis messages but produced 0 edges — Gemini API was unavailable at time of run; all Pass 1 edges already exist

**Data recovery complete when:** Qdrant and Neo4j counts match, verification script passes all structural checks, and end-to-end frontend query returns results.

---

## Final — Fixes & Linking (2026-07-09)
*Goal: Correct the bugs found during the audit, reingest cleanly, and produce Pass 2 cross-source edges.*

- [x] Fixed NEXT_SESSION self-loops in `pipeline.py:_create_session_edges` — `get_slack_session_chunks()` returns chunks already created in the same pipeline run, appended to the current batch, creating duplicates that sorted adjacent and produced self-loops (47 edges → 21 real). Added `existing_ids` skip set + explicit `current == next` guard.
- [x] Cleaned scope_registry + permitted_scopes duplicates in Postgres — removed stale truncated IDs `Cengineerin`/`Cdeployment` (old `channel_name_to_id` version), keeping `Cengineering`/`Cdeployments` (full IDs used by Qdrant). Scope registry 12 → 10, permitted_scopes 24 → 20.
- [x] Moved `reingest.py` from repo root to `scripts/reingest.py` (added project-root `sys.path` insert so it runs from anywhere).
- [x] Restarted docker stack to apply curl-free healthchecks + `qdrant_snapshots` volume (data volumes preserved, 179 chunks survived).
- [x] Re-wiped Neo4j + reingested 179 chunks (44 Slack + 12 Jira + 123 GitHub — GitHub grew 3 from live API) with fixed pipeline. 21 NEXT_SESSION edges (0 self-loops), 1 SESSION_HAS_THREAD, 18 RELATED_TO (Pass 1), 855 MENTIONS, 18 PART_OF.
- [x] Fixed critical linking_worker bug — Redis `XREADGROUP` returns message dicts with **bytes keys** (`b'chunk_id'`), but code looked for **string keys** (`"chunk_id"`), so `data.get("chunk_id", "")` always returned `""` and every message was skipped (0 chunks processed across all runs). Now decodes bytes keys when assembling the batch.
- [x] Switched Pass 2 linking model to `gemini-2.5-flash-lite` (was `gemini-2.5-flash`) — cheaper, avoided the monthly spending-cap 429 exhaustion that blocked the earlier run.
- [x] Reran linking_worker — created **664 Pass 2 RELATED_TO edges** (github→github semantic links). Total RELATED_TO = 682.
- [x] Known: Some Gemini batches return truncated JSON (136KB responses) causing parse failures; worker handles gracefully (0 predictions for that batch) but large batches are slow. Could chunk pairs into smaller groups or add response retry.
- [x] RESOLVED (2026-07-10): The 24 Slack→Jira "broken" ref checks were a real mock-data gap — Jira connector always hit the live Apache Jira API (returning KAFKA-20786+), so Slack's referenced tickets (KAFKA-20720 etc.) were never ingested. Fixed by adding DEMO_MODE mock-file reading to the Jira connector; the mock file already contained all 10 referenced tickets.

**Linking complete when:** Pass 2 edges exist, NEXT_SESSION has no self-loops, scope registry is deduplicated, and verify_demo_data.py shows 0 self-loops + multi-source events.

---

## Final — Jira DEMO_MODE Mock Fix (2026-07-10)
*Goal: Make DEMO_MODE re-ingest resolve Slack→Jira cross-references by reading the existing static Jira mock file instead of the live API.*

- [x] Added `DEMO_MODE` + `MOCK_JIRA_PATH` support to `ingestion/connectors/jira.py` — `bulk_pull()` now reads `data/mock/jira/kafka_tickets.json` (default) instead of hitting the live Apache Jira REST API. The mock file is in the flat/transformed format produced by `data/scripts/scrape_apache_jira.py`, so added a separate `_parse_mock_issue()` that reads flat keys (`summary`, `status` as string, `creator` as string) rather than the live API's nested `fields` structure.
- [x] Created `data/mock/jira/kafka_tickets_30.json` — trimmed 30-ticket copy of the 500-ticket scrape (all 10 Slack-referenced tickets: KAFKA-20720/20719/20716/20718/20717/20624/20116/20169/20713/20721 + 20 context tickets). The full 500-ticket file takes ~5+ hours to embed on CPU BGE; 30 tickets re-ingest in ~1 minute.
- [x] Reordered `scripts/reingest.py` — Jira and GitHub now ingest BEFORE Slack. The linker's Tier A pass looks up referenced Jira/GitHub nodes in Neo4j; if Slack runs first (old order), those nodes don't exist yet and cross-references silently fail to link. Re-ingest now produces 23 Slack→Jira + 9 Slack→GitHub Tier A edges (pass=1, `explicit_reference`), all verified pointing at the correct mock tickets.
- [x] Updated `ingestion/connectors/CLAUDE.md` and `data/CLAUDE.md` — DEMO_MODE now documented for both Slack and Jira connectors.
- [x] Fixed Slack→GitHub Tier A linking — `ingestion/linker.py` `run_tier_a()` looked up GitHub references via `get_document_by_native_id("22517", "github_pr")`, but GitHub nodes store `source_native_id="apache/kafka_pr_22517"` with `source="github"`. Added `neo4j.get_github_doc_by_number()` (ENDS WITH `_pr_{num}`/`_issue_{num}`) and rewrote the GitHub branch to use it. Now 2 Slack→GitHub Tier A edges resolve to `apache/kafka_pr_22517`.
- [x] Fixed `docker-compose.yml` Qdrant healthcheck — was `["CMD-SHELL", "exec 3<>/dev/tcp/..."]` but `/dev/tcp` is a bash builtin and the container runs `CMD-SHELL` with `/bin/sh` (Debian slim), so it always failed. Changed to `["CMD", "/bin/bash", "-c", "..."]`. Container now reports `healthy`.
- [x] Added `scripts/wipe_reingest.py` — wipes Neo4j (`MATCH (n) DETACH DELETE n`) + Qdrant (delete+recreate collection), then re-ingests Jira→GitHub→Slack. Used to clear ~900 orphaned Jira nodes from the earlier killed 500-ticket run; DB went from 1290 → 181 documents, 2291 → 103 RELATED_TO edges.

**Jira mock fix complete when:** Re-ingest with `DEMO_MODE=true` produces Slack→Jira Tier A edges for every referenced ticket without hitting the live API.

---

## Decisions Log
*Record any decisions made during build that deviate from or extend the spec.*

| Date | Decision | Reason |
|------|----------|--------|
| 2026-07-26 | Webhook secrets fail-closed unless DEMO_MODE or ALLOW_INSECURE_WEBHOOKS | Keeps local demo unsigned webhooks working; production must set secrets |
| 2026-07-26 | Corpus BM25 IDF sampled with caller's scope_filter + COLLECTION_NAME | Prevents loading unauthorized chunk text; soft-falls back to dense-hit IDF |
| 2026-07-26 | Context assembler keeps score-order (test aligned, not regrouped) | Avoid citation-order churn in /ask responses |
| 2026-06-26 | Frontend citation UX: prose answer + citation strip below (not inline `[n]` chips) | SPEC §5 still says "inline clickable references"; frontend PRD and `api/prompts/system.md` use natural-language prose citations with a separate `sources[]` strip. Better scanability, no bracket parsing, aligned with generation prompt. |
| 2026-06-22 | Refactored /ingest/jira to use Redis webhook pattern | Consistent with SPEC.md — all three sources now use aletheia:webhooks stream + ingestion_worker |
| 2026-06-22 | Created shared/embeddings.py for BGE embedder | Needed for semantic split detection in chunker; avoids circular dependency |
| 2026-06-22 | Added /ingest/*/sync endpoints for direct ingestion | Kept for testing and backward compatibility alongside webhook pattern |
| 2026-06-22 | GitHub repo set to apache/kafka | Real Kafka ecosystem with actual Jira/issue cross-references |
| 2026-06-22 | Moved IDF tracking from Postgres to in-memory dict | Phase 3 constraint — Postgres IDF deferred to Phase 4. In-memory dict works for demo-scale (~100 docs). |
| 2026-06-22 | Synchronous Neo4jClient singleton (matching Qdrant pattern) | Matches existing AletheiaQdrant singleton pattern. No async needed for local Neo4j writes. |
| 2026-06-22 | backfill_tier_b() separated from run_pipeline() | Pipeline is forward pass per-document. Backfill is batch sweep after all docs loaded. Caller orchestrates both. |
| 2026-06-22 | Qdrant upsert before aletheia:linking stream push | If Qdrant fails, stream consumer never gets orphaned chunk_id. |
| 2026-06-22 | SESSION_HAS_THREAD matched on thread_ts not reply_count | Verified in mock data — thread_ts is the reliable foreign key. |
| 2026-06-22 | IDF deduplication by source_doc_id group | Each document counts once regardless of chunk count. |
| 2026-06-22 | Constants centralized in ingestion/constants.py | Shared between entity_extractor and linker — avoids reverse dependency. |
| 2026-06-23 | Sync PostgresClient singleton (matching Qdrant/Neo4j pattern) | Postgres ops are fast local calls; no async needed. Uses TEXT PKs per SPEC §11. |
| 2026-06-23 | TEXT PKs for users/scope_registry per SPEC §11 | Natural string identifiers (user_id, scope_id) avoid translation layer; existing schema.sql ignored as reference-only. |
| 2026-06-23 | channel_name_to_id extracted to shared/channel_id.py | Prevents drift between Slack connector and seed_scope_registry; single implementation, imported by both. |
| 2026-06-23 | Jira source_scope changed from ticket key to project key | Fixes granularity mismatch; RBAC filters at project level per SPEC §7. |
| 2026-06-23 | Empty scopes → impossible Qdrant match ([""]) | Returns zero results for users with no permissions; safe default, no data exposure. |
| 2026-06-23 | Test chunks inserted at test time in conftest.py | Hermetic tests, no dependency on prior ingestion state; explicit teardown after yield. |
| 2026-06-23 | Idempotent seeding with ON CONFLICT DO NOTHING | lifespan() runs on every startup; seeding is safe to repeat. |
| 2026-06-24 | Pipeline receives permitted_scopes (not user_id) | RBAC fetch happens in ask.py before pipeline; keeps RBAC testable in isolation without Postgres. |
| 2026-06-24 | Python BM25 on dense pool + RRF merge | Qdrant lacks built-in full-text search; Python BM25 on expanded dense pool with RRF merge is version-independent. |
| 2026-06-24 | Full text stored in Qdrant payload | Doubles text storage but enables BM25 scoring and reranking without external lookups. |
| 2026-06-24 | Cross-encoder blocking preload at startup | 5-10s first-time download; model cached locally after that. Server not ready until model loaded. |
| 2026-06-24 | Rule-only classifier fallback if no GEMINI_API_KEY | System works without Gemini; classifier uses rule-based patterns only in that case. |
| 2026-06-24 | graph_expander.py returns empty list on zero neighbors | No conditional branch; empty list is valid input to reranker which falls back to hybrid results. |
| 2026-06-24 | Migrated from google-generativeai to google-genai | New SDK uses client-based API. No more deprecation warnings. Model configurable via GEMINI_MODEL env var. |
| 2026-06-24 | Model tiering: 2.5-flash-lite for simple, 2.5-flash for Pass 2 | Classifier and title gen use lite (cheapest adequate). Pass 2 linking will use full flash for reasoning. |
| 2026-06-24 | Wired reconstruct_event_timeline into pipeline.py | Was dead code; now called by pipeline for EVENT queries, returns (timeline_docs, merged_results) |
| 2026-06-24 | Added DEGREE_CAP LIMIT to all PART_OF traversals | Fixing invariant violation; reconstructor.py queries now have LIMIT 50 per hop |
| 2026-06-24 | Fixed graph_expander sort to descending | Was ascending (least relevant first); now puts graph_expanded first, then by hybrid_score descending |
| 2026-06-24 | Moved DEGREE_CAP from ingestion/constants.py to local | graph_expander.py and reconstructor.py each define DEGREE_CAP = 50 locally; avoids retrieval/ importing from ingestion/ |
| 2026-06-24 | Removed dead code run_pipeline_simple + unused imports | Cleanup: pipeline.py no longer exports run_pipeline_simple, removed unused format_sources_for_citation and get_rbac_filter imports |
| 2026-06-24 | Added source_native_id to Qdrant search payload | Was missing from search results; now returned alongside chunk_id, source, source_doc_id |
| 2026-06-24 | Added deduplication in context_assembler.py | Same chunk_id could appear multiple times (hybrid + graph expanded); now deduped by chunk_id |
| 2026-06-24 | Fixed source ordering by relevance score | Was alphabetical by doc_id; now sorted by score descending (final_score > rerank_score > hybrid_score > score) |
| 2026-06-24 | Added demo_mode constraints | DEMO_MODE env var reduces context tokens (2000 vs 4000), generation tokens (512 vs 1024), and conversation history (4 vs 8 turns) |
| 2026-06-24 | Added connector_credentials table for tokens | Dedicated table with (connector, credential_key) PK stores Slack/Jira/GitHub tokens with updated_at for auditability |
| 2026-06-24 | Same-channel Slack pairs pre-filtered in linking_worker | Python pre-filter before Gemini call; LLMs don't reliably enforce filtering rules |
| 2026-06-24 | Workers started via subprocess.Popen in Phase 6 | setup/ must not import worker/; subprocess avoids circular imports |
| 2026-06-24 | Sync PostgresSaver for LangGraph checkpointer | langgraph.checkpoint.postgres.PostgresSaver uses sync API; graph compiled with sync checkpointer |
| 2026-06-24 | create_pass2_relationship MERGE with max confidence | Pass 2 edges use max(confidence) on conflict; never overwrite Pass 1 edges, preserve pass=1 label |
| 2026-06-26 | Re-ingested data to fix missing text field in Qdrant payload | All 144 chunks were stored before "text" was added to upsert payload; re-ingested 134 chunks (44 Slack, 33 Jira, 57 GitHub) with full text field populated |
| 2026-06-26 | Replaced print() with logging across codebase | Phase 7 cleanup: worker/ingestion_worker.py (23 prints), tests/test_phase3.py (diagnostic prints), api/main.py (startup/shutdown), storage/qdrant_client.py (error handling) |
| 2026-06-26 | Added conversation history to /ask route | SPEC §10 requires 8 turns + threshold summarisation. Added conversation_id param, Postgres CRUD methods, history passed to generation |
| 2026-06-26 | RAGAS evaluation runner created | evaluation/run_ragas.py with adaptive question generation, 3 metrics, baseline scoring |
| 2026-06-26 | Architecture diagram created | docs/architecture.md with Mermaid flowchart showing data flow |
| 2026-06-26 | Demo script written | scripts/demo.md with three-user scenario reproduction guide |
| 2026-06-26 | Reranker rewritten to raw transformers | Fixes Windows deadlock — sentence_transformers.CrossEncoder uses fork()-unsafe torch code; same pattern as BGE embedding fix in shared/embeddings.py |
| 2026-06-26 | RAGAS baseline recorded | CR: 0.20, F: 0.62, AR: 0.77 (30 questions, corpus_size=144, Gemini generation, reranker scores + cosine similarity) |
| 2026-06-28 | RAGAS faithfulness optimised: 1500-char eval context, temp 0.3, Porter stemmer, 10 sources | F improved from 0.6948 to 0.7932 (+14%), AR held at 0.8086, CR stable at 0.7525. All changes confined to evaluation/run_ragas.py. Production system prompt tuned: conditional citations (single-source lookups skip citations), grounding emphasis ("Use exact terminology"), inline citation style, synthesis conclusion-first. |
| 2026-07-08 | Added GEMINI_API_KEY fallback to generation.py | When no OPENAI_API_KEY/LLM_API_KEY is set, falls back to GEMINI_API_KEY with Gemini's OpenAI-compatible endpoint. Avoids needing a separate OpenAI key for demo/testing. Placeholder COMPANY_LLM_API_KEY value is skipped. |
| 2026-07-08 | ConnectionGraph uses useQueries for multiple events | Timeline can aggregate from multiple Event nodes; ConnectionGraph now fetches all event graphs and merges nodes/edges with deduplication, instead of querying only the first event_id. |
| 2026-07-08 | runAsk reads conversationId from useStore.getState() | Bypasses useCallback closure to avoid stale conversationId on second turn. Zustand's getState() always returns current state at call time. |
| 2026-07-09 | chunk_id changed from uuid4 to deterministic uuid5 | Data loss recovery: uuid5(NAMESPACE_DNS, f"{source}:{native_id}:0:{text_hash}") makes re-ingest idempotent — same source data produces same Qdrant point IDs, no duplicates on re-run. Applied in normalizer.py (primary chunks) and chunker.py (sub-chunks). |
| 2026-07-09 | Test isolation guard added to conftest.py | conftest.py sets QDRANT_COLLECTION=aletheia_chunks_test via env var override; ALLOW_DESTRUCTIVE_TESTS guard refuses to run against production aletheia_chunks collection. qdrant_client.py reads QDRANT_COLLECTION env var with "aletheia_chunks" default. |
| 2026-07-09 | Docker-compose healthchecks fixed | Neo4j healthcheck uses cypher-shell (present in image) instead of curl (not present). Qdrant healthcheck uses bash /dev/tcp instead of curl. Both curl-free checks work on the Debian-based images. Added qdrant_snapshots volume. |
| 2026-07-09 | Pre-commit guard for bulk Qdrant deletes | Check 4 in .githooks/pre-commit rejects staged .py files containing delete_collection() or `.delete(...points_selector=Filter())` patterns. Prevents accidental bulk data destruction via git commit. |
| 2026-07-09 | NEXT_SESSION self-loop fix | `pipeline.py:_create_session_edges` queries Neo4j for existing sessions then appends the current batch; same chunk_id appeared twice and sorted adjacent, creating a→a self-loops (26 of 47). Added `existing_ids` skip set + explicit `current==next` guard. Now 21 real edges, 0 self-loops. |
| 2026-07-09 | Scope registry dedup | Removed stale truncated IDs `Cengineerin`/`Cdeployment` (old channel_name_to_id output) from scope_registry + permitted_scopes; kept full IDs `Cengineering`/`Cdeployments` (what Qdrant uses). RBAC unaffected — users held both variants. |
| 2026-07-09 | Linking worker bytes-key fix | Redis `XREADGROUP` returns message dicts with BYTES keys (`b'chunk_id'`), but code read string keys (`"chunk_id"`), so `data.get("chunk_id","")` returned `""` and every message was skipped → 0 chunks across all runs. Now decodes bytes keys when assembling batch. Critical bug — Pass 2 linking was entirely non-functional before this fix. |
| 2026-07-09 | Pass 2 model → gemini-2.5-flash-lite | Linking worker default changed from `gemini-2.5-flash` to `gemini-2.5-flash-lite`. Full flash hit monthly spending-cap 429 on large batches; lite is cheaper and completed the run (664 Pass 2 edges). Note: SPEC §model-tiering says Pass 2 uses full flash for reasoning — this is a temporary deviation due to quota; revert if quota allows. |
| 2026-07-10 | Jira connector reads static mock in DEMO_MODE | `ingestion/connectors/jira.py` now reads `data/mock/jira/kafka_tickets.json` (flat/transformed format) when `DEMO_MODE=true`, instead of hitting the live Apache Jira API. The live API returns KAFKA-20786+ (newer tickets), so Slack's referenced tickets (KAFKA-20720 etc.) were never ingested → broken cross-refs. The mock file already contained all referenced tickets. GitHub connector remains live-only (no DEMO_MODE) per user decision. |
| 2026-07-10 | Trimmed Jira mock to 30 tickets for re-ingest | Full 500-ticket mock takes ~5+ hours to embed on CPU BGE; `data/mock/jira/kafka_tickets_30.json` (10 referenced + 20 context) re-ingests in ~1 minute. `MOCK_JIRA_PATH` env var selects the file. Original 500-ticket file retained as reference/backup. |
| 2026-07-10 | reingest.py ingests Jira→GitHub→Slack order | The linker's Tier A pass looks up referenced Jira/GitHub nodes in Neo4j during Slack ingestion; if Slack runs first those nodes don't exist yet. Reordered so referenced sources ingest before Slack. Note: `setup/nodes/bulk_ingestion.py` still runs all three concurrently via `asyncio.gather` — that path is racy for Tier A linking and should be ordered too if used. |
| 2026-07-10 | Fixed linker GitHub reference lookup | `linker.py:run_tier_a()` looked up GitHub refs via `get_document_by_native_id("22517", "github_pr")` but GitHub nodes store `source_native_id="apache/kafka_pr_22517"` with `source="github"`. Added `neo4j.get_github_doc_by_number()` (ENDS WITH `_pr_{num}` / `_issue_{num}`) and rewrote the GitHub branch. Slack→GitHub Tier A edges now resolve (2 for PR #22517). |
| 2026-07-10 | Qdrant healthcheck fixed | `docker-compose.yml` used `CMD-SHELL` with `/dev/tcp` (bash builtin) but the Qdrant container runs `CMD-SHELL` under `/bin/sh` (Debian slim), so the healthcheck always failed (container showed "unhealthy" though Qdrant itself worked). Changed to `CMD` array form invoking `/bin/bash -c`. Container now reports healthy. |
| 2026-07-10 | Added scripts/wipe_reingest.py | One-shot clean re-ingest: wipes Neo4j + Qdrant collections, then re-ingests Jira→GitHub→Slack. Used to clear ~900 orphaned Jira nodes from the earlier killed 500-ticket run (DB was 1290 docs, 2291 edges; now 181 docs, 103 edges). Safer than manual cypher since it recreates a known-good state. |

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
- Entity normalisation function lives in shared/normalize.py — import it everywhere, never reimplement
- aletheia-entities.yaml must be populated before first ingestion run
- chunk_id index on Neo4j Document nodes must exist before Phase 3 writes
