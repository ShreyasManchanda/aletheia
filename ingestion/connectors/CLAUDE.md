# ingestion/connectors/

Owns the three connector implementations and the BaseConnector abstract class. Responsible for fetching raw data from MCP servers and producing RawDocument objects.

## Responsibility

Implement BaseConnector for each source. Handle MCP client communication, DEMO_MODE switching for Slack, and token-bucket rate limiting on all API calls.

## Dependencies

```
Receives from:   MCP servers (korotovsky Slack, mcp-atlassian Jira, official GitHub MCP)
                 data/mock/slack/ JSON files when DEMO_MODE=true
Produces for:    ingestion/normalizer.py → RawDocument objects
Shared contract: BaseConnector interface in base.py — all three connectors implement
                 the same three methods: bulk_pull(), normalize(), extract_cross_references()
Must not import: storage/, retrieval/, events/, worker/, api/
```

## Files

```
base.py      ← BaseConnector abstract class. Three methods every connector implements.
slack.py     ← korotovsky MCP + DEMO_MODE=true reads from data/mock/slack/.
               Uses shared `channel_name_to_id()` for scope ID derivation.
               Modified to collect thread_ts set and store thread_parent_ts in metadata
               for SESSION_HAS_THREAD edge creation in pipeline.py.
jira.py      ← mcp-atlassian, token-bucket rate limiter.
               source_scope set to project key (e.g., "KAFKA"), not individual ticket keys.
github.py    ← official GitHub MCP, supports PRs + commits + issues, rate limiter
```

## Channel ID Derivation (Slack)

Slack channel names like `#incidents` are converted to scope IDs using the shared function `channel_name_to_id()` from `shared/channel_id.py`. This function is also used by `storage/postgres_client.py` when seeding `scope_registry` from `aletheia-entities.yaml`. Single source of truth prevents drift.

## Jira Source Scope

Jira connector sets `source_scope` to the project key (e.g., `"KAFKA"`), not the individual ticket key. This matches SPEC §7 and allows RBAC to filter at project granularity.

## MCP Usage

MCP servers are used for bulk_pull() only — the one-time historical fetch during Installation Phase 4 (bulk ingestion). They are not running during normal operation. Real-time ingestion is webhook-driven via aletheia:webhooks Redis stream.

Slack content uses korotovsky not the official Slack MCP. Korotovsky is built for bulk history fetch with cursor-based pagination. Read korotovsky tool output schema before writing or modifying the Slack normalizer — mock data must match this format, not raw Slack API format.

## DEMO_MODE

DEMO_MODE=true lives in SlackConnector.bulk_pull() and JiraConnector.bulk_pull(). Each connector has one env check, one if/else:
- **SlackConnector**: reads from `data/mock/slack/` JSON files.
- **JiraConnector**: reads from `data/mock/jira/kafka_tickets.json` (pre-scraped, flat/transformed format parsed by `_parse_mock_issue()`). `_parse_issue()` still handles the live Apache Jira REST API nested format.
- **GitHubConnector**: no DEMO_MODE — always hits the live GitHub API (public data).

## Rate Limiting

Every MCP client call during bulk ingestion is wrapped in a token-bucket rate limiter. This is mandatory — without it, large historical ingestions hit HTTP 429 from Slack/Jira/GitHub APIs and Installation Phase 4 hangs. The rate limiter lives in each connector, not in the ingestion worker.

## Document Types Produced

Slack: SlackSession, SlackThread, SlackBotMessage (three distinct types, different chunking rules)
Jira: JiraTicket
GitHub: GitHubPR, GitHubCommit, GitHubIssue (three distinct types — all three are supported)

## What This Module Does NOT Do

Does not normalise data — normalizer.py does that.
Does not chunk — chunker.py does that.
Does not link documents — linker.py does that.
Does not handle webhooks — that is api/routes/ingest.py and worker/ingestion_worker.py.
