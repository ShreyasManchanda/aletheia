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
slack.py     ← korotovsky MCP + DEMO_MODE=true reads from data/mock/slack/
jira.py      ← mcp-atlassian, token-bucket rate limiter
github.py    ← official GitHub MCP, supports PRs + commits + issues, rate limiter
```

## MCP Usage

MCP servers are used for bulk_pull() only — the one-time historical fetch during Installation Phase 4 (bulk ingestion). They are not running during normal operation. Real-time ingestion is webhook-driven via aletheia:webhooks Redis stream.

Slack content uses korotovsky not the official Slack MCP. Korotovsky is built for bulk history fetch with cursor-based pagination. Read korotovsky tool output schema before writing or modifying the Slack normalizer — mock data must match this format, not raw Slack API format.

## DEMO_MODE

DEMO_MODE=true lives in SlackConnector.bulk_pull() only. One env check, one if/else. No DEMO_MODE logic anywhere else in the codebase. Jira and GitHub MCP servers work against public data — no DEMO_MODE needed for them.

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
