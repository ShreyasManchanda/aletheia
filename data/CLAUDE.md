# data/

Owns mock data generation scripts and the mock data itself. Used exclusively for demo and development. Not present in production deployments.

## Responsibility

Generate and store realistic mock data that exercises the full ingestion pipeline. Data must match the exact output format of MCP servers — not raw API formats. Data must contain real cross-references that trigger Tier A linking and Event node creation.

## Dependencies

```
Receives from:   Apache Kafka public Jira REST API (no auth required) — scraped by scripts/scrape_apache_jira.py
                 Gemini Flash free tier → synthetic Slack session generation
                 Student's own GitHub repo → real PRs, commits, issues
Produces for:    ingestion/connectors/slack.py → JSON files read in DEMO_MODE
                 ingestion/connectors/jira.py → reads data/mock/jira/kafka_tickets.json in DEMO_MODE (flat/transformed format)
                 setup/nodes/bulk_ingestion.py → data source during Installation Phase 4 demo setup
Shared contract: Slack JSON must match korotovsky MCP tool output format.
                 Jira mock JSON is the transformed (flattened) output of scripts/scrape_apache_jira.py — NOT raw API format.
                 Both are consumed by normalizer.py — wrong format = silent normalisation failure.
Must not import: Any production module. Scripts are standalone.
```

## Files

```
mock/slack/                  ← Gemini-generated Slack sessions in korotovsky format
mock/jira/                   ← Apache Kafka Jira tickets scraped via REST API
scripts/scrape_apache_jira.py   ← fetches Kafka/Spark tickets, saves as JSON
scripts/generate_slack_sessions.py ← Gemini Flash prompt runner, saves session JSON
```

## Critical: Slack Mock Data Format

Mock Slack JSON must match korotovsky MCP server tool output format — NOT raw Slack API format. These are different. Before generating any data, read the korotovsky tool output schema. The normalizer is written against korotovsky output. If mock data uses raw Slack API format, the normalizer will appear to work in DEMO_MODE but fail immediately on real data.

## Critical: Reference Issue Numbers Not Commit SHAs

Synthetic Slack sessions must reference GitHub issue numbers (`#23`, `issue #23`) not commit SHAs (`a1b2c3d`). Issue numbers are permanent. Commit SHAs disappear when a PR is squash-merged. Ghost links from SHA references break Tier A linking silently.

## Cross-Reference Requirements

For Event node creation to work in the demo, at least some Slack sessions must explicitly mention real Apache Kafka Jira ticket IDs (e.g. KAFKA-1234 style) and real GitHub issue numbers from the student's repo. These trigger Tier A hard links at confidence 1.0.

Target: 80-100 Slack sessions across 5-6 channels. At least 20 sessions contain explicit cross-references to Jira or GitHub. At least 5 sessions reference the same incident (creating a multi-document Event).

## Seeded Entity List

Before running any ingestion, populate `aletheia-entities.yaml` with:
- Service names derived from Apache Kafka project vocabulary
- Project names from student's GitHub repos
- Scope mappings matching the mock channel names (#incidents, #engineering, #payments, #general, #deployments)

Without this, entity extraction produces nothing useful on the mock data and Tier B linking is blind.

## Generation Approach

Run generate_slack_sessions.py daily in 15-20 minute sessions during development to build up realistic data volume. Do not generate all sessions in one batch — spread them across realistic timestamps that span days and weeks.

## What This Module Does NOT Do

Does not run in production — DEMO_MODE=false means these files are never read.
Does not contain test fixtures — those are in tests/conftest.py.
Does not define schemas — it must conform to schemas defined by normalizer.py and the MCP servers.
