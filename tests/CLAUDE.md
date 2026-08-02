# tests/

Owns the test suites for all modules. Critical invariant tests live here and must never be weakened.

## Responsibility

Test the system's correctness, security invariants, and module contracts. The RBAC tests are the most critical — they verify that the security guarantee holds end-to-end, not just at the unit level.

## Dependencies

```
Receives from:   All modules — tests import and exercise each module directly
Produces for:    Nothing at runtime — test output only
Shared contract: Uses the same NormalizedChunk schema as ingestion/normalizer.py.
                 Uses the same fixture patterns defined in conftest.py.
Must not import: setup/ (setup is tested separately, not in unit/integration suites)
```

## Files

```
conftest.py         ← shared fixtures: FastAPI TestClient, 3 JWT tokens (engineering_user, hr_user, admin_user),
                       seed_test_data fixture that inserts test chunks into Qdrant with teardown
test_normalizer.py  ← NormalizedChunk field validation, source-specific normalisation
test_rbac.py        ← RBAC invariant tests — most critical file in this folder. Reciprocal eng/HR access,
                       missing auth header, empty token, Postgres scope assertions.
test_linking.py     ← Tier A and Tier B edge creation (mocked Neo4j), stop-word filter validation
test_webhooks.py    ← Jira/GitHub/Slack signature verify + DEMO_MODE insecure bypass
test_retrieval.py   ← pipeline order, graceful degradation, query classifier routing
test_phase3.py      ← Integration test: httpx against sync endpoints (gated by RUN_LIVE_INGEST), Neo4j
                       assertions for document subtypes, RELATED_TO edges, Event nodes, NEXT_SESSION,
                       SESSION_HAS_THREAD, graph traversal, Qdrant search
```

## Critical: test_rbac.py Requirements

RBAC tests must assert at the query level — run a full retrieval query and assert the chunk is absent from results. Not a unit test of the filter function. An integration test that proves the security guarantee holds end-to-end.

Two assertions required in every RBAC test:
1. User with permitted_source_scope A cannot retrieve a chunk with source_scope B
2. The same chunk IS retrievable by a user with permitted_source_scope B

Never use a superuser fixture (all scopes permitted) for retrieval tests. Every retrieval test must use a fixture user with explicitly defined permitted_source_scopes.

## Critical: test_linking.py Requirements

Must assert both sides of the linking system:
- Tier A: explicit regex match on a Jira ticket ID creates a RELATED_TO edge at confidence 1.0
- Tier B: IDF-weighted Jaccard above 0.50 creates a RELATED_TO edge with correct signals stored
- Stop-word filter: generic engineering terms (deploy, fix, bug, error) do NOT appear as entities after extraction — assert they are absent from the EntityMention list

## Critical: test_retrieval.py Requirements

Must assert pipeline order is preserved — RBAC gate runs before any Qdrant call. Use a mock that records call order and assert RBAC precedes search.

Must assert graceful degradation — when graph_expander returns empty, retrieval returns hybrid search results not an error.

## Fixture Patterns

Every fixture user must have explicit permitted_source_scopes set. Example:
- `engineering_user`: permitted_source_scopes = ["C_ENGINEERING", "C_INCIDENTS", "ENG"]
- `hr_user`: permitted_source_scopes = ["C_HR_PRIVATE", "HR"]
- `admin_user`: permitted_source_scopes = ["C_ENGINEERING", "C_INCIDENTS", "ENG", "C_HR_PRIVATE", "HR"]

Never use a wildcard or "all scopes" fixture for security tests.

## What This Module Does NOT Do

Does not contain production code.
Does not test the LangGraph setup flow — that has its own integration test outside this folder.
Does not test the React frontend — that is frontend/src/__tests__/.
