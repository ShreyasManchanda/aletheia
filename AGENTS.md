# Aletheia — Agent Instructions

Aletheia is a self-hosted company knowledge assistant that reconstructs events across Slack, Jira, and GitHub using deterministic cross-source linking and live permission mirroring. Full spec: SPEC.md.

---

## Tech Stack

- **Backend:** FastAPI (Python 3.11+)
- **Vector DB:** Qdrant (self-hosted)
- **Graph DB:** Neo4j Community 5
- **Queue:** Redis Streams
- **Database:** Postgres 15
- **Embeddings:** transformers (BAAI/bge-small-en-v1.5, local, CPU)
- **Reranker:** cross-encoder/ms-marco-MiniLM-L-6-v2 (local, CPU)
- **Setup orchestration:** LangGraph + langgraph-checkpoint-postgres
- **Frontend:** React
- **Containers:** Docker + Docker Compose

---

## Commands

```bash
# Start full stack
docker compose up

# Start individual services
docker compose up qdrant neo4j redis postgres

# Run FastAPI dev server
uvicorn api.main:app --reload --port 8000

# Run ingestion worker
python -m worker.ingestion_worker

# Run linking worker
python -m worker.linking_worker

# Run tests
pytest tests/

# Run specific test file
pytest tests/test_rbac.py -v

# Run RAGAS evaluation
python evaluation/run_ragas.py

# Install dependencies
pip install -r requirements.txt

# Generate initial entity config
python setup/nodes/entity_config.py --interactive

# Pre-commit hook runs automatically on commit; see .githooks/pre-commit

# Complete task documentation (optional)
pwsh scripts/complete-task.ps1 -Task "Description" -Phase "N" -NextTask "Description"
```

---

## Architecture — Key Directories

```
ingestion/      ← NormalizedChunk production, entity extraction, Pass 1 linking
storage/        ← Qdrant, Neo4j, Postgres client wrappers
shared/         ← BGE embedder, entity normalization, NormalizedChunk types
retrieval/      ← Full RAG pipeline: classifier → RBAC → search → graph → rerank
events/         ← Event node detection and timeline reconstruction
api/            ← FastAPI routes, JWT auth, /health endpoint
worker/         ← ingestion_worker (webhooks) and linking_worker (Pass 2)
setup/          ← LangGraph 6-phase setup graph
frontend/       ← React chat UI
tests/          ← Test suites, RBAC invariant tests critical
evaluation/     ← RAGAS adaptive evaluation
data/           ← Mock data and generation scripts
```

Core data contract: `ingestion/normalizer.py` → `NormalizedChunk` (19 fields). Every connector produces this. Every storage layer consumes it. This is the system's spine.

---

## Non-Negotiable Invariants

These must never be violated regardless of what seems locally correct:

1. **RBAC gate runs before any Qdrant query.** Pipeline order is: classifier → RBAC gate → hybrid search → graph expansion → reranker → context assembly → generation. Never reorder.

2. **RBAC is Postgres-driven.** Fetch user's permitted source_scopes from Postgres. Pass `source_scope IN [list]` to Qdrant. Never store per-user permission lists in Qdrant payloads.

3. **Entity normalisation is a single shared function.** Lives in `shared/normalize.py`. Used identically at ingest time (entity_extractor.py) and query time (classifier.py). Any divergence silently breaks event reconstruction.

4. **Graph traversal always has a degree cap of 50 edges per hop.** Every Cypher query that traverses relationships must include this limit. No exceptions.

5. **NormalizedChunk is the only schema between ingestion and storage.** Connectors produce it. Storage layers consume it. Nothing else crosses that boundary.

---

## Approval Gates

Stop and get explicit confirmation before doing any of the following:

- Editing SPEC.md
- Adding, removing, or renaming any field on NormalizedChunk
- Changing the Neo4j node or relationship schema
- Changing the retrieval pipeline order
- Adding an external API call not already approved in SPEC.md. Approved calls are:
  Gemini (google-genai SDK) in retrieval/ (query classifier), worker/ (Pass 2 batch linking),
  events/ (async event title generation), and the company-provided LLM key in api/
  (generation). Any call outside these four is a data privacy concern requiring approval.
  
  Model tiering: `gemini-2.5-flash-lite` for simple tasks (classifier, title gen);
  use `gemini-2.5-flash` for Pass 2 linking (needs semantic comparison reasoning).
- Adding a new Python dependency not already in requirements.txt
- Changing the RBAC gate logic in retrieval/rbac.py

---

## Known Risks — Be Aware

Five production failure modes are documented in SPEC.md Section 17. When working in affected modules, apply the listed mitigations:

- Neo4j traversal: always cap degree at 50, exclude high-volume channels from NEXT_SESSION edges
- Entity extraction: always apply the engineering stop-word list before IDF scoring
- Graph expansion: 1 hop for non-event queries, 1-2 hops for event queries only
- Slack session chunking: apply semantic split detection within sessions
- Phase 5 setup verification: static synthetic fallback if corpus_size < 10

---

## Living Document Protocol

When a session surfaces a new pattern, bug, or architectural decision not captured here:
propose an update to this file. Keep it under 200 lines. Point to files, never paste code.

## Task Completion Protocol

After completing any unit of work:
1. Check off the completed item in IMPLEMENTATION.md
2. Update "Current Phase" and "Next Task" at the top of IMPLEMENTATION.md
3. If a bug was encountered during the work, add an entry to BUGS.md
4. If a decision was made that deviates from SPEC.md, add it to the Decisions Log in IMPLEMENTATION.md

5. Optionally run `pwsh scripts/complete-task.ps1` to automate steps 1-4

Do not consider a task complete until IMPLEMENTATION.md reflects the completion.
