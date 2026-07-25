# Aletheia

> *Company knowledge, unconcealed.*

Aletheia is a self-hosted company knowledge assistant that automatically reconstructs events across Slack, Jira, and GitHub using deterministic cross-source linking and live permission mirroring.

Named after the Greek concept of truth as *unconcealment* — bringing hidden knowledge into the open.

## Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/your-org/aletheia.git
cd aletheia

# 2. Configure environment
cp .env.example .env
# Edit .env with your keys: GEMINI_API_KEY, OPENAI_API_KEY, JWT_SECRET, etc.

# 3. Start infrastructure
docker compose up -d

# 4. Run setup wizard
python -m setup.wizard

# 5. Access Aletheia
curl http://localhost:8000/health
```

## Architecture

Aletheia connects to three data sources (Slack, Jira, GitHub), normalizes them into a unified schema, stores embeddings in Qdrant, builds a relationship graph in Neo4j, and retrieves answers using a hybrid GraphRAG pipeline with RBAC enforcement.

See [docs/architecture.md](docs/architecture.md) for the full data flow diagram.

## Key Design Decisions

- **RBAC is Postgres-driven.** User permissions are fetched from Postgres at query time, not stored in Qdrant. Permission changes take effect immediately.
- **Entity normalization is a single shared function.** Lives in `shared/normalize.py`. Used identically at ingest time and query time.
- **Graph traversal has a degree cap of 50 edges per hop.** Prevents supernode OOM on high-volume channels.
- **NormalizedChunk is the only schema between ingestion and storage.** 19 fields, immutable interface.

## Demo Scenario

Three-user query demonstrating permission-aware retrieval:

| User | Query | Result |
|------|-------|--------|
| Engineer | "What happened with the share session errors?" | Full event timeline with Slack, Jira, GitHub citations |
| HR | "What happened with the share session errors?" | "No results found" — architecturally unreachable |
| Admin | "What happened with the share session errors?" | Full event + cross-linked related events |

See [scripts/demo.md](scripts/demo.md) for the complete reproduction guide.

## Evaluation

RAGAS evaluation scores (reference-free):

| Date | Corpus Size | Context Relevance | Faithfulness | Answer Relevance | Change |
|------|------------|------------------|-------------|----------------|--------|
| 2026-06-26 | 144 | 0.20 | 0.62 | 0.77 | Baseline (Gemini generation, reranker scores, cosine similarity) |
| 2026-06-26 | 134 | 0.207 | 0.692 | 0.789 | Re-ingested with full text field in Qdrant payload |
| 2026-06-28 | 109 | 0.7525 | 0.7932 | 0.8086 | 1500-char context, temp 0.3, Porter stemmer, 10 sources, tuned system prompt (conditional citations, grounding emphasis, inline citations)

Run evaluation:
```bash
python -m evaluation.run_ragas --questions 25
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DATABASE_URL` | No | `postgresql://aletheia:aletheia@localhost:5432/aletheia` | Postgres connection string |
| `QDRANT_URL` | No | `http://localhost:6333` | Qdrant connection URL |
| `NEO4J_URL` | No | `bolt://localhost:7687` | Neo4j bolt URL |
| `NEO4J_PASSWORD` | No | `aletheia_password` | Neo4j auth password |
| `REDIS_URL` | No | `redis://localhost:6379` | Redis connection URL |
| `JWT_SECRET` | Yes | — | Secret key for JWT signing |
| `GEMINI_API_KEY` | No | — | Google Gemini API key for query classification and Pass 2 linking |
| `OPENAI_API_KEY` | No | — | OpenAI-compatible API key for answer generation |
| `LLM_API_KEY` | No | — | Alternative to OPENAI_API_KEY |
| `DEMO_MODE` | No | `false` | Enable demo mode (reduced context, Slack from local JSON) |
| `SKIP_VERIFICATION` | No | `false` | Skip Phase 5 verification during setup |

## Project Structure

```
aletheia/
├── ingestion/      ← NormalizedChunk production, entity extraction, linking
├── storage/        ← Qdrant, Neo4j, Postgres client wrappers
├── shared/         ← BGE embedder, entity normalization, patterns
├── retrieval/      ← RAG pipeline: classifier → RBAC → search → graph → rerank
├── events/         ← Event node detection and timeline reconstruction
├── api/            ← FastAPI routes, JWT auth, generation
├── worker/         ← ingestion_worker and linking_worker
├── setup/          ← LangGraph 6-phase setup graph
├── evaluation/     ← RAGAS evaluation runner
├── tests/          ← Test suites
├── data/           ← Mock data and generation scripts
└── scripts/        ← Utility scripts
```

## Development

```bash
# Run tests
pytest tests/ -v

# Run specific test file
pytest tests/test_rbac.py -v

# Run evaluation
python -m evaluation.run_ragas

# Verify demo data
python scripts/verify_demo_data.py
```

## License

MIT
