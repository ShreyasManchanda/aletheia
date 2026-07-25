# setup/

Owns the LangGraph 6-phase setup wizard. Runs once per installation. Never runs at query time or during normal operation.

## Responsibility

Orchestrate the full installation sequence using LangGraph. Persist phase state via langgraph-checkpoint-postgres so setup is resumable from any interruption point. Activate the system only after all phases pass.

## Dependencies

```
Receives from:   Admin input (OAuth credentials, entity config confirmations, team groupings)
                 MCP servers → channel lists, project lists, repo lists, user memberships
                 Gemini Flash → alias suggestions, scope clustering suggestions
Produces for:    Postgres → users, permitted_scopes, scope_registry, aletheia-entities.yaml
                 Neo4j → chunk_id index (created in Phase 4 before first ingest)
                 Redis → consumer activation (Phase 6)
                 ingestion/ → triggers bulk_pull() for each connector
Shared contract: /health endpoint in api/health.py — called at each phase transition.
                 If /health fails, the phase fails. Keep health.py accurate.
Must not import: retrieval/, worker/ (workers are started as processes, not imported)
```

## Files

```
graph.py                  ← LangGraph graph definition, 6 phase nodes, conditional edges, PostgresSaver checkpointer
state.py                  ← SetupState TypedDict: oauth_tokens, oauth_status, yaml_path, user_count, ingestion_progress, etc.
checkpointer.py           ← PostgresSaver from DATABASE_URL, sync API
wizard.py                 ← Entry point: asyncio.run(run_setup()), prints banner, invokes graph
nodes/oauth.py            ← Phase 1: read tokens from env, store via set_credential(), test MCP calls, green/red status
nodes/entity_config.py    ← Phase 2: load/suggest entities, Gemini Flash Lite alias suggestion, write YAML, load entity_extractor
nodes/user_permission.py   ← Phase 3: fetch memberships, create users, populate permitted_scopes, flag unmatched
nodes/bulk_ingestion.py    ← Phase 4: Neo4j index, token-bucket rate limiter, parallel bulk_pull(), high-volume detection
nodes/verification.py      ← Phase 5: /health check, adaptive or static synthetic verification, SKIP_VERIFICATION bypass
nodes/webhook_activation.py ← Phase 6: register webhooks, subprocess.Popen workers, store PIDs in settings
```

## Phase Order — Hard Dependencies

```
Phase 1 (OAuth)           ← must complete before any MCP call
Phase 2 (Entity config)   ← must complete before ingestion (extractor needs YAML loaded)
Phase 3 (Users/perms)     ← must complete before ingestion (chunks need permitted scopes)
Phase 4 (Bulk ingestion)  ← must complete before verification (needs data)
Phase 5 (Verification)    ← must complete before webhooks (validates pipeline works)
Phase 6 (Webhooks)        ← last, system goes live here only
```

## Phase 4 — Supernode Detection

During bulk ingestion, flag channels with >200 messages/day as `skip_session_linking: true` in scope_registry. This prevents NEXT_SESSION edge accumulation on high-volume channels. The threshold is configurable via SLACK_HIGH_VOLUME_THRESHOLD in .env.

## Phase 5 — Verification Fallback

If corpus_size >= 10: adaptive verification — generate test queries from real ingested content, run retrieval, assert source chunks appear in results, assert RBAC gate scopes correctly.

If corpus_size < 10: static synthetic fallback — insert 5 hardcoded test chunks, test RBAC filter directly with known chunk_ids, delete synthetic chunks after verification passes.

SKIP_VERIFICATION=true in .env bypasses Phase 5 entirely for controlled rollouts.

## Resumability

LangGraph checkpointer persists all phase state to Postgres. If setup crashes mid-Phase 4, it resumes from the last completed service, not from Phase 1. Phase 4 saves per-service completion state — a completed service is never re-ingested on retry.

## Approved External API Calls

Gemini Flash in nodes/entity_config.py for alias suggestion and scope clustering. These are setup-only calls — they never run at query time.

## What This Module Does NOT Do

Does not run at query time — setup/ is a one-time installation tool.
Does not contain retrieval logic.
Does not modify ingestion_state after setup completes — that is the ingestion pipeline's job.
Does not start the Slack 30-minute scheduled job directly — webhook_activation.py registers it as a cron with the scheduler.
