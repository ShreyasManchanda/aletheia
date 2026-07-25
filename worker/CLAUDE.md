# worker/

Owns two independent background worker processes consuming from two separate Redis streams. These workers must stay independent — they have different batch windows and different failure modes.

## Responsibility

ingestion_worker.py: consume aletheia:webhooks in 5-second batches. Call run_pipeline() for each source, then backfill_tier_b() after all documents loaded. Route permission events to Postgres via `handle_permission_event()`.

## Permission Event Routing

`ingestion_worker.py` routes permission events (event_type in `PERMISSION_EVENT_TYPES`) to Postgres instead of the ingestion pipeline. Events like `member_joined_channel` → `add_user_scope()`, `member_left_channel` → `remove_user_scope()`. These update the Postgres `permitted_scopes` table directly, making permissions effective on next query.

linking_worker.py: consume aletheia:linking in 50-item or 30-minute batches. Build Option D structured representations. Fire one Gemini Flash call per batch. Create RELATED_TO edges in Neo4j.

## Dependencies

```
Receives from:   Redis aletheia:webhooks stream → raw webhook payloads (ingestion_worker)
                 Redis aletheia:linking stream → chunk_ids (linking_worker)
Produces for:    ingestion/pipeline.py → run_pipeline() + backfill_tier_b() orchestration
                 Neo4j (via storage/) → RELATED_TO edges from Pass 2 (linking_worker)
                 Redis aletheia:linking → chunk_ids after successful ingestion (pipeline.py)
Shared contract: ingestion_worker calls ingestion/ modules in the correct order.
                 linking_worker writes RELATED_TO edges using the same confidence schema
                 as ingestion/linker.py Pass 1 edges (confidence, signals, pass, reason).
Must not import: api/, setup/, retrieval/
```

## Files

```
ingestion_worker.py  ← aletheia:webhooks consumer, 5-sec batch, full ingestion pipeline
linking_worker.py    ← aletheia:linking consumer, 50-item/30-min batch, Pass 2 LLM linking
```

## linking_worker.py Flow

1. Read batch from aletheia:linking stream (50 items or 30-min timeout)
2. For each chunk_id: fetch metadata from Neo4j + payload from Qdrant via `retrieve_chunk()`
3. Build Option D structured representations (~100 tokens each)
4. Pre-filter candidate pairs: skip same-channel Slack ↔ Slack pairs (Python, not LLM)
5. Call Gemini Flash (gemini-2.5-flash, full flash for reasoning) with batch
6. Parse response for {chunk_id_a, chunk_id_b, related, confidence, reason}
7. Create RELATED_TO edges via `create_pass2_relationship()` at confidence >= 0.75
8. Dead letter after 3 failures per chunk_id to aletheia:linking:dead
9. Acknowledge processed messages

## Two Streams — Why They Must Stay Separate

aletheia:webhooks: real-time, high priority, 5-second batch window. Jira and GitHub content events AND Slack permission-change events. Slack content uses the 30-minute scheduled MCP batch, not webhooks.

aletheia:linking: background, low priority, 50-item or 30-minute batch window. Chunk_ids only — not full chunks.

If both used one stream, a backlog of 1000 linking messages from bulk ingestion would block real-time webhook processing. Priority inversion is the failure mode — keep streams separate.

## Option D Structured Representations (linking_worker)

Each chunk sent to Gemini Flash as a structured dict not full text:
`{chunk_id, source, source_scope_name, author_email, created_at, entities (normalised names), mentioned_ticket_ids, mentioned_issue_refs, first_150_chars}`

Approximately 100 tokens per chunk, 5000 tokens per 50-chunk batch. Never send full chunk text to Pass 2.

## Pass 2 Edge Rules

Pass 2 threshold: 0.75 (higher than Pass 1's 0.50 — LLM scores are less calibrated).
Never overwrite Pass 1 edges. If same pair found by both passes, update to `max(pass1, pass2)`.
Store `pass: 2` on edges created here so they are distinguishable from Pass 1 edges.

## Approved External API Call

Gemini Flash in linking_worker.py for Pass 2 batch semantic linking. This is the only approved external API call in this module. It is documented in SPEC.md.

## Failure Handling

Failed Gemini calls in linking_worker: retry with exponential backoff, dead letter after 3 failures. Do not crash the worker — log and continue processing remaining chunks in the batch.

Failed ingestion in ingestion_worker: update Postgres ingestion_state to failed status for the specific chunk. Do not crash the worker.

## What This Module Does NOT Do

ingestion_worker does not do Pass 2 linking — it only pushes chunk_ids to aletheia:linking.
linking_worker does not ingest data — it only creates RELATED_TO edges in Neo4j.
Neither worker handles the Slack 30-minute scheduled batch — that is a separate scheduled job in ingestion/connectors/slack.py.
