# events/

Owns Event node creation from explicit cross-references (detector.py) and event timeline reconstruction for event queries (reconstructor.py). This is where Version C event logic lives.

## Responsibility

detector.py: when a NormalizedChunk arrives with mentioned_ticket_ids or mentioned_issue_refs populated, check whether those referenced documents already belong to an Event node. If yes, add the new document. If no, create a new Event node. Queue an async Gemini Flash call for the title.

reconstructor.py: given a query entity + time range + user's permitted_source_scopes, find matching Event nodes in Neo4j, fetch all PART_OF documents in chronological order filtered by permissions, return the timeline.

## Dependencies

```
Receives from:   ingestion/linker.py → chunk with Tier A links detected (mentioned_ticket_ids populated)
                 retrieval/classifier.py → event query with entity + time range extracted
                 Neo4j (via storage/) → Event node lookups and PART_OF edge reads
Produces for:    storage/neo4j_client.py → Event node and PART_OF edge writes
                 api/routes/ask.py → ordered list of timeline chunks for generation
Shared contract: entity normalisation from shared/normalize.py — reconstructor.py
                 uses it (via retrieval/classifier.py) to match query entities
                 against Event.primary_entities. Import from shared/, never reimplement.
Must not import: ingestion/connectors/, worker/, setup/
```

## Files

```
detector.py      ← Event node creation, PART_OF edge creation, async title generation (IMPLEMENTED)
reconstructor.py ← event query path, Neo4j lookup, timeline assembly (IMPLEMENTED Phase 5)
```

**Phase 3 Status:** detector.py is implemented and verified. Gemini Flash async title generation with `"Event: <first 100 chars>"` fallback.

**Phase 5 Status:** reconstructor.py is implemented. Provides `reconstruct_event_timeline()` which finds Event nodes by entity overlap, fetches PART_OF documents in chronological order filtered by permitted_source_scopes. Called by retrieval/pipeline.py for event queries (not graph_expander.py).

## Version C — Explicit References Only

Only creates Event nodes from Tier A hard links — explicit cross-references found by regex during Pass 1. Does not attempt fuzzy temporal clustering or entity-overlap-based event detection. That is future work (Version B).

The three regex patterns that trigger event detection (from SPEC.md Section 6):
- Jira ticket ID: `\b([A-Z][A-Z0-9]+-[1-9][0-9]*)\b`
- GitHub closing keyword: `(?i)(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)`
- GitHub general reference: `(?:PR|pull request|issue)\s+#(\d+)`

## Event Title Generation

Event titles are generated async via Gemini Flash. detector.py creates the Event node with title "Untitled Event" and queues the title generation call. This does not block ingestion. The Gemini Flash call is the approved external API call for this module.

## Known Limitation

Squash-merge ghost links: commit SHAs referenced in Slack sessions before a PR is squash-merged become invalid after the merge. Demo data avoids this by referencing GitHub issue numbers not commit SHAs. Production fix is v2 work — intercept PR closure events and remap SHAs in Neo4j.

## What This Module Does NOT Do

Does not create Document nodes — that is ingestion/.
Does not run the retrieval pipeline — that is retrieval/.
Does not create RELATED_TO edges between documents — that is ingestion/linker.py.
Does not handle Tier B soft links — that is worker/linking_worker.py via Pass 2.
