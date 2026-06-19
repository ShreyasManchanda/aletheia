# api/

Owns the FastAPI application, HTTP routes, JWT auth middleware, and the /health endpoint. This is the system's external interface — thin by design.

## Responsibility

Receive HTTP requests, authenticate them, route to the right module, return responses. Routes contain no business logic. All intelligence lives in retrieval/, ingestion/, and events/.

## Dependencies

```
Receives from:   External HTTP clients (web UI, webhooks from Slack/Jira/GitHub)
                 JWT tokens for authentication
Produces for:    retrieval/ → query string + user_id for /ask
                 Redis aletheia:webhooks stream → raw webhook payloads from /ingest
                 Postgres → user lookups, permission checks via auth.py
Shared contract: /health checks all five infrastructure components. Called at each
                 LangGraph setup phase transition in setup/. Must stay accurate.
Must not import: ingestion/connectors/, worker/, setup/
```

## Files

```
main.py              ← FastAPI app, middleware registration, router mounting
routes/ask.py        ← /ask endpoint, calls retrieval pipeline, streams response
routes/ingest.py     ← webhook handlers for Jira + GitHub + Slack permission changes
routes/admin.py      ← admin operations (user management, scope management)
health.py            ← /health endpoint, checks Qdrant + Neo4j + Redis + Postgres + docs
auth.py              ← JWT middleware, extracts user_id from every request
```

## Webhook Handler Rule — Three Things Only

Every webhook handler in routes/ingest.py does exactly three things in this order:
1. Verify signature (GitHub HMAC, Slack signing secret)
2. Acknowledge with HTTP 200 immediately
3. Push raw payload to aletheia:webhooks Redis stream

Nothing else. No normalisation, no business logic, no database writes. If a webhook handler does more than these three things, it is wrong. Processing happens in worker/ingestion_worker.py.

## Permission Event Routing

Slack `member_joined_channel` and `member_left_channel` webhooks go to aletheia:webhooks like any other webhook. The ingestion_worker reads the event_type field and routes permission events to Postgres updates instead of the ingestion pipeline. This routing logic lives in worker/ingestion_worker.py, not here.

## Approved External API Calls

None in this module directly. The generation LLM call happens here conceptually (routes/ask.py calls the company's LLM key), but the key is company-provided and the call goes directly from the company's infrastructure to their LLM provider. Aletheia never sees the key or the response content in transit.

## /health Endpoint

Checks: Qdrant connection, Neo4j connection and chunk_id index existence, Redis streams existence, Postgres connection and tables, at least one ingested document. Returns per-component status. Used by setup/ at each phase transition. Must stay up to date as infrastructure changes.

## What This Module Does NOT Do

Does not contain retrieval logic — that is retrieval/.
Does not normalise ingested data — that is ingestion/.
Does not write directly to Qdrant or Neo4j — all writes go through the ingestion pipeline via Redis.
Does not run the LangGraph setup graph — that is setup/.
