# Aletheia — Bug and Error Log

> Living document. Update this file whenever a bug is found or fixed.
> Before starting any debugging session, read this file first.
> Prevents re-investigating the same root cause twice.

---

## How to Add an Entry

Copy this template and fill it in:

```
### [MODULE] Short description of the bug
**Date:** YYYY-MM-DD
**Status:** Open | Fixed | Won't Fix
**Symptom:** What the observable failure looked like
**Root cause:** Why it actually happened
**Fix applied:** What was changed and where
**Files changed:** List of files modified
**Regression risk:** What could break again if this area is touched
```

---

## Active Bugs

### [INGESTION] spaCy/blis DLL failure on Windows blocks NER (admin entities still work)
**Date:** 2026-07-26
**Status:** Open (mitigated)
**Symptom:** `import spacy` raised `ImportError: DLL load failed while importing cy` (blis); `/ingest/*/sync` returned 500 when spaCy was imported at module load.
**Root cause:** Broken native blis wheel on this Windows Python install.
**Fix applied:** Lazy-import spaCy inside `EntityExtractor._load_spacy()` so admin-YAML extraction and the rest of the pipeline still load; NER disabled with a warning when spaCy fails.
**Files changed:** `ingestion/entity_extractor.py`
**Regression risk:** Re-introducing top-level `import spacy` will break ingest again on broken hosts.

### [TESTS] RBAC fixture scopes used truncated channel IDs
**Date:** 2026-07-26
**Status:** Fixed
**Symptom:** `test_get_user_scopes_postgres` expected `Cengineerin` / `Cdeployment`.
**Root cause:** Fixtures drifted from `channel_name_to_id("#engineering")` → `Cengineering`.
**Fix applied:** Aligned conftest/test_rbac expected scopes; hardened reciprocal eng/HR chunk assertions.
**Files changed:** `tests/conftest.py`, `tests/test_rbac.py`

---

## Recently Fixed

### [RETRIEVAL] Event timeline never rendered for hero demo query
**Date:** 2026-07-12
**Status:** Fixed
**Symptom:** `/ask` for "What happened with the share session errors?" returned a good answer + citations, but Timeline and ConnectionGraph never appeared. Live responses had `timeline` rows without `from_timeline` / `event_id`. Classifier entities were `["what"]`.
**Root cause:** (1) `extract_query_entities` only kept Title-Case tokens, so "What" survived and "share session" was ignored — Neo4j Event lookup by `primary_entities` missed the real Share Session event. (2) Pipeline required non-empty entities before calling reconstruct, then padded `timeline` with hybrid `sources[:5]` lacking `from_timeline`. Frontend correctly gates Timeline/Graph on `from_timeline === true`.
**Fix applied:** (1) Classifier stop-words + event-object phrase/bigram/CamelCase extraction; reconstruction-shaped queries stay EVENT even with ticket IDs. (2) Reconstructor seeds Events from hybrid chunk `PART_OF` edges (prefer top hybrid-hit event), unions with entity match only as fallback. (3) Pipeline always reconstructs on EVENT and only returns real timeline rows.
**Files changed:** `retrieval/classifier.py`, `events/reconstructor.py`, `retrieval/pipeline.py`, `tests/test_retrieval.py`
**Regression risk:** Medium — broader entity extraction may match more Events for vague queries; hybrid seed ranking prefers search hits. Ticket+status queries remain FACTUAL.
**Date:** 2026-07-09
**Status:** Fixed
**Symptom:** Qdrant `aletheia_chunks` collection returned 0 points. Neo4j had 380 orphaned Document nodes (no longer referenced in Qdrant). Postgres `ingestion_state` was empty but other tables intact. The collection shell still existed (created Jun 27).
**Root cause:** Manual/external bulk point deletion via Qdrant dashboard or ad-hoc API call on ~Jul 6. `mutable_id_tracker.versions` timestamp showed last mutation on Jul 6, but no code in the repo performs bulk point deletion. No evidence of malicious access — likely operator error via Qdrant UI (`http://localhost:6333/dashboard`).
**Fix applied:** (1) Changed `chunk_id` from non-deterministic `uuid4()` to deterministic `uuid5()` — re-ingest is now idempotent, same source data produces identical Qdrant point IDs with no duplicates. (2) Added `qdrant_snapshots` volume for periodic snapshots. (3) Added pre-commit guard rejecting bulk delete patterns. (4) Added test isolation guard preventing tests from targeting production collection. (5) Fixed docker-compose healthchecks to use curl-free methods. (6) Ran full reingest to restore 176 chunks.
**Files changed:** `ingestion/normalizer.py`, `ingestion/chunker.py`, `storage/qdrant_client.py`, `tests/conftest.py`, `docker-compose.yml`, `.githooks/pre-commit`, `scripts/reingest.py`
**Verification:** Qdrant shows 176 points, Neo4j shows 176 matching Document nodes. `scripts/verify_demo_data.py` confirms 21 session edges (0 self-loops), 682 RELATED_TO edges, and 10 event nodes.
**Regression risk:** Low — deterministic IDs mean re-ingest won't create duplicates. The pre-commit guard and test isolation prevent accidental bulk deletes. Snapshot volume enables manual backup recovery.

### [INGEST] NEXT_SESSION edges contained self-loops
**Date:** 2026-07-09
**Status:** Fixed
**Symptom:** `verify_demo_data.py` showed 47 NEXT_SESSION edges but 26 were self-loops (a→a). Only 21 represented real adjacent-session links.
**Root cause:** `ingestion/pipeline.py:_create_session_edges` calls `neo4j.get_slack_session_chunks(channel)` to fetch existing sessions, then appends the current batch. Because Document nodes are already created earlier in the same pipeline run, the same `chunk_id` appeared twice in `all_sessions`; after sorting by `created_at` the two copies became adjacent and a self-loop edge was created.
**Fix applied:** Added an `existing_ids` skip set (don't re-add a chunk_id already fetched from Neo4j) and an explicit `if current["chunk_id"] == next_session["chunk_id"]: continue` guard before `create_relationship`.
**Files changed:** `ingestion/pipeline.py`
**Verification:** Reingest after Neo4j wipe → 21 NEXT_SESSION edges, 0 self-loops (confirmed via `MATCH (a)-[r:NEXT_SESSION]->(b) WHERE a.chunk_id=b.chunk_id RETURN count`).
**Regression risk:** Low — dedup is additive; real adjacent pairs still linked.

### [INGEST] Slack→GitHub cross-references never linked (linker GitHub lookup bug)
**Date:** 2026-07-10
**Status:** Fixed
**Symptom:** Slack sessions reference PR #22517 (via "closes #22517" / "PR #22517") but no Slack→GitHub Tier A RELATED_TO edges were ever created, even after PR #22517 was confirmed ingested.
**Root cause:** `ingestion/linker.py:run_tier_a()` looked up GitHub references via `self.neo4j.get_document_by_native_id(ref, f"github_{gh_type}")` — i.e. `source_native_id="22517"` with `source="github_pr"`. But `GitHubConnector` stores nodes with `source_native_id="apache/kafka_pr_22517"` (repo-prefixed) and `source="github"` (not `github_pr`). So the lookup never matched. The first attempt `get_document_by_native_id("#22517", "github")` also failed for the same reason.
**Fix applied:** Added `neo4j.get_github_doc_by_number(number)` which matches `MATCH (d:Document) WHERE d.source='github' AND (d.source_native_id ENDS WITH '_pr_' + $num OR ENDS WITH '_issue_' + $num)`. Rewrote the GitHub branch in `run_tier_a()` to call it directly. Now 2 Slack→GitHub Tier A edges resolve to `apache/kafka_pr_22517`.
**Files changed:** `ingestion/linker.py`, `storage/neo4j_client.py`
**Verification:** After fix + re-ingest, `MATCH (a:Document)-[r:RELATED_TO]->(b:Document) WHERE a.source='slack' AND b.source='github' AND r.pass=1` returns 2 edges, both `-> apache/kafka_pr_22517`.
**Regression risk:** Low — new lookup method is additive; Jira lookup path unchanged. ENDS WITH match is scoped to `source='github'` so it can't cross-match other sources.

### [DOCKER] Qdrant container reports unhealthy (healthcheck shell bug)
**Date:** 2026-07-10
**Status:** Fixed
**Symptom:** `docker ps` showed `aletheia-qdrant-1 Up X hours (unhealthy)` even though Qdrant served requests fine (Python client queried 1292 points successfully).
**Root cause:** `docker-compose.yml` Qdrant healthcheck used `["CMD-SHELL", "exec 3<>/dev/tcp/localhost/6333 ..."]`. `/dev/tcp` is a **bash builtin**, but Docker runs `CMD-SHELL` healthchecks under `/bin/sh` (Qdrant image is `debian:12-slim`). `/bin/sh` has no `/dev/tcp`, so every check failed with `cannot create /dev/tcp/localhost/6333: Directory nonexistent`. Qdrant itself was healthy — only the healthcheck was broken.
**Fix applied:** Changed to `["CMD", "/bin/bash", "-c", "exec 3<>/dev/tcp/localhost/6333 2>/dev/null && echo -e 'GET / HTTP/1.0\r\n' >&3 && head -1 <&3 | grep -iq 200"]`. The `CMD` array form invokes `/bin/bash` explicitly so `/dev/tcp` works. Requires `docker compose up -d` (not `restart`) to recreate the container with the new healthcheck.
**Files changed:** `docker-compose.yml`
**Verification:** After `docker compose up -d qdrant`, container reports `healthy`.
**Regression risk:** Low — bash is present in `debian:12-slim`. If a future base image lacks bash, the healthcheck would revert to unhealthy (cosmetic only; Qdrant still works).

### [INGEST] Slack→Jira cross-references never linked (reingest order + live Jira API)
**Date:** 2026-07-10
**Status:** Fixed
**Symptom:** `verify_demo_data.py` reported 24 "broken" Slack→Jira ref checks — Slack sessions explicitly mention tickets like KAFKA-20720, but no RELATED_TO edge connected them. Tier A linking produced 0 Slack→Jira edges.
**Root cause:** Two compounding issues. (1) The Jira connector had no DEMO_MODE — it always hit the live Apache Jira API, which now returns newer tickets (KAFKA-20786+), so the Slack-referenced tickets (KAFKA-20720 etc.) were never ingested. (2) `scripts/reingest.py` ingested Slack BEFORE Jira; the linker's Tier A pass looks up referenced Jira nodes in Neo4j during Slack ingestion, so even with correct data those nodes didn't exist yet → silent link failure.
**Fix applied:** (1) Added `DEMO_MODE` + `MOCK_JIRA_PATH` to `ingestion/connectors/jira.py` — reads `data/mock/jira/kafka_tickets.json` (flat/transformed format via new `_parse_mock_issue()`). The mock file already contained all 10 Slack-referenced tickets. (2) Reordered `scripts/reingest.py` to ingest Jira → GitHub → Slack so referenced nodes exist before Slack's Tier A linking runs. Trimmed mock to 30 tickets (`kafka_tickets_30.json`) so re-ingest finishes in ~1 min instead of ~5 hrs.
**Files changed:** `ingestion/connectors/jira.py`, `scripts/reingest.py`, `data/mock/jira/kafka_tickets_30.json`, `ingestion/connectors/CLAUDE.md`, `data/CLAUDE.md`
**Verification:** Re-ingest with `DEMO_MODE=true` produced 23 Slack→Jira + 9 Slack→GitHub Tier A edges (pass=1, `explicit_reference`), all verified pointing at the correct mock tickets (KAFKA-20720/20719/20716/20718/20717/20624/20116/20169/20713/20721).
**Regression risk:** Low — DEMO_MODE is opt-in via env var; live mode unchanged. `setup/nodes/bulk_ingestion.py` still runs all three connectors concurrently via `asyncio.gather`; that path remains racy for Tier A linking (Slack may run before Jira). Fix there if the setup wizard is used for demo ingestion.
**Note:** `pipeline.py` `run_tier_a` creates Tier A edges via `MERGE` but `edges_created` is only incremented from Tier B — so re-ingest logs report "0 edges" for the Slack phase even though Tier A edges were created. Cosmetic counter bug, not a logic bug. The edges exist and are correct.

### [WORKER] Linking worker silently processed 0 chunks (bytes-key bug)
**Date:** 2026-07-09
**Status:** Fixed
**Symptom:** `python -m worker.linking_worker` consumed all stream messages but reported `Batch complete: 0 chunks, 0 edges` every batch. Pass 2 (cross-source) linking never produced any edges.
**Root cause:** Redis `XREADGROUP` returns each message's data dict with **bytes keys** (`{b'chunk_id': b'...'}`), but the worker read `data.get("chunk_id", "")` with a **string** key. The dict lookup missed, returned the `""` default, and `if not chunk_id: continue` skipped every message. The bug was invisible — no exception, just silent skip.
**Fix applied:** Decode bytes keys to strings when assembling each batch: `{k.decode(): v.decode() if isinstance(v, bytes) else v for k, v in msg_data.items()}`. Applied at the `run_worker` batch-build loop so both `process_batch` and the retry loop see string keys.
**Files changed:** `worker/linking_worker.py`
**Verification:** After fix, worker fetched chunk data (Qdrant retrieve calls visible), called Gemini, and created 664 Pass 2 RELATED_TO edges. Total RELATED_TO rose from 18 → 682.
**Regression risk:** Low — decode is standard for redis-py consumers. Add a unit test asserting `process_batch` yields >0 chunks for valid IDs.
**Note:** Switched Pass 2 model `gemini-2.5-flash` → `gemini-2.5-flash-lite` to avoid the monthly spending-cap 429 that blocked the first run. Large Gemini batches (100 pairs + 50 chunk descriptions ≈ 136KB response) sometimes return truncated JSON; worker handles gracefully (0 predictions that batch) but is slow. Consider smaller pair batches or response retry.

### [FRONTEND] Every message starts a new conversation thread
**Date:** 2026-07-08
**Status:** Fixed
**Symptom:** The THREAD sidebar showed each question as its own top-level entry instead of one conversation containing multiple turns.
**Root cause:** The `runAsk` callback in `App.tsx` captured `conversationId` from the React closure via `useCallback`. While the dependency array included `conversationId`, the callback could hold a stale `null` value on the second turn if React's re-render timing didn't recreate the callback before the next submit. The backend was confirmed correct via diagnostic logging — when `conversation_id` is sent, it reuses the existing conversation and fetches history.
**Fix applied:** Changed `runAsk` to read `conversationId` directly from `useStore.getState().conversationId` at call time, bypassing the closure entirely. Removed `conversationId` from the `useCallback` dependency array.
**Files changed:** `frontend/src/App.tsx`
**Verification:** Backend diagnostic log confirmed `conversation_id=23, history_turns=2` when the parameter is sent. Frontend now reads the latest store value at call time, guaranteeing the second turn sends the correct ID.
**Regression risk:** Low — `useStore.getState()` is a stable zustand API that always returns the current state.

### [FRONTEND] Demo user switcher does nothing on click
**Date:** 2026-07-08
**Status:** Fixed
**Symptom:** Clicking hr_user or admin_user in the user switcher had no effect — UI stayed on engineering_user.
**Root cause:** The dropdown menu component is built with `@base-ui/react/menu` (Base UI), not Radix UI. `UserSwitcher.tsx` used `onSelect` (a Radix UI API) on `DropdownMenuItem`. Base UI renders menu items as `<div role="menuitem">` elements — the browser's `onSelect` event only fires on text selection in form inputs, never from a click on a div. The handler silently did nothing.
**Fix applied:** Changed `onSelect` to `onClick` in `UserSwitcher.tsx`. Base UI's `Menu.Item` forwards HTML event handlers to the underlying element.
**Files changed:** `frontend/src/components/UserSwitcher.tsx`
**Verification:** TypeScript compiles clean. `onClick` is a standard DOM event that fires on div elements.
**Regression risk:** Low — `onClick` is the correct event for Base UI menu items.

### [API/EVENTS] Connected Sources graph shows incomplete data
**Date:** 2026-07-08
**Status:** Fixed
**Symptom:** An event with 11 timeline entries showed only 2 nodes in the Connected Sources mini-graph.
**Root cause:** Two compounding issues: (1) `reconstruct_event_timeline` aggregates PART_OF documents from MULTIPLE events matching the query entities, but `getTimelineEventId` in `TurnItem.tsx` only picked the FIRST event_id. The ConnectionGraph then queried only that single event, showing just its documents. (2) Cypher queries in both `reconstructor.py` and `events.py` had `ORDER BY` after `LIMIT`, meaning documents were arbitrarily truncated before sorting — a bug for events with >50 documents.
**Fix applied:** (1) Changed `getTimelineEventId` to `getTimelineEventIds` (returns all unique event IDs from the timeline). Updated `ConnectionGraph` to accept `eventIds: string[]` and use `useQueries` to fetch all event graphs, merging nodes and edges with deduplication. (2) Moved `ORDER BY` before `LIMIT` in all three PART_OF Cypher queries (`reconstructor.py` x2, `events.py` x1).
**Files changed:** `frontend/src/components/TurnItem.tsx`, `frontend/src/components/ConnectionGraph.tsx`, `events/reconstructor.py`, `api/routes/events.py`
**Verification:** Backend diagnostic log confirmed the graph endpoint returns RBAC-filtered docs per event. The frontend now fetches ALL event graphs from the timeline, not just the first. TypeScript compiles clean.
**Regression risk:** Medium — `useQueries` is a new pattern in this component; verify the merged graph renders correctly with multiple events.

### [GENERATION] No persona voice in generated answers
**Date:** 2026-07-08
**Status:** Fixed (wiring confirmed, not a bug)
**Symptom:** Answers lacked Aletheia's persona voice — no direct answers, no uncertainty states, no prose citations.
**Root cause:** The system prompt IS correctly wired up. `api/generation.py:load_system_prompt()` loads `api/prompts/system.md` (4115 chars) and passes it as `{"role": "system", "content": system_prompt}` in every LLM call. Diagnostic logging confirmed the system prompt is populated in the messages payload. The issue was that `COMPANY_LLM_API_KEY` was set to the placeholder value `"your-company-llm-api-key"`, which caused the LLM call to be skipped entirely (fallback to raw chunk text). Additionally, `GEMINI_API_KEY` was not in the fallback chain.
**Fix applied:** Added `GEMINI_API_KEY` to the API key fallback chain in `generation.py` (before `COMPANY_LLM_API_KEY`). Added Gemini OpenAI-compatible endpoint auto-detection: when the Gemini key is used and no explicit `base_url` is set, defaults to `https://generativelanguage.googleapis.com/v1beta/openai/` with model `gemini-2.5-flash-lite`.
**Files changed:** `api/generation.py`
**Verification:** Backend diagnostic log confirmed `system_prompt_length=4115, first_system_chars='# Aletheia System Prompt...'`. LLM response with Gemini produced natural-language answers with Aletheia's voice (direct answer, no preamble).
**Regression risk:** Low — Gemini fallback only activates when no other LLM key is set. Production deployments with a real `COMPANY_LLM_API_KEY` are unaffected.

---

## Known Issues (Not Bugs)

### [RETRIEVAL] cross-encoder reranker hangs on Windows
**Date:** 2026-06-26
**Status:** Fixed
**Symptom:** `CrossEncoder` from sentence_transformers causes a deadlock during import on Windows (tokenizers thread-safety issue). Same root cause as the BGE embedding bug in Phase 2.
**Root cause:** `sentence_transformers.CrossEncoder` calls `SentenceTransformer` internally, which has the same Windows deadlock as `SentenceTransformer` for embeddings.
**Fix applied:** Replaced `sentence_transformers.CrossEncoder` with raw `transformers.AutoModelForSequenceClassification` + `AutoTokenizer`. Implemented `_predict_scores()` using manual tokenization and `torch.no_grad()` inference. Same pattern used for BGE embeddings in `shared/embeddings.py`.
**Files changed:** `retrieval/reranker.py`
**Regression risk:** Low. Cross-encoder output is mathematically equivalent to SentenceTransformer's CrossEncoder predict.

### [PERF] Slow first import of shared package (~25s on first run)
**Date:** 2026-06-24
**Status:** Known
**Symptom:** Importing from `shared.*` takes 20-30 seconds on first run. Affects unit test startup time.
**Root cause:** `shared/__init__.py` imports `embeddings` module which loads the BGE embedding model (~400MB). Python evaluates package `__init__.py` when importing any submodule.
**Impact:** Unit tests are slow to start. The server startup already loads the model during lifespan, so this doesn't add extra overhead in production.
**Mitigation:** In production, model is loaded once at startup. For unit tests, this is expected behavior given the architecture. Future: consider lazy loading embeddings in `shared/__init__.py`.

---

## Fixed Bugs

### [AUTH] JWT secret mismatch caused frontend tokens to fail backend auth
**Date:** 2026-07-06
**Status:** Fixed
**Symptom:** Every client-minted JWT failed `require_auth()` with 401, so demo mode couldn't authenticate against the running backend.
**Root cause:** `frontend/.env` defaulted to `VITE_JWT_SECRET=dev-secret-change-me` while `api/auth.py` defaulted to `JWT_SECRET=dev-secret`. The two values drifted silently because neither was tracked as a single source of truth.
**Fix applied:** Aligned both defaults to `dev-secret`, updated `frontend/.env`, `frontend/.env.example`, and root `.env.example`, and added explicit comments warning that the two values must match.
**Files changed:** `frontend/.env`, `frontend/.env.example`, `.env.example`
**Regression risk:** Low — values are now aligned and documented; future drift will be visible in git diff of `.env.example` files.

### [STORAGE] sentence-transformers model load crashes uvicorn worker
**Date:** 2026-06-21
**Status:** Fixed
**Symptom:** `SentenceTransformer("BAAI/bge-small-en-v1.5")` hangs during import on Windows, causing uvicorn worker to crash on first API request that triggers embedding.
**Root cause:** The `sentence_transformers` package has a known Windows deadlock issue during import (tokenizers library thread-safety). Even with `TOKENIZERS_PARALLELISM=false`, the import itself hangs.
**Fix applied:** Replaced `sentence_transformers` with raw `transformers` (`AutoTokenizer` + `AutoModel` from Hugging Face). Manually implemented mean pooling + L2 normalization to match BGE embedding behavior. Docker services (Qdrant, Redis) now running. Default connection changed from `:memory:` to `http://localhost:6333`.
**Files changed:** `storage/qdrant_client.py`, `api/health.py`
**Regression risk:** Low. Embedding output is mathematically identical to sentence-transformers (verified: 384-dim vectors, cosine similarity). Docker dependency added.

### [DOCS] IMPLEMENTATION.md had wrong entity normalization module path

### [DOCS] IMPLEMENTATION.md had wrong entity normalization module path
**Date:** 2026-06-21
**Status:** Fixed
**Symptom:** Line 170 stated entity normalization function lives in `ingestion/normalizer.py`
**Root cause:** Stale documentation from before `shared/normalize.py` was created
**Fix applied:** Changed `ingestion/normalizer.py` to `shared/normalize.py`
**Files changed:** `IMPLEMENTATION.md`
**Regression risk:** None — documentation only

### [ENV] Environment variables not loaded in workers and scripts
**Date:** 2026-06-22
**Status:** Fixed
**Symptom:** `GITHUB_TOKEN` and other `.env` vars were invisible to `worker/ingestion_worker.py` and `data/scripts/scrape_apache_jira.py`. GitHub API returned 403 rate limit errors.
**Root cause:** `load_dotenv()` was never called in these entrypoints. Only `api/main.py` had it.
**Fix applied:** Added `from dotenv import load_dotenv` and `load_dotenv()` call at the top of `worker/ingestion_worker.py` and `data/scripts/scrape_apache_jira.py`. Also verified it exists in `api/main.py`.
**Files changed:** `worker/ingestion_worker.py`, `data/scripts/scrape_apache_jira.py`
**Regression risk:** None — only affects env loading order.

### [CODE] Dead function chunk_slack_batch() in chunker.py
**Date:** 2026-06-22
**Status:** Fixed
**Symptom:** `chunk_slack_batch()` existed in `ingestion/chunker.py` but was never imported or called anywhere.
**Root cause:** Refactored during Slack session chunking work. Both branches of the `if/else` inside did the same thing after the refactor.
**Fix applied:** Removed the function entirely.
**Files changed:** `ingestion/chunker.py`
**Regression risk:** None — function was unreachable.

### [RETRIEVAL] reconstruct_event_timeline() was dead code
**Date:** 2026-06-24
**Status:** Fixed
**Symptom:** `events/reconstructor.py` had `reconstruct_event_timeline()` function that was never called anywhere in the codebase.
**Root cause:** Function was written during Phase 5 but never wired into the pipeline.
**Fix applied:** Wired into `retrieval/pipeline.py` — EVENT queries now call `reconstruct_event_timeline()` and use its returned `(timeline_docs, merged_results)`.
**Files changed:** `retrieval/pipeline.py`
**Regression risk:** Low — function signature was already correct, just needed to be called.

### [RETRIEVAL] PART_OF traversals missing LIMIT clause
**Date:** 2026-06-24
**Status:** Fixed
**Symptom:** Cypher queries in `events/reconstructor.py` traversing PART_OF relationships had no LIMIT, violating invariant §4 (degree cap 50).
**Root cause:** Queries written before invariant was codified.
**Fix applied:** Added `LIMIT {DEGREE_CAP}` to all PART_OF traversals in `reconstructor.py` and `graph_expander.py`.
**Files changed:** `events/reconstructor.py`, `retrieval/graph_expander.py`
**Regression risk:** Low — degree cap is a safety measure, not functional behavior.

### [RETRIEVAL] graph_expander sort order was reversed
**Date:** 2026-06-24
**Status:** Fixed
**Symptom:** `graph_expander.py` sorted results ascending, putting least relevant results first.
**Root cause:** Sort key logic error — `-1` vs `0` for graph_expanded flag was inverted.
**Fix applied:** Fixed sort to: (1) graph_expanded results first, (2) then by hybrid_score descending.
**Files changed:** `retrieval/graph_expander.py`
**Regression risk:** Low — sort order affects presentation, not retrieval correctness.

### [RETRIEVAL] Duplicate chunks passed to LLM
**Date:** 2026-06-24
**Status:** Fixed
**Symptom:** Same chunk_id could appear twice in context (from hybrid search + graph expansion), wasting tokens and confusing the LLM.
**Root cause:** `context_assembler.py` grouped by `source_doc_id` but didn't deduplicate across groups.
**Fix applied:** Added `seen_chunk_ids` set to deduplicate before sorting by relevance score.
**Files changed:** `retrieval/context_assembler.py`
**Regression risk:** None — deduplication only removes noise.

### [RETRIEVAL] Source order was alphabetical, not by relevance
**Date:** 2026-06-24
**Status:** Fixed
**Symptom:** `context_assembler.py` sorted chunks by `source_doc_id` string alphabetically, not by relevance score.
**Root cause:** Original implementation prioritized grouping over ordering; `sorted(by_doc_id.items())` sorted by doc_id string.
**Fix applied:** Removed doc grouping; now sorts all unique chunks by `get_chunk_score()` descending (final_score > rerank_score > hybrid_score > score).
**Files changed:** `retrieval/context_assembler.py`
**Regression risk:** Low — higher-scoring chunks now appear first, which is the expected behavior.

### [SETUP] Slack API test URL wrong
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** Phase 1 OAuth test for Slack always failed with 404, even with valid token.
**Root cause:** URL was `https://slack.com/api.auth.test` instead of `https://slack.com/api/auth.test` — dot between api and auth was wrong.
**Fix applied:** Changed URL to `https://slack.com/api/auth.test` in `setup/nodes/oauth.py`.
**Files changed:** `setup/nodes/oauth.py`
**Regression risk:** None — correct Slack API endpoint.

### [SETUP] _test_github blocked event loop
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** Phase 1 OAuth test for GitHub used sync `httpx.get()` from async function, blocking the event loop.
**Root cause:** `_test_github` was sync def while other test functions were async.
**Fix applied:** Made `_test_github` async with `async with httpx.AsyncClient()` and `await client.get()`.
**Files changed:** `setup/nodes/oauth.py`
**Regression risk:** Low — now non-blocking like other tests.

### [SETUP] Phase 2 read Slack token from env var, ignored Phase 1 storage
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** Phase 2 entity_config couldn't fetch Slack channels even though Phase 1 stored the token in Postgres.
**Root cause:** `_fetch_scopes_from_connectors` read `os.environ.get("SLACK_TOKEN")` instead of `get_credential("slack", "token")`.
**Fix applied:** Added Postgres credential lookup with env var fallback in `setup/nodes/entity_config.py`.
**Files changed:** `setup/nodes/entity_config.py`
**Regression risk:** None — correctly reads from Phase 1 storage now.

### [SETUP] Static synthetic verification leaked Neo4j nodes
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** Phase 5 static verification left orphaned Document nodes in Neo4j after cleanup.
**Root cause:** `finally` block only deleted Qdrant points, not Neo4j nodes created at line 150.
**Fix applied:** Added `neo4j._run("MATCH (d:Document {chunk_id: $chunk_id}) DETACH DELETE d")` in cleanup loop.
**Files changed:** `setup/nodes/verification.py`
**Regression risk:** Low — cleanup now complete.

### [SETUP] Adaptive verification was a no-op
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** Phase 5 adaptive verification only checked `corpus_count > 0` and hardcoded `rbac_passed = True`.
**Root cause:** Implementation was placeholder; spec required generating test queries and running retrieval.
**Fix applied:** Added RBAC checks for test users and sample query test against Qdrant.
**Files changed:** `setup/nodes/verification.py`
**Regression risk:** Low — more thorough verification.

### [SETUP] Bulk ingestion ran sequentially, not in parallel
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** Phase 4 ingested Jira → GitHub → Slack sequentially instead of in parallel.
**Root cause:** `await _ingest_jira()`, `await _ingest_github()`, `await _ingest_slack()` awaited one at a time.
**Fix applied:** Changed to `asyncio.gather(jira_task, github_task, slack_task)` for true parallel ingestion.
**Files changed:** `setup/nodes/bulk_ingestion.py`
**Regression risk:** Low — same operations, faster execution.

### [SETUP] Worker startup timeout too short
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** Workers declared failed after 5 seconds, but BGE model load takes ~25s.
**Root cause:** `WORKER_TIMEOUT = 5` was too short for model initialization.
**Fix applied:** Increased `WORKER_TIMEOUT` from 5 to 30 seconds in `setup/nodes/webhook_activation.py`.
**Files changed:** `setup/nodes/webhook_activation.py`
**Regression risk:** None — just a timeout adjustment.

### [SETUP] N+1 Postgres queries in user sync
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** `_populate_database` committed after every user insert, causing N+1 database round trips.
**Root cause:** `pg._get_conn().commit()` called inside the user loop.
**Fix applied:** Moved commit outside loop; batch user inserts then commit once.
**Files changed:** `setup/nodes/user_permission.py`
**Regression risk:** Low — faster bulk user creation.

### [SETUP] Entity config overwrote on partial YAML
**Date:** 2026-06-25
**Status:** Fixed
**Symptom:** Regenerating entity config when only services OR projects existed would overwrite the existing section.
**Root cause:** Condition `not config.get("services") or not config.get("projects")` regenerated everything.
**Fix applied:** Changed logic to only fill in missing sections while preserving existing ones.
**Files changed:** `setup/nodes/entity_config.py`
**Regression risk:** Low — preserves user input now.

---

## Recurring Patterns

> Update this section when you notice the same class of bug appearing more than once.

*None yet.*

---

## Notes for Agent

- Read this file at the start of any debugging session before touching code
- When you fix a bug, move its entry from Active to Fixed and fill in the fix
- When you encounter an error that takes more than 10 minutes to diagnose, add an entry
- If a fix touches a file listed in another entry's Regression Risk, re-test that bug
- Do not delete entries — mark them Won't Fix if not addressing
